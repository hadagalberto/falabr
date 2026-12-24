"""Composed normalization pipeline and SSML/sentence helpers.

This is the milestone-2 entry point: every entity is a matcher in one ordered
alternation, so a single left-to-right scan produces the spoken text and the
original-to-spoken spans used for TTS alignment.
"""

from __future__ import annotations

import re
import unicodedata
from bisect import bisect_left
from dataclasses import dataclass, replace
from typing import Final
from xml.sax.saxutils import escape

from ..numbers import (
    spell_cardinal,
    spell_fraction,
    spell_number,
    spell_ordinal,
    spell_roman,
)
from ..options import Gender, Options, RomanContext, SsmlMode
from ._common import (
    MINUS,
    MatchContext,
    Matcher,
    compose,
    decimal_value,
    digit_word,
    group_digits,
    is_long_number,
    read_long_number,
    spell_numeric,
)
from ._gender import following_noun
from .abbrev import ABBREVIATION_MATCHERS, ABBREVIATIONS, is_known_acronym, spell_acronym
from .datetime import DATETIME_MATCHERS
from .emoji import EMOJI_MATCHERS
from .identifiers import IDENTIFIER_MATCHERS
from .measures import MEASURE_FRACTION_MATCHER
from .money import MONEY_MATCHERS
from .ranges import RANGE_MATCHERS, SCORE_MATCHERS
from .shorthand import SHORTHAND_MATCHERS
from .symbols import SYMBOL_MATCHERS, SYMBOL_WORDS
from .units import UNIT_MATCHERS
from .web import WEB_MATCHERS

__all__ = [
    "Normalized",
    "Span",
    "normalize",
    "normalize_ssml",
    "normalize_with_spans",
    "split_sentences",
]


@dataclass(frozen=True, slots=True)
class Span:
    """One original token and its spoken replacement.

    ``start``/``end`` are offsets into the normalized text.  ``src_start``/
    ``src_end`` are offsets into the input text, so that
    ``text[span.src_start:span.src_end] == span.original`` (P2-8).  They come
    last and default to ``None`` so spans built by hand with five positional
    arguments keep working.
    """

    start: int
    end: int
    original: str
    spoken: str
    kind: str
    src_start: int | None = None
    src_end: int | None = None


@dataclass(frozen=True, slots=True)
class Normalized:
    """Result of :func:`normalize_with_spans`."""

    text: str
    spans: tuple[Span, ...]


_NUMBER: Final = rf"{MINUS}(?:\d{{1,3}}(?:\.\d{{3}})+|\d+)(?:,\d+)?"


def _percentage(match: re.Match[str], ctx: MatchContext) -> str:
    raw = match.group()
    number_text = raw[: raw.index("%")].strip()
    return spell_numeric(number_text, ctx.options) + " por cento"


def _ordinal(match: re.Match[str], ctx: MatchContext) -> str:
    raw = match.group()
    gender: Gender = "f" if raw.rstrip().endswith("ª") else "m"
    digits = re.sub(r"[^\d]", "", raw)
    return spell_ordinal(int(digits), gender=gender)


def _fraction(match: re.Match[str], ctx: MatchContext) -> str:
    left, right = re.split(r"\s*/\s*", match.group())
    return spell_fraction(int(left), int(right))


# "1 ou 2 pessoas", "de 2 a 3 semanas": the first number counts the noun that
# follows the second one.
_ALTERNATIVE_RE: Final = re.compile(rf"[ \t]+(?:ou|a)[ \t]+{_NUMBER}(?!\w)")
# "às 2", "as 2 da frente": without a counted noun, the article gives the gender.
_FEMININE_ARTICLE_RE: Final = re.compile(r"(?<!\w)(?:às|as|das|nas|pelas)[ \t]+$", re.IGNORECASE)


def _spell_count(raw: str, ctx: MatchContext, end: int) -> str:
    """Spell a numeral that may modify the noun immediately after it.

    The following word decides the gender ("duzentas pessoas").  An integer
    that ends exactly at a scale of 10⁶ or above also gains "de" before the
    counted noun ("um milhão de pessoas"), mirroring the money rule; "mil" is
    deliberately excluded ("mil pessoas").  The noun itself is NOT consumed,
    so alignment spans keep pointing at just the numeric token.
    """
    if is_long_number(raw):
        # Order numbers, keys and barcodes are dictated, not counted (P1-1).
        return read_long_number(raw, ctx.options.digit_group_separator)
    value = decimal_value(raw)
    after = ctx.after(end)
    gender, noun = following_noun(after)
    if gender is None and (alternative := _ALTERNATIVE_RE.match(after)):
        gender, _ = following_noun(after[alternative.end() :])
    if gender is None and _FEMININE_ARTICLE_RE.search(ctx.before(end - len(raw))):
        gender = "f"
    spoken = spell_number(value, gender=gender or "m", options=ctx.options)
    integer = int(value)
    if (
        noun is not None
        and value == integer
        and integer >= 10**6
        and integer % 10**6 == 0
        and not re.match(r"\s+(?:de|do|da)\b", after, re.IGNORECASE)
    ):
        # Do not duplicate a "de" the author already wrote ("2.000.000 de
        # pessoas") — the following noun is not consumed by this matcher.
        spoken += " de"
    return spoken


def _plain_number(match: re.Match[str], ctx: MatchContext) -> str:
    return _spell_count(match.group(), ctx, match.end())


def _dotted_number(match: re.Match[str], ctx: MatchContext) -> str:
    raw = match.group()
    negative = raw.startswith("-")
    unsigned = raw.lstrip("-")
    sign = "-" if negative else ""
    if "," in unsigned:
        candidate = sign + unsigned.replace(".", "")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", unsigned):
        candidate = raw
    else:
        candidate = sign + unsigned.replace(".", ",")
    try:
        return _spell_count(candidate, ctx, match.end())
    except ValueError:
        # Multi-group codes such as "1234.5678.9012" are not pt-BR decimals;
        # read them digit by digit instead of failing the whole normalization.
        return group_digits(raw, ctx.options.digit_group_separator)


# A regnal numeral is identified by the *name* that precedes it, not by a
# fixed handful of monarchs.  The two lists also decide grammatical gender:
# "Elizabeth II" -> "segunda", "Henrique VIII" -> "oitavo".
_FEMALE_REGNAL_NAMES: Final[frozenset[str]] = frozenset(
    {
        "elizabeth",
        "isabel",
        "maria",
        "ana",
        "joana",
        "catarina",
        "sofia",
        "beatriz",
        "helena",
        "vitória",
        "vitoria",
        "rainha",
        "imperatriz",
        "princesa",
        "duquesa",
        "santa",
        "madre",
    }
)
_MALE_REGNAL_NAMES: Final[frozenset[str]] = frozenset(
    {
        "henrique",
        "pedro",
        "joão",
        "joao",
        "pio",
        "bento",
        "carlos",
        "luís",
        "luis",
        "francisco",
        "jorge",
        "filipe",
        "felipe",
        "alberto",
        "alexandre",
        "gregório",
        "inocêncio",
        "leão",
        "leo",
        "dom",
        "papa",
        "paulo",
        "rei",
        "santo",
        "são",
        "sao",
        "imperador",
        "príncipe",
        "duque",
    }
)
_REGNAL_CUES: Final[frozenset[str]] = _MALE_REGNAL_NAMES | _FEMALE_REGNAL_NAMES
# Read as regnal only right before a numeral of two or more letters: these are
# also common given names, and "Fernando V. Silva" has a middle initial.
_OTHER_REGNAL_NAMES: Final[frozenset[str]] = frozenset(
    [
        *("afonso", "bonifácio", "clemente", "eduardo", "fernando", "frederico", "guilherme"),
        *("ivan", "luiz", "manuel", "napoleão", "nicolau", "ramsés", "ricardo", "urbano"),
    ]
)


def _regnal_gender(words: list[str]) -> Gender:
    cleaned = [word.strip(".,").lower() for word in words]
    if any(word in _FEMALE_REGNAL_NAMES for word in cleaned):
        return "f"
    return "m"


# Short function words of a headline in capitals ("PROMOÇÃO DE NATAL").  They
# are words only next to another all-caps word: "o DO de hoje" is still the
# acronym of "Diário Oficial".
_CAPS_FUNCTION_WORDS: Final[frozenset[str]] = frozenset(
    [
        *("DE", "DO", "DA", "DOS", "DAS", "EM", "NO", "NA", "NOS", "NAS", "AO", "AOS"),
        *("OS", "AS", "UM", "UMA", "OU", "SE", "ME", "QUE", "COM", "POR", "SEM", "SEU"),
        *("SUA", "MEU", "FIM", "DIA"),
    ]
)
_CAPS_BEFORE_RE: Final = re.compile(r"(?<![^\W_])([^\W\d_]{2,})[ \t\d]+$")
_CAPITALISED_BEFORE_RE: Final = re.compile(r"(?<![^\W_])[A-ZÀ-Ý][a-zà-ÿ]+[ \t]+$")
_CAPS_AFTER_RE: Final = re.compile(r"[ \t\d]+([^\W\d_]{2,})")


def _in_caps_text(match: re.Match[str], ctx: MatchContext) -> bool:
    """True when a neighbouring word on the same line is also in capitals."""
    neighbours = (
        _CAPS_BEFORE_RE.search(ctx.before(match.start())[-40:]),
        _CAPS_AFTER_RE.match(ctx.after(match.end())),
    )
    return any(found is not None and found.group(1).isupper() for found in neighbours)


def _acronym_with_context(match: re.Match[str], ctx: MatchContext) -> str:
    token = match.group()
    if (
        token in _CAPS_FUNCTION_WORDS
        and token not in ctx.options.acronym_overrides
        and _in_caps_text(match, ctx)
    ):
        return token.lower()
    if re.fullmatch(r"[IVXLCDM]+", token):
        before = ctx.before(match.start()).rstrip().lower().split()
        if any(word.strip(".,") in _REGNAL_CUES for word in before[-3:]) or (
            before and before[-1] in _OTHER_REGNAL_NAMES
        ):
            try:
                return spell_roman(
                    token,
                    context=RomanContext.REGNAL,
                    gender=_regnal_gender(before[-3:]),
                    options=ctx.options,
                )
            except ValueError:
                pass
        if (
            re.search("[CDLM]", token)
            and not is_known_acronym(token, ctx.options)
            and _CAPITALISED_BEFORE_RE.search(ctx.before(match.start())[-40:])
        ):
            # "The CLI", "Nota MI": more likely an acronym than 151 or 1001.
            return token
    return spell_acronym(token, ctx.options)


# A regnal numeral is preceded by a *name* (optionally with a title), so the
# whole phrase is one alignment span.  This also covers single-letter numerals
# ("Pio X", "D. Pedro I"), which the generic acronym pattern cannot see.
_REGNAL_TITLE: Final = (
    r"(?:D\.|Dom|Papa|Rainha|rainha|Rei|rei|Santo|Santa|santo|santa|São|são|"
    r"Imperador|imperador|Príncipe|princesa)"
)
# Only known regnal names are matched: a generic "capitalised word" also
# swallowed "Novo CD" and left the acronym unread.
_REGNAL_NAME_WORD: Final = (
    r"(?:" + "|".join(sorted((cue.capitalize() for cue in _REGNAL_CUES), reverse=True)) + r")\b"
)
_REGNAL_PATTERN: Final = (
    r"(?<![\w])"
    rf"(?P<rn_title>(?:{_REGNAL_TITLE})\s+)?"
    rf"(?P<rn_name>{_REGNAL_NAME_WORD}(?:\s+{_REGNAL_NAME_WORD})?)"
    # A single C, D, L or M is a middle initial ("João C. Silva").
    r"\s+(?P<rn_numeral>[IVX]|[IVXLCDM]{2,6})\b"
)


def _regnal(match: re.Match[str], ctx: MatchContext) -> str:
    name = match.group("rn_name")
    name_words = name.split()
    title = (match.group("rn_title") or "").strip()
    if title == "D.":
        title = "Dom"
    gender = _regnal_gender([*name_words, title])
    try:
        numeral = spell_roman(
            match.group("rn_numeral"),
            context=RomanContext.REGNAL,
            gender=gender,
            options=ctx.options,
        )
    except ValueError:  # pragma: no cover - the pattern only admits roman letters
        return match.group()
    spoken = f"{name} {numeral}"
    return f"{title} {spoken}" if title else spoken


# Divisions of books and laws numbered with roman numerals (Lei Complementar
# 95/1998, art. 10, numbers incisos, capítulos, títulos, livros and partes
# with roman numerals) are read with the cardinal, as "século XXI" is:
# "Capítulo IV" -> "Capítulo quatro", "inciso V" -> "inciso cinco".  The cue
# word is matched case-insensitively (P2-7).
_ROMAN_CUES: Final[dict[str, str]] = {
    "capítulo": "",
    "cap.": "capítulo",
    "título": "",
    "livro": "",
    "parte": "",
    "seção": "",
    "secção": "",
    "ato": "",
    "volume": "",
    "vol.": "volume",
    "tomo": "",
    "anexo": "",
    "inciso": "",
    "inc.": "inciso",
}
_ROMAN_CUE_PATTERN: Final = (
    r"(?<!\w)(?P<rc_cue>(?i:"
    + "|".join(
        re.escape(cue) for cue in sorted(_ROMAN_CUES, key=len, reverse=True) if cue != "inc."
    )
    # "inc." only in lowercase: "Apple Inc. II" is a company, not an inciso.
    + r")|inc\.)\s+(?P<rc_numeral>[IVXLCDM]{1,7})\b"
)


def _roman_cue(match: re.Match[str], ctx: MatchContext) -> str:
    cue = match.group("rc_cue")
    spoken_cue = _ROMAN_CUES[cue.lower()] or cue
    numeral = match.group("rc_numeral")
    if len(numeral) == 1 and numeral not in "IVX":
        # "Parte C", "Anexo D": a lettered division, not the numerals 100/500.
        return f"{spoken_cue} {numeral}"
    try:
        value = spell_roman(numeral, options=ctx.options)
    except ValueError:
        value = spell_acronym(numeral, ctx.options)
    return f"{spoken_cue} {value}"


# Installments and frequencies: "10x sem juros" -> "dez vezes sem juros", "3x
# por semana" -> "três vezes por semana".  "vez" is feminine ("uma vez",
# "duas vezes").  Only up to two digits, glued to the "x", and only before a
# retail/frequency cue or at the end of the text, so "3 x 4" (dimensions) and
# "3x1" (scores) keep their own readings (P2-7).
_INSTALLMENTS_PATTERN: Final = (
    r"(?<![\w.,])(?P<inst_count>\d{1,2})[xX]"
    r"(?=\s+(?i:sem\s+juros|de|por|no\s+cart[ãa]o|ao\s+(?:dia|m[êe]s|ano)|na\s+semana"
    r"|mais|menos|maior|menor|melhor|pior)\b"
    r"|[.!?]*\s*$)"
)


def _installments(match: re.Match[str], ctx: MatchContext) -> str:
    count = int(match.group("inst_count"))
    times = spell_cardinal(count, gender="f", catorze_style=ctx.options.catorze_style)
    return f"{times} {'vez' if count == 1 else 'vezes'}"


_NUMBER_MATCHERS: Final[tuple[Matcher, ...]] = (
    Matcher("percentage", rf"{_NUMBER}\s*%", _percentage),
    # "1º", "1.º"/"2.ª" (the abbreviation-dot spelling) and "1.000º"; "25ºC"
    # is a temperature typed with "º" and belongs to the unit matcher.
    Matcher(
        "ordinal",
        r"\b(?:\d{1,3}(?:\.\d{3})+|\d{1,6})(?:\.|\s*)[ºª](?![CF]\b)",
        _ordinal,
    ),
    Matcher("fraction", r"\b\d{1,6}\s*/\s*\d{1,6}\b", _fraction),
)

_REGNAL_MATCHER: Final = Matcher("regnal_name", _REGNAL_PATTERN, _regnal)

_RAW_MATCHERS: Final[tuple[Matcher, ...]] = (
    # Shorthand expansion runs before web/symbol handling so "p/" does not
    # become "p barra" and "c/ Ana" does not become "c barra Ana".
    *SHORTHAND_MATCHERS,
    *EMOJI_MATCHERS,
    *WEB_MATCHERS,
    *MONEY_MATCHERS,
    *IDENTIFIER_MATCHERS,
    # Ranges precede the decade matcher so "anos 10-20" is one range.
    *RANGE_MATCHERS,
    # Measure fractions ("1/2 xícara", "3/4 de litro") must win over the
    # short-date matcher, otherwise they are read as dates (1 February, ...).
    MEASURE_FRACTION_MATCHER,
    *DATETIME_MATCHERS,
    # After the time matcher: "14:30" is a clock, "2:1" is a score.
    *SCORE_MATCHERS,
    Matcher("roman_cue", _ROMAN_CUE_PATTERN, _roman_cue),
    _REGNAL_MATCHER,
    Matcher("installments", _INSTALLMENTS_PATTERN, _installments),
    *_NUMBER_MATCHERS,
    *UNIT_MATCHERS,
    Matcher("dotted_decimal", r"(?<![\w])-?\d+(?:\.\d+)+(?:,\d+)?(?![\w])", _dotted_number),
    Matcher("integer", rf"(?<![\w]){_NUMBER}(?![\w])", _plain_number),
    *ABBREVIATION_MATCHERS,
    *SYMBOL_MATCHERS,
)

# Replace the generic acronym handler with the context-aware one.
_BASE_MATCHERS: Final[tuple[Matcher, ...]] = tuple(
    Matcher(m.name, m.pattern, _acronym_with_context) if m.name == "acronym" else m
    for m in _RAW_MATCHERS
)

_SAY_AS: Final[dict[str, str]] = {
    "money_symbol": "currency",
    "money_words": "currency",
    "cpf": "digits",
    "cnpj": "digits",
    "cnpj_alphanumeric": "characters",
    "cep": "digits",
    "card": "digits",
    "phone": "digits",
    "protocol": "digits",
    "full_date": "date",
    "iso_date": "date",
    "month_date": "date",
    "short_date": "date",
    "time_of_day": "time",
    "ordinal": "ordinal",
    "integer": "cardinal",
    "decimal": "cardinal",
    "acronym": "characters",
    "url": "characters",
    "email": "characters",
}


def _lexicon_matcher(options: Options) -> Matcher | None:
    if not options.user_lexicon:
        return None
    lowered = {key.lower(): value for key, value in options.user_lexicon.items()}
    pattern = (
        r"(?i:\b(?:"
        + "|".join(re.escape(key) for key in sorted(lowered, key=len, reverse=True))
        + r")\b)"
    )

    def handler(match: re.Match[str], ctx: MatchContext) -> str:
        return lowered[match.group().lower()]

    return Matcher("user_lexicon", pattern, handler)


_FALLBACK_TOKEN: Final = re.compile(
    r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?|[ºª°]|"
    + "["
    + "".join(re.escape(char) for char in SYMBOL_WORDS)
    + "]"
)


def _fallback_reading(raw: str, options: Options) -> str:
    """Last-resort reading of a token whose entity handler rejected it.

    A TTS pipeline must never abort the whole utterance because one token is
    out of range ("0º", "123/0", "século IIII", a 25-digit amount, digits from
    another script).  Every digit run is spoken (as a cardinal, or digit by
    digit when it is too long), symbols are named and ordinal/degree marks are
    dropped; all other characters are kept.
    """

    def speak(match: re.Match[str]) -> str:
        token = match.group()
        if token in SYMBOL_WORDS:
            return f" {SYMBOL_WORDS[token]} "
        if not token[0].isdecimal():
            return ""
        try:
            return f" {spell_numeric(token, options)} "
        except ValueError:
            return " ".join(digit_word(int(char)) for char in token if char.isdecimal())

    return " ".join(_FALLBACK_TOKEN.sub(speak, raw).split())


def _collapse_spaces(raw: str, spans: list[Span]) -> tuple[str, tuple[Span, ...]]:
    """Collapse horizontal whitespace while keeping spans aligned."""
    out: list[str] = []
    mapping = [0] * (len(raw) + 1)
    i = 0
    pos = 0
    while i < len(raw):
        if raw[i] in " \t":
            j = i
            while j < len(raw) and raw[j] in " \t":
                j += 1
            mapping[i] = pos
            out.append(" ")
            pos += 1
            for k in range(i + 1, j + 1):
                mapping[k] = pos
            i = j
        else:
            out.append(raw[i])
            mapping[i] = pos
            pos += 1
            i += 1
    mapping[len(raw)] = pos
    collapsed = "".join(out)
    leading = len(collapsed) - len(collapsed.lstrip(" \t"))
    output = collapsed.strip(" \t")
    adjusted: list[Span] = []
    for span in spans:
        start = mapping[span.start] - leading
        end = mapping[span.end] - leading
        if end <= start or end > len(output):
            continue
        adjusted.append(replace(span, start=start, end=end))
    return output, tuple(adjusted)


_DECOMPOSED_RE: Final = re.compile(r"[^\W\d_][\u0300-\u036f]+")
_MINUS_SIGN_RE: Final = re.compile(r"(?<![\w%])\u2212(?=\d|R\$|US\$|€|£)")


def _prepare(source: str) -> tuple[str, list[int] | None]:
    """Canonical text for the matchers and its offsets into ``source``.

    U+2212 before an amount becomes the ASCII minus, and letters followed by
    combining marks (NFD text from macOS or PDF extraction) are composed.  The
    offsets are ``None`` when both texts have the same positions.
    """
    text = _MINUS_SIGN_RE.sub("-", source)
    pieces: list[str] = []
    offsets: list[int] = []
    cursor = 0
    for match in _DECOMPOSED_RE.finditer(text):
        composed = unicodedata.normalize("NFC", match.group())
        pieces += (text[cursor : match.start()], composed)
        offsets.extend(range(cursor, match.start()))
        offsets.extend(match.start() + index for index in range(len(composed)))
        cursor = match.end()
    if not pieces:
        return text, None
    pieces.append(text[cursor:])
    offsets.extend(range(cursor, len(text) + 1))
    return "".join(pieces), offsets


def _normalize_impl(source: str, options: Options) -> Normalized:
    text, offsets = _prepare(source)
    lexicon = _lexicon_matcher(options)
    matchers: tuple[Matcher, ...] = (lexicon, *_BASE_MATCHERS) if lexicon else _BASE_MATCHERS
    regex, handlers = compose(matchers)

    pieces: list[str] = []
    spans: list[Span] = []
    cursor = 0
    output_cursor = 0
    for match in regex.finditer(text):
        pieces.append(text[cursor : match.start()])
        output_cursor += match.start() - cursor
        name = next(n for n in handlers if match.group(n) is not None)
        try:
            spoken = handlers[name](match, MatchContext(options, text))
        except (ValueError, ArithmeticError):
            # normalize() is a total function over str (P1-1): an entity that
            # cannot voice its token degrades to a plain reading of it.
            spoken = _fallback_reading(match.group(), options)
        src_start, src_end = match.span()
        if offsets is not None:
            src_start, src_end = offsets[src_start], offsets[src_end]
        spans.append(
            Span(
                output_cursor,
                output_cursor + len(spoken),
                source[src_start:src_end],
                spoken,
                name,
                src_start,
                src_end,
            )
        )
        pieces.append(spoken)
        output_cursor += len(spoken)
        cursor = match.end()
    pieces.append(text[cursor:])
    output, adjusted = _collapse_spaces("".join(pieces), spans)
    # An abbreviation/date matcher consumes the final period of a sentence
    # ("Ltda.", "a.C.", "25 de Março.").  Keep it as a sentence boundary for
    # TTS chunking — the spoken words are unchanged.
    if text.rstrip().endswith(".") and not output.endswith((".", "!", "?")):
        output += "."
    return Normalized(output, adjusted)


def normalize_with_spans(text: str, options: Options | None = None) -> Normalized:
    """Normalize text and return the spoken text plus alignment spans."""
    if not isinstance(text, str):
        raise TypeError("text must be a str")
    return _normalize_impl(text, options if options is not None else Options())


def normalize(text: str, options: Options | None = None) -> str:
    """Turn written pt-BR into exactly what a narrator would say."""
    return normalize_with_spans(text, options).text


# Characters that XML 1.0 forbids even when escaped (C0 controls other than
# tab/newline/carriage return, lone surrogates, U+FFFE/U+FFFF).
_XML_INVALID: Final = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


_SENTENCE_GAP: Final = re.compile(r"(?<=[.!?]) (?=[A-ZÀ-Ý0-9])")
_BREAK: Final = ' <break strength="medium"/> '


def _xml(text: str) -> str:
    """Escape text for an SSML element or a double-quoted attribute."""
    return escape(_XML_INVALID.sub("", text), {'"': "&quot;"})


def normalize_ssml(text: str, options: Options | None = None) -> str:
    """Normalize text and wrap it in ``<speak>`` with structural breaks.

    Three strategies are supported (see :class:`~falabr.options.SsmlMode`):

    ``normalized`` (default)
        Emit fully normalized, already-spoken words and only ``<break>``
        structure.  Speech engines must never receive spoken words inside a
        ``<say-as>`` element: they re-interpret them (e.g. "trinta e um de
        dezembro" can be re-parsed as a fraction or a different date).

    ``say-as``
        For entities with a declared interpretation, emit the ORIGINAL token
        inside ``<say-as interpret-as=...>`` so the engine does the parsing.
        Everything else is still emitted as spoken words.

    ``sub``
        Emit every changed token as ``<sub alias="spoken">original</sub>``
        (SSML 1.1, section 3.1.10), so captions and highlighting can show the
        written text while the engine speaks the alias.
    """
    opts = options if options is not None else Options()
    result = normalize_with_spans(text, opts)
    spoken_text = result.text
    # Sentence breaks are found in the normalized text and only placed in
    # text outside entity spans, so a break can never land inside an element
    # or an attribute value (P2-8).
    breaks: list[int] = []
    if len(split_sentences(spoken_text)) > 1:
        breaks = [gap.start() for gap in _SENTENCE_GAP.finditer(spoken_text)]

    def plain(start: int, end: int) -> str:
        out: list[str] = []
        index = bisect_left(breaks, start)
        while index < len(breaks) and breaks[index] < end:
            out.append(_xml(spoken_text[start : breaks[index]]))
            out.append(_BREAK)
            start = breaks[index] + 1
            index += 1
        out.append(_xml(spoken_text[start:end]))
        return "".join(out)

    pieces: list[str] = []
    cursor = 0
    for span in result.spans:
        pieces.append(plain(cursor, span.start))
        tag = _SAY_AS.get(span.kind)
        if opts.ssml_mode is SsmlMode.SAY_AS and tag is not None:
            pieces.append(f'<say-as interpret-as="{tag}">{_xml(span.original)}</say-as>')
        elif opts.ssml_mode is SsmlMode.SUB and span.spoken != span.original:
            pieces.append(f'<sub alias="{_xml(span.spoken)}">{_xml(span.original)}</sub>')
        else:
            pieces.append(_xml(span.spoken))
        cursor = span.end
    pieces.append(plain(cursor, len(spoken_text)))
    return f"<speak>{''.join(pieces)}</speak>"


_ABBREV_PERIODS: Final = tuple(
    sorted((written for written in ABBREVIATIONS if "." in written), key=len, reverse=True)
)


def split_sentences(text: str, max_chars: int | None = None) -> list[str]:
    """Split text into TTS chunks, respecting abbreviations and decimals.

    A period inside a known abbreviation or between digits is protected before
    splitting, so ``Dr. Silva`` and ``3.14`` stay in a single chunk.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a str")
    if max_chars is not None and max_chars <= 0:
        raise ValueError("max_chars must be positive")
    protected = re.sub(r"(?<=\d)\.(?=\d)", "\x01", text)
    for written in _ABBREV_PERIODS:
        # Word boundaries keep short abbreviations such as "R." and "n." from
        # matching the final letters of ordinary words ("açúcar.", "min.").
        pattern = rf"(?<!\w){re.escape(written)}(?!\w)"
        protected = re.sub(
            pattern, lambda m: m.group().replace(".", "\x02"), protected, flags=re.IGNORECASE
        )
    chunks = re.split(r"(?<=[.!?])\s+|\n+", protected)
    restored = [chunk.replace("\x01", ".").replace("\x02", ".").strip() for chunk in chunks]
    sentences = [chunk for chunk in restored if chunk]
    if max_chars is None:
        return sentences
    result: list[str] = []
    for sentence in sentences:
        if len(sentence) <= max_chars:
            result.append(sentence)
            continue
        current: list[str] = []
        length = 0
        for word in sentence.split():
            if current and length + 1 + len(word) > max_chars:
                result.append(" ".join(current))
                current, length = [], 0
            current.append(word)
            length += len(word) + (1 if len(current) > 1 else 0)
        if current:
            result.append(" ".join(current))
    return result
