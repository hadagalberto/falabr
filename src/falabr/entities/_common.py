"""Shared machinery for the entity matchers used by the normalization pipeline.

Every entity module exposes :class:`Matcher` objects: a regex pattern plus a
handler.  :func:`compose` merges them into a single ordered alternation so the
pipeline is a single left-to-right scan; Python's regex alternation gives the
first listed alternative priority at any given position, which is how more
specific entities (money, dates, identifiers) win over plain numbers.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from ..numbers import _coerce_decimal, spell_cardinal, spell_number
from ..options import Gender, Options

__all__ = [
    "INLINE_SPACE",
    "MINUS",
    "Handler",
    "MatchContext",
    "Matcher",
    "apply_matchers",
    "compose",
    "digit_word",
    "group_digits",
    "is_long_number",
    "range_link",
    "read_long_number",
    "spell_numeric",
]

# Longest integer (or fractional) part, in digits, that is spoken as a
# cardinal.  Longer runs are order numbers, keys or barcodes; nobody says
# "um quatrilhão ..." for them, so they are read digit by digit instead.
MAX_SPOKEN_DIGITS: Final = 15

_DIGIT_WORDS: Final[tuple[str, ...]] = (
    "zero",
    "um",
    "dois",
    "três",
    "quatro",
    "cinco",
    "seis",
    "sete",
    "oito",
    "nove",
)


# An optional minus sign.  A hyphen glued to the previous word, number or "%"
# is a separator ("10-20%", "5%-10%"), never "menos".
MINUS: Final = r"(?:(?<![\w%])-)?"

# Optional space within a line.  A range never continues on the next line, where
# "-" is a list marker and "A" may start a sentence.
INLINE_SPACE: Final = r"[^\S\r\n]*"

# How much text around a match a handler may look at.  Handlers only need a
# few neighbouring words; slicing the whole remaining text for every match
# made normalization quadratic on long inputs with many entities (P2-9).
CONTEXT_WINDOW: Final = 256


@dataclass(frozen=True, slots=True)
class MatchContext:
    """Read-only context handed to every entity handler."""

    options: Options
    text: str

    def before(self, position: int) -> str:
        """Up to :data:`CONTEXT_WINDOW` characters of text before ``position``."""
        return self.text[max(0, position - CONTEXT_WINDOW) : position]

    def after(self, position: int) -> str:
        """Up to :data:`CONTEXT_WINDOW` characters of text from ``position`` on."""
        return self.text[position : position + CONTEXT_WINDOW]


Handler = Callable[[re.Match[str], MatchContext], str]


@dataclass(frozen=True, slots=True)
class Matcher:
    """A named regex alternative and the function that voices its matches."""

    name: str
    pattern: str
    handler: Handler


def apply_matchers(
    text: str,
    regex: re.Pattern[str],
    handlers: dict[str, Handler],
    options: Options,
) -> str:
    """Apply a composed regex to ``text`` and collapse replacement spacing."""
    pieces: list[str] = []
    cursor = 0
    for match in regex.finditer(text):
        pieces.append(text[cursor : match.start()])
        name = next(n for n in handlers if match.group(n) is not None)
        pieces.append(handlers[name](match, MatchContext(options, text)))
        cursor = match.end()
    pieces.append(text[cursor:])
    return re.sub(r"[ \t]{2,}", " ", "".join(pieces)).strip()


def compose(
    matchers: tuple[Matcher, ...],
) -> tuple[re.Pattern[str], dict[str, Handler]]:
    """Build one compiled alternation and the group-name → handler map."""
    alternatives: list[str] = []
    handlers: dict[str, Handler] = {}
    for matcher in matchers:
        if matcher.name in handlers:
            raise ValueError(f"duplicate matcher name: {matcher.name}")
        group = f"(?P<{matcher.name}>{matcher.pattern})"
        alternatives.append(group)
        handlers[matcher.name] = matcher.handler
    combined = re.compile("|".join(alternatives))
    return combined, handlers


# A preposition before a range already introduces it ("com 10-20%").
_RANGE_PREPOSITION_RE: Final = re.compile(
    r"(?<!\w)(de|entre|com|em|por|para|a|até|sem|sob|sobre)[ \t]+$", re.IGNORECASE
)


def range_link(before: str, first: str, last: str) -> str:
    """Join two spoken numbers as a range, given the text before them.

    "de dez a vinte" by default, "dez a vinte" after a preposition and "dez e
    vinte" after "entre".
    """
    found = _RANGE_PREPOSITION_RE.search(before[-12:])
    if found is None:
        return f"de {first} a {last}"
    return f"{first} {'e' if found.group(1).lower() == 'entre' else 'a'} {last}"


def digit_word(digit: int) -> str:
    """Spoken form of a single decimal digit (masculine)."""
    if not 0 <= digit <= 9:
        raise ValueError("digit must be between 0 and 9")
    return _DIGIT_WORDS[digit]


def group_digits(raw: str, separator: str = ",") -> str:
    """Read a code digit by digit, turning separators into pause markers.

    ``"123.456-09"`` -> ``"um dois três, quatro cinco seis, zero nove"``.
    Parentheses and plus signs are dropped; runs of separators collapse into
    one pause so ``"(11) 91234-5678"`` reads cleanly.
    """
    out: list[str] = []
    pending_separator = False
    for char in raw:
        if char.isdigit():
            if pending_separator and out:
                out[-1] = out[-1] + separator
                pending_separator = False
            out.append(digit_word(int(char)))
        elif char in "()":
            continue
        elif char.isspace() or char in ".-/+":
            if out:
                pending_separator = True
        else:
            # Unknown punctuation: treat as a pause boundary as well.
            if out:
                pending_separator = True
    return " ".join(out)


def _digit_count(text: str) -> int:
    return sum(1 for char in text if char.isdecimal())


def is_long_number(raw: str) -> bool:
    """True when a pt-BR numeric token is too long to be spoken as a cardinal.

    The integer and the fractional part are checked separately against
    :data:`MAX_SPOKEN_DIGITS`.
    """
    integer, _, fraction = raw.partition(",")
    return _digit_count(integer) > MAX_SPOKEN_DIGITS or _digit_count(fraction) > MAX_SPOKEN_DIGITS


def _digit_groups(text: str, separator: str) -> str:
    digits = [digit_word(int(char)) for char in text if char.isdecimal()]
    groups = [" ".join(digits[index : index + 3]) for index in range(0, len(digits), 3)]
    return f"{separator} ".join(groups)


def read_long_number(raw: str, separator: str = ",") -> str:
    """Read a long numeric token digit by digit, in groups of three.

    Groups are counted from the left, the way a code is dictated:
    ``"1234567"`` -> ``"um dois três, quatro cinco seis, sete"``.  A decimal
    comma is read as "vírgula" and a leading minus as "menos".
    """
    text = raw.strip()
    negative = text.startswith("-")
    integer, comma, fraction = text.partition(",")
    words = _digit_groups(integer, separator)
    if comma and _digit_count(fraction):
        words += " vírgula " + _digit_groups(fraction, separator)
    return f"menos {words}" if negative else words


def spell_numeric(raw: str, options: Options, gender: Gender = "m") -> str:
    """Spell a pt-BR numeric substring ('1.234,56', '-3', '1,5').

    Tokens longer than :data:`MAX_SPOKEN_DIGITS` are read digit by digit (see
    :func:`read_long_number`) so running text never fails on a long code.
    """
    if is_long_number(raw):
        return read_long_number(raw, options.digit_group_separator)
    return spell_number(_coerce_decimal(raw), gender=gender, options=options)


def decimal_value(raw: str) -> Decimal:
    """Parse a pt-BR numeric substring into a Decimal."""
    return _coerce_decimal(raw)


def spell_count(value: Decimal, options: Options) -> str:
    """Spell the integer part of a decimal used as a count."""
    return spell_cardinal(int(value), catorze_style=options.catorze_style)
