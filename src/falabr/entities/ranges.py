"""Numeric ranges and scores.

SPEC requires ``10-20`` to be read "de dez a vinte" *in context* — a bare
hyphen between numbers may also be a score ("3-1") or a subtraction, so cue
words (``de``, ``páginas``, ``anos``, ...) make the range unambiguous.  An
en dash or em dash is unambiguous on its own.  Scores use their own cue
words (``placar``, ``resultado``, ``razão``, ...) and are read "X a Y".
"""

from __future__ import annotations

import re
from typing import Final

from ..numbers import spell_cardinal
from ..options import Gender, Options
from ._common import (
    INLINE_SPACE,
    MatchContext,
    Matcher,
    apply_matchers,
    compose,
    decimal_value,
    range_link,
    spell_numeric,
)
from ._gender import agreement_gender
from .units import UNIT_SYMBOLS, unit_noun

__all__ = ["RANGE_MATCHERS", "SCORE_MATCHERS", "normalize_ranges"]

_RANGE_CUES: Final[tuple[str, ...]] = (
    "de",
    "entre",
    "páginas",
    "paginas",
    "pags",
    "págs",
    "pag",
    "pág",
    "anos",
    "faixa",
    "intervalo",
    "dias",
    "linhas",
    "capítulos",
    "capitulos",
    "volumes",
    "seções",
    "secoes",
    "itens",
    "pontos",
)
_SCORE_CUES: Final[tuple[str, ...]] = (
    "placar",
    "resultado",
    "score",
    "razão",
    "razao",
    "proporção",
    "proporcao",
)


def _unit_tail(group: str) -> str:
    """The unit symbol of a range ("10-20 km"), or the end of its number."""
    return rf"(?:{INLINE_SPACE}(?P<{group}>{UNIT_SYMBOLS})(?!\w)|\b(?![\d/-]))"


# The lookarounds keep date-like chains ("2026-03-05") out of the range helper.
_HYPHEN_BODY: Final = (
    r"(?<![\d/-])(?P<range_first>\d{1,6})\s*-\s*(?P<range_last>\d{1,6})" + _unit_tail("range_unit")
)
_DASH_BODY: Final = (
    r"(?<![\d/-])(?P<dash_first>\d{1,6})\s*[–—]\s*(?P<dash_last>\d{1,6})" + _unit_tail("dash_unit")
)

_CUE_PATTERN: Final = (
    r"(?P<range_cue>(?i:\b(?:"
    + "|".join(re.escape(cue) for cue in sorted(_RANGE_CUES, key=len, reverse=True))
    + r")\b\.?))"
)
_SCORE_PATTERN: Final = (
    r"(?P<score_cue>(?i:\b(?:"
    + "|".join(re.escape(cue) for cue in sorted(_SCORE_CUES, key=len, reverse=True))
    + r")\b))\s*:?\s*(?P<score_first>\d{1,3})\s*[-:x×]\s*(?P<score_last>\d{1,3})\b"
)


def _range_words(match: re.Match[str], prefix: str, ctx: MatchContext) -> tuple[str, str, str]:
    """Spoken bounds of a range and its unit; both agree with what is counted."""
    symbol = match.group(f"{prefix}_unit")
    noun = ""
    gender: Gender
    if symbol is None:
        gender = agreement_gender(ctx.after(match.end()))
    else:
        noun, gender = unit_noun(symbol)
        noun = f" {noun}"
    first, last = (
        spell_cardinal(
            int(match.group(f"{prefix}_{bound}")),
            gender=gender,
            catorze_style=ctx.options.catorze_style,
        )
        for bound in ("first", "last")
    )
    return first, last, noun


def _range_handler(match: re.Match[str], ctx: MatchContext) -> str:
    cue = match.group("range_cue")
    first_word, last_word, noun = _range_words(match, "range", ctx)
    normalized_cue = cue.rstrip(".").lower()
    if normalized_cue == "de":
        return f"{cue} {first_word} a {last_word}{noun}"
    if normalized_cue == "entre":
        # "entre 2010-2020" -> "entre dois mil e dez e dois mil e vinte": the
        # second "e" replaces the range connector after "entre".  The cue is
        # lowercased because it is a function word, not a proper noun.
        return f"{normalized_cue} {first_word} e {last_word}{noun}"
    return f"{cue} de {first_word} a {last_word}{noun}"


def _dash_handler(match: re.Match[str], ctx: MatchContext) -> str:
    first, last, noun = _range_words(match, "dash", ctx)
    return f"de {first} a {last}{noun}"


# A glued hyphen is a range when a unit, "%" or a currency follows: "10-20%",
# "1,5-2 kg", "10-20 reais".  A spaced hyphen stays a separator ("Item 5 - 3 kg").
_AMOUNT: Final = r"(?:\d{1,3}(?:\.\d{3})+|\d{1,6})(?:,\d{1,6})?"
_MEASURE_PATTERN: Final = (
    rf"(?<![\w/.,-])(?P<rm_first>{_AMOUNT})[-–—](?P<rm_last>{_AMOUNT})"
    rf"(?:{INLINE_SPACE}(?P<rm_unit>{UNIT_SYMBOLS})(?!\w)|(?=\s*%)"
    r"|(?=\s+(?:mil\s+)?(?P<rm_currency>reais|dólares|euros|libras)\b))"
)


def _measure_handler(match: re.Match[str], ctx: MatchContext) -> str:
    noun = ""
    gender: Gender = "f" if match.group("rm_currency") == "libras" else "m"
    if (symbol := match.group("rm_unit")) is not None:
        noun, gender = unit_noun(symbol)
        noun = f" {noun}"
    texts = match.group("rm_first", "rm_last")
    first, last = (spell_numeric(text, ctx.options, gender=gender) for text in texts)
    if decimal_value(texts[0]) >= decimal_value(texts[1]):
        # Not ascending, so not a range ("sala 20-10 A"): keep the hyphen.
        return f"{first}-{last}{noun}"
    return f"{range_link(ctx.before(match.start()), first, last)}{noun}"


# "5%-10%" and "14h-16h": the hyphen joins two complete quantities.
_JOIN_PATTERN: Final = (
    rf"(?:(?<=\d%){INLINE_SPACE}[-–—]{INLINE_SPACE}(?=\d[\d.,]*\s*%)"
    r"|(?:(?<=\dh)|(?<=h\d\d)|(?<=:\d\d))"
    rf"{INLINE_SPACE}[-–—]{INLINE_SPACE}(?P<rj_hour>(?=\d{{1,2}}(?:h|:\d\d))))"
)


def _join_handler(match: re.Match[str], ctx: MatchContext) -> str:
    if match.group("rj_hour") is None:
        return " a "
    return " à " if re.match(r"0?1(?!\d)", ctx.after(match.end())) else " às "


def _score_handler(match: re.Match[str], ctx: MatchContext) -> str:
    cue = match.group("score_cue")
    first = int(match.group("score_first"))
    last = int(match.group("score_last"))
    return (
        f"{cue} {spell_cardinal(first, catorze_style=ctx.options.catorze_style)} a "
        f"{spell_cardinal(last, catorze_style=ctx.options.catorze_style)}"
    )


# At least one side is a single digit, which excludes clock times ("14:30").
_BARE_SCORE_PATTERN: Final = r"(?<![\d:])(?:\d:\d{1,2}|\d{1,2}:\d)\b"


def _bare_score_handler(match: re.Match[str], ctx: MatchContext) -> str:
    first_text, last_text = match.group().split(":")
    first = int(first_text)
    last = int(last_text)
    return (
        f"{spell_cardinal(first, catorze_style=ctx.options.catorze_style)} a "
        f"{spell_cardinal(last, catorze_style=ctx.options.catorze_style)}"
    )


def _bare_score_x_handler(match: re.Match[str], ctx: MatchContext) -> str:
    """Voice ``n x m``: "a" in score context, "por" for dimensions otherwise."""
    first = int(match.group("x_first"))
    last = int(match.group("x_last"))
    before = ctx.before(match.start()).lower()[-40:]
    score_context = re.search(
        r"\b(?:placar|resultado|score|razão|razao|proporção|proporcao|jogo|partida|gols)\b",
        before,
    )
    after = ctx.after(match.end())
    multiplication = re.match(r"\s*(?:=|iguais|aos|são|sao|é|e\b)", after, re.IGNORECASE)
    # With no explicit cue, a trailing 0 or 1 is taken as a score (the vast
    # majority of "n x 0/1" forms are match results); otherwise the pair is a
    # dimension ("3 x 4" -> "três por quatro").  "x" before "=" or "são" is a
    # multiplication sign ("2 x 2 = 4" -> "dois vezes dois igual quatro").
    # Documented limit: a bare "4 x 3" score is read as a dimension.
    if multiplication:
        joiner = "vezes"
    else:
        score_like = last <= 1
        joiner = "a" if (score_context or score_like) else "por"
    return (
        f"{spell_cardinal(first, catorze_style=ctx.options.catorze_style)} {joiner} "
        f"{spell_cardinal(last, catorze_style=ctx.options.catorze_style)}"
    )


_X_PATTERN: Final = r"(?<![\w:])(?P<x_first>\d{1,3})\s*x\s*(?P<x_last>\d{1,3})\b"

# A bare "2-0" is a score (one side is zero); "10-20" stays a plain hyphenated
# pair unless a cue word makes it a range.
_HYPHEN_ZERO_PATTERN: Final = r"(?<![\d/-])(?:\d\s*-\s*0|0\s*-\s*\d)\b(?![\d/-])"


def _hyphen_zero_handler(match: re.Match[str], ctx: MatchContext) -> str:
    first_text, last_text = (part.strip() for part in match.group().split("-"))
    return (
        f"{spell_cardinal(int(first_text), catorze_style=ctx.options.catorze_style)} a "
        f"{spell_cardinal(int(last_text), catorze_style=ctx.options.catorze_style)}"
    )


# A bare "2:1" is a score; "14:30" is already consumed by the time matcher
# because the date/time matchers are listed first in the pipeline.
SCORE_MATCHERS: Final[tuple[Matcher, ...]] = (
    Matcher("score", _SCORE_PATTERN, _score_handler),
    Matcher("score_bare", _BARE_SCORE_PATTERN, _bare_score_handler),
    Matcher("score_hyphen_zero", _HYPHEN_ZERO_PATTERN, _hyphen_zero_handler),
    Matcher("x_ratio", _X_PATTERN, _bare_score_x_handler),
)

# Distinct group names: ``compose`` merges all matchers into one regex, so
# reusing the ``dash_*`` names from ``_DASH_BODY`` would be a duplicate group.
_ENTRE_DASH_PATTERN: Final = (
    r"(?i:\bentre\b)\s+(?<![\d/-])(?P<ed_first>\d{1,6})\s*[–—]\s*"
    r"(?P<ed_last>\d{1,6})" + _unit_tail("ed_unit")
)


def _entre_dash_handler(match: re.Match[str], ctx: MatchContext) -> str:
    first, last, noun = _range_words(match, "ed", ctx)
    return f"entre {first} e {last}{noun}"


RANGE_MATCHERS: Final[tuple[Matcher, ...]] = (
    Matcher("range", rf"{_CUE_PATTERN}\s*:?\s*{_HYPHEN_BODY}", _range_handler),
    # "entre 10-20" with an en dash uses a dedicated matcher that consumes the
    # cue so it is not doubled.
    Matcher("entre_dash", _ENTRE_DASH_PATTERN, _entre_dash_handler),
    Matcher("range_measure", _MEASURE_PATTERN, _measure_handler),
    Matcher("range_join", _JOIN_PATTERN, _join_handler),
    Matcher("range_dash", rf"\b{_DASH_BODY}", _dash_handler),
)

_RANGE_RE, _RANGE_HANDLERS = compose((*SCORE_MATCHERS, *RANGE_MATCHERS))


def normalize_ranges(text: str, options: Options | None = None) -> str:
    """Normalize score and range expressions in ``text``."""
    if options is None:
        options = Options()
    return apply_matchers(text, _RANGE_RE, _RANGE_HANDLERS, options)
