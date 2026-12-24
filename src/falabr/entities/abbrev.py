"""Abbreviation dictionary with context rules and acronym voicing.

Abbreviations are expanded from a curated dictionary; a few entries carry
context rules (e.g. ``p.`` is "página" after a number, "por" otherwise).
Acronyms are either read as words (curated list) or spelled letter by letter
using Portuguese letter names; :attr:`falabr.Options.acronym_overrides` wins
over both the curated lists and the heuristic.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, Literal

from ..numbers import spell_number, spell_roman
from ..options import Options
from ._common import MatchContext, Matcher, apply_matchers, compose, digit_word

__all__ = [
    "ABBREVIATIONS",
    "ABBREVIATION_MATCHERS",
    "Abbreviation",
    "is_known_acronym",
    "normalize_abbreviations",
    "spell_acronym",
    "spell_letters",
]


@dataclass(frozen=True, slots=True)
class Abbreviation:
    """A written abbreviation, its default reading and optional context rules."""

    written: str
    spoken: str
    preceded_by_number: str | None = None
    followed_by_number: str | None = None


_ABBREVIATION_LIST: Final[tuple[Abbreviation, ...]] = (
    Abbreviation("D.", "Dom"),
    Abbreviation("Dr.", "doutor"),
    Abbreviation("Dra.", "doutora"),
    Abbreviation("Dras.", "doutoras"),
    Abbreviation("Drs.", "doutores"),
    Abbreviation("Sr.", "senhor"),
    Abbreviation("Sra.", "senhora"),
    Abbreviation("Srs.", "senhores"),
    Abbreviation("Sras.", "senhoras"),
    Abbreviation("Prof.", "professor"),
    Abbreviation("Profa.", "professora"),
    Abbreviation("Profs.", "professores"),
    Abbreviation("Av.", "avenida"),
    Abbreviation("R.", "rua"),
    Abbreviation("nº", "número"),
    Abbreviation("n°", "número"),
    Abbreviation("n.", "n.", followed_by_number="número"),
    Abbreviation("p.ex.", "por exemplo"),
    Abbreviation("p. ex.", "por exemplo"),
    Abbreviation("e.g.", "por exemplo"),
    Abbreviation("i.e.", "isto é"),
    Abbreviation("cf.", "conforme"),
    Abbreviation("etc.", "etcétera"),
    Abbreviation("obs.", "observação"),
    # Also present in the shorthand table so sentence splitting protects them.
    Abbreviation("ex.", "exemplo"),
    Abbreviation("q.", "que"),
    Abbreviation("aprox.", "aproximadamente"),
    Abbreviation("tel.", "telefone"),
    Abbreviation("ltda.", "limitada"),
    Abbreviation("S.A.", "sociedade anônima"),
    Abbreviation("s.a.", "sociedade anônima"),
    # "apto." before a number is "apartamento"; elsewhere it is the adjective
    # "apto" and must be preserved ("Ele está apto. Sim.").
    Abbreviation("apto.", "apto.", followed_by_number="apartamento"),
    Abbreviation("Apto.", "apto.", followed_by_number="apartamento"),
    Abbreviation("Sto.", "Santo"),
    Abbreviation("sta.", "Santa"),
    Abbreviation("pág.", "página"),
    Abbreviation("págs.", "páginas"),
    Abbreviation("p.", "por", followed_by_number="página"),
    Abbreviation("ed.", "edição"),
    Abbreviation("vol.", "volume"),
    Abbreviation("cap.", "capítulo"),
    Abbreviation("fig.", "figura"),
    Abbreviation("a.C.", "antes de Cristo"),
    Abbreviation("A.C.", "antes de Cristo"),
    Abbreviation("d.C.", "depois de Cristo"),
    Abbreviation("D.C.", "depois de Cristo"),
)

ABBREVIATIONS: Final[Mapping[str, Abbreviation]] = {
    entry.written: entry for entry in _ABBREVIATION_LIST
}

_ABBREVIATION_PATTERN: Final = "|".join(
    re.escape(entry.written)
    for entry in sorted(_ABBREVIATION_LIST, key=lambda e: len(e.written), reverse=True)
)

_LETTER_NAMES: Final[dict[str, str]] = {
    "A": "á",
    "B": "bê",
    "C": "cê",
    "D": "dê",
    "E": "e",
    "F": "efe",
    "G": "gê",
    "H": "agá",
    "I": "i",
    "J": "jota",
    "K": "cá",
    "L": "ele",
    "M": "eme",
    "N": "ene",
    "O": "ó",
    "P": "pê",
    # The ABL name of the letter Q is "quê" ("cê" is the name of C).
    "Q": "quê",
    "R": "erre",
    "S": "esse",
    "T": "tê",
    "U": "u",
    "V": "vê",
    "W": "dáblio",
    "X": "xis",
    "Y": "ípsilon",
    "Z": "zê",
}

AcronymReading = Literal["word", "spell"]


def _readings(reading: AcronymReading, tokens: str) -> dict[str, AcronymReading]:
    return dict.fromkeys(tokens.split(), reading)


# Curated readings of common Brazilian acronyms (P1-4).  The press style rule
# for acronyms (Manual da Redação da Folha de S.Paulo, entry "sigla"; the
# Estadão manual has the same rule) ties spelling to pronunciation: an
# acronym of four or more letters is written with only its initial capital
# when it is pronounced as a word (Petrobras, Anvisa, Detran, Fifa, Nasa,
# Unesco) and in full capitals when it is spelled letter by letter (IBGE,
# INSS, IPVA, FGTS).  The lists below follow that rule; three-letter entries,
# for which the rule gives no evidence, record established Brazilian usage
# ("o SUS", "a USP", "a ONU" are words; "o STF", "a CLT" are spelled).
_ACRONYM_READING: Final[dict[str, AcronymReading]] = {
    **_readings(
        "word",
        # bodies, agencies and programmes
        "ONU OTAN UNESCO UNICEF FAO OPAS FIFA UEFA CONMEBOL NASA ESA OPEP NAFTA "
        "MERCOSUL BRICS FUNAI FUNASA FUNARTE IBAMA INCRA EMBRAPA EMBRATEL SEBRAE "
        "SENAI SENAC SESC SESI PROCON DETRAN CONTRAN DENATRAN ANVISA ANATEL ANEEL "
        "ANAC ANCINE ABIN CADE CAPES INEP INPE INMET INMETRO IPEA IPHAN DIEESE "
        "CAGED CONAB SUSEP SEFAZ SABESP FIOCRUZ PETROBRAS ELETROBRAS SERASA BOVESPA "
        "IBOVESPA NASDAQ MEC SUS SAMU UPA ENEM ENADE SISU PROUNI FIES IDEB PAC "
        "PEC BOPE SELIC COPOM DARF DANFE MEI TED DOC SAC PIX PIS COFINS PIB "
        # universities and schools
        "USP UNICAMP UNESP UNIFESP UERJ UFBA PUC FUVEST CEFET FATEC ETEC ITA IME "
        # health and technology
        "AIDS COVID LED RAM ROM PIN ISO ONG ECA LOA OK "
        # pre-existing word readings kept as they were (see docs/IMPROVEMENTS-2026-12.md)
        "DNA HIV",
    ),
    **_readings(
        "spell",
        # taxes, documents and social security
        "IBGE IPVA IPTU INSS FGTS CPF CNPJ RG CNH CEP DDD ICMS IPI IOF IR IRPF "
        "CSLL ISS CLT CDB CDI LCI LCA IPCA IGPM INPC CET SPC CVV QR NF "
        # courts, police and government
        "STF STJ TSE TST TCU TCE TRE TRT TRF TJ CNJ CNMP AGU CGU PGR MPF MP DPU "
        "PF PM PRF GCM IML CPI OAB ABNT DER BNDES CEF BB BC BCB CVM ANS ANTT ANP "
        # parties, international bodies and countries
        "PT PSDB MDB PSB PDT PL PP OMS OMC OIT OCDE OEA FMI UE EUA URSS FBI "
        "CBF NBA NFL UFC "
        # universities
        "UFRJ UFMG UFPE UFSC UFRGS UFF UNB FGV "
        # health and technology
        "GPS UTI UBS AVC DPOC TDAH PCR IMC RNA TV PC HD SSD CPU GPU API PDF URL "
        "HTML HTTP USB HDMI IP VPN SMS TI IA RH CRM ERP JPG PNG CD DVD LCD "
        # clothing sizes; "século XL" does not go through this lexicon
        "XL XXL",
    ),
}

# Spelling of Portuguese syllables used by the pronounceability heuristic: an
# optional onset (one consonant, a muta cum liquida cluster such as "br"/"pl",
# or the digraphs ch/lh/nh), a vowel nucleus of up to two letters (diphthongs)
# and an optional coda from the consonants that may close a Portuguese
# syllable (l, r, s, m, n, x, z, plus "ns"/"rs").  Cunha & Cintra, chapter
# "Fonética e fonologia" (encontros consonantais, sílaba).
_SYLLABLE: Final = (
    r"(?:[BCDFGKPT][LR]|VR|CH|LH|NH|[BCDFGHJKLMNPQRSTVWXZ])?"
    r"[AEIOU]{1,2}"
    r"(?:NS|RS|[LRSMNXZ])?"
)
_PRONOUNCEABLE_RE: Final = re.compile(rf"(?:{_SYLLABLE})+")
_MIN_HEURISTIC_WORD: Final = 4
_LONG_CAPS_WORD: Final = 6

_ROMAN_RE: Final = re.compile(r"[IVXLCDM]+")


def spell_letters(key: str) -> str:
    """Portuguese letter names of an uppercase token ("CD" -> "cê dê")."""
    return " ".join(_LETTER_NAMES[char] for char in key if char in _LETTER_NAMES)


def _reads_as_word(key: str) -> bool:
    """Pronounceability fallback for acronyms outside the curated lexicon.

    All-caps words longer than six letters are ordinary words written in
    capitals ("PETROBRAS", "URGENTE").  From four letters on, a token that
    contains a consonant and splits into Portuguese syllables is read as a
    word ("FIFA", "DETRAN"); anything else is spelled ("IBGE": no Portuguese
    syllable starts with "bg").  Shorter tokens are spelled.
    """
    if len(key) > _LONG_CAPS_WORD:
        return True
    if len(key) < _MIN_HEURISTIC_WORD or not re.search(r"[^AEIOU]", key):
        return False
    return _PRONOUNCEABLE_RE.fullmatch(key) is not None


def is_known_acronym(key: str, options: Options) -> bool:
    """Tell whether the lexicon or the caller fixes the reading of ``key``."""
    return key in _ACRONYM_READING or key in options.acronym_overrides


def spell_acronym(token: str, options: Options | None = None) -> str:
    """Voice a single acronym (uppercase token) in pt-BR."""
    if not isinstance(token, str):
        raise TypeError("token must be a str")
    key = token.strip().upper()
    if not key:
        raise ValueError("empty acronym")
    opts = options if options is not None else Options()
    # Decision order (P1-4): user override, curated lexicon, roman numeral,
    # pronounceability heuristic.
    override = opts.acronym_overrides.get(key)
    if override is not None:
        if override == "spell":
            return spell_letters(key)
        if override == "word":
            return key.lower()
        return override
    reading = _ACRONYM_READING.get(key)
    if reading is not None:
        return key.lower() if reading == "word" else spell_letters(key)
    if _ROMAN_RE.fullmatch(key):
        try:
            return spell_roman(key, context=opts.roman_context, options=opts)
        except ValueError:
            # e.g. "IIII" is not a canonical roman numeral; it is an acronym.
            pass
    return key.lower() if _reads_as_word(key) else spell_letters(key)


# "D." after one of these is a label or a middle initial, not "Dom".  The names
# are the most frequent given names in Brazil (IBGE, "Nomes no Brasil"); any
# other capitalised word is decided by _is_middle_initial.
_NOT_DOM_BEFORE: Final[frozenset[str]] = frozenset(
    [
        *("vitamina", "opção", "letra", "alternativa", "item", "classe", "grupo", "bloco"),
        *("plano", "série", "turma", "tipo", "hepatite", "parte", "anexo", "ala", "questão"),
        *("maria", "josé", "ana", "joão", "antônio", "francisco", "carlos", "paulo", "pedro"),
        *("lucas", "luiz", "luis", "marcos", "gabriel", "rafael", "francisca", "antônia"),
        *("adriana", "juliana", "márcia", "fernanda", "patrícia", "aline", "sandra", "camila"),
    ]
)


# Names that usually follow "Dom", and places named after them ("Rua D. Hélder").
_DOM_NAMES: Final[frozenset[str]] = frozenset(
    ["pedro", "joão", "maria", "josé", "manuel", "afonso", "sebastião", "bosco", "hélder"]
)
_DOM_PLACES: Final[frozenset[str]] = frozenset(
    [
        *("rua", "avenida", "praça", "largo", "travessa", "alameda", "colégio", "escola"),
        *("hospital", "igreja", "teatro", "parque", "ponte", "rei", "imperador", "príncipe"),
        *("bispo", "arcebispo", "cardeal"),
    ]
)


def _is_middle_initial(before: str, after: str) -> bool:
    """Tell "Roberto D. Souza" from "Rua D. Pedro", given the text around "D."."""
    previous = before.split()[-1] if before else ""
    if previous.lower() in _NOT_DOM_BEFORE:
        return True
    if not re.fullmatch(r"[A-ZÀ-Ý][a-zà-ÿ]+", previous) or previous.lower() in _DOM_PLACES:
        return False
    following = re.match(r"[^\W\d_]+", after)
    return following is not None and following.group().lower() not in _DOM_NAMES


# Abbreviations that often end a sentence: their dot is also the full stop when
# a capital follows ("Pão, leite etc. Depois volte.").
_SENTENCE_FINAL: Final[frozenset[str]] = frozenset({"etc.", "ltda.", "s.a.", "a.c.", "d.c."})
_NEW_SENTENCE_RE: Final = re.compile(r"[ \t]+[A-ZÀ-Ý]")


def _abbreviation_handler(match: re.Match[str], ctx: MatchContext) -> str:
    raw = match.group()
    entry = ABBREVIATIONS.get(raw)
    if entry is None:
        # Case-insensitive match (e.g. "Dr" written lowercase by the user).
        entry = next(
            (
                candidate
                for candidate in ABBREVIATIONS.values()
                if candidate.written.lower() == raw.lower()
            ),
            None,
        )
    if entry is None:  # pragma: no cover - defensive
        return raw
    before = ctx.before(match.start()).rstrip()
    after = ctx.after(match.end()).lstrip()
    if raw == "D." and _is_middle_initial(before, after):
        return raw
    if entry.preceded_by_number is not None and before[-1:].isdigit():
        return entry.preceded_by_number
    if entry.followed_by_number is not None and after[:1].isdigit():
        return entry.followed_by_number
    if raw.lower() in _SENTENCE_FINAL and _NEW_SENTENCE_RE.match(ctx.after(match.end())):
        return f"{entry.spoken}."
    return entry.spoken


def _acronym_handler(match: re.Match[str], ctx: MatchContext) -> str:
    return spell_acronym(match.group(), ctx.options)


_ACRONYM_NUMBER_PATTERN: Final = r"\b(?P<an_acronym>[A-Z]{2,8})-(?P<an_number>\d{1,6})\b"


def _acronym_number_handler(match: re.Match[str], ctx: MatchContext) -> str:
    acronym = match.group("an_acronym")
    number = match.group("an_number")
    return f"{spell_acronym(acronym, ctx.options)} {spell_number(number, options=ctx.options)}"


# Codes such as "AZ1234" are read as letters followed by digit-by-digit
# digits (the same grouping convention used for CPF/CEP in identifiers.py).
_ALPHANUMERIC_PATTERN: Final = r"\b(?P<ac_letters>[A-Z]{2,8})(?P<ac_digits>\d{1,8})\b"


def _alphanumeric_handler(match: re.Match[str], ctx: MatchContext) -> str:
    letters, digits = match.group("ac_letters", "ac_digits")
    spoken_letters = [_LETTER_NAMES[char] for char in letters if char in _LETTER_NAMES]
    spoken_digits = [digit_word(int(char)) for char in digits]
    return " ".join([*spoken_letters, *spoken_digits])


def _volume_handler(match: re.Match[str], ctx: MatchContext) -> str:
    return "volume"


# Legal citations (P2-7).  Lei Complementar 95/1998, art. 10, structures laws
# into artigos, parágrafos (sign "§"), incisos and alíneas; the abbreviations
# "art.", "§", "inc." and "al." are expanded only where they cite a number
# (or, for "al.", a letter), so "pop art." and "Apple Inc." are untouched.
_LEGAL_WORDS: Final[dict[str, str]] = {
    "art.": "artigo",
    "arts.": "artigos",
    "§": "parágrafo",
    "§§": "parágrafos",
    "inc.": "inciso",
    "al.": "alínea",
}
_LEGAL_PATTERN: Final = (
    r"(?<!\w)(?:(?i:arts?\.)|§§?|inc\.)(?=\s*(?:\d|único\b))"
    r"|(?<!\w)al\.(?=\s*(?:\(?[a-z]\)|[\"'“‘][a-z][\"'”’])(?!\w))"
)


def _legal_handler(match: re.Match[str], ctx: MatchContext) -> str:
    return _LEGAL_WORDS[match.group().lower()]


ABBREVIATION_MATCHERS: Final[tuple[Matcher, ...]] = (
    # "v. 2" is "volume dois" in citations (ABNT NBR 6023 uses "v." for
    # volume).  Only before a number, so a lone "v." is left alone.
    Matcher("volume_short", r"(?<!\w)v\.(?=\s*\d)", _volume_handler),
    Matcher("legal_abbreviation", _LEGAL_PATTERN, _legal_handler),
    Matcher("acronym_number", _ACRONYM_NUMBER_PATTERN, _acronym_number_handler),
    Matcher("alphanumeric_code", _ALPHANUMERIC_PATTERN, _alphanumeric_handler),
    Matcher(
        "abbreviation",
        rf"(?<!\w)(?i:{_ABBREVIATION_PATTERN})(?!\w)",
        _abbreviation_handler,
    ),
    # No upper length bound: long all-caps words ("PETROBRAS") are read as
    # words by spell_acronym instead of being left untouched.
    Matcher("acronym", r"\b[A-Z]{2,}\b", _acronym_handler),
)

_ABBREV_RE, _ABBREV_HANDLERS = compose(ABBREVIATION_MATCHERS)


def normalize_abbreviations(text: str, options: Options | None = None) -> str:
    """Normalize dictionary abbreviations and acronyms in a string."""
    if options is None:
        options = Options()
    return apply_matchers(text, _ABBREV_RE, _ABBREV_HANDLERS, options)
