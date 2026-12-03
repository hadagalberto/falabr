"""Unit entity: SI and common pt-BR units with singular/plural agreement.

A value other than exactly one takes the plural form: ``1 km`` ->
"um quilômetro", ``1,5 km`` -> "um vírgula cinco quilômetros".
"""

from __future__ import annotations

import re
from typing import Final

from ..numbers import spell_ordinal
from ..options import Gender, Options
from ._common import MatchContext, Matcher, apply_matchers, compose, decimal_value, spell_numeric

__all__ = ["UNIT_MATCHERS", "normalize_units"]

# symbol -> (singular, plural)
_UNITS: Final[dict[str, tuple[str, str]]] = {
    "km/h": ("quilômetro por hora", "quilômetros por hora"),
    "km²": ("quilômetro quadrado", "quilômetros quadrados"),
    "km³": ("quilômetro cúbico", "quilômetros cúbicos"),
    "m/s": ("metro por segundo", "metros por segundo"),
    "mg/dL": ("miligrama por decilitro", "miligramas por decilitro"),
    "m²": ("metro quadrado", "metros quadrados"),
    "m³": ("metro cúbico", "metros cúbicos"),
    "Mbps": ("megabit por segundo", "megabits por segundo"),
    "kbps": ("quilobit por segundo", "quilobits por segundo"),
    "GB": ("gigabyte", "gigabytes"),
    "MB": ("megabyte", "megabytes"),
    "KB": ("quilobyte", "quilobytes"),
    "TB": ("terabyte", "terabytes"),
    "kWh": ("quilowatt-hora", "quilowatt-horas"),
    "kW": ("quilowatt", "quilowatts"),
    "km": ("quilômetro", "quilômetros"),
    "cm": ("centímetro", "centímetros"),
    "mm": ("milímetro", "milímetros"),
    "kg": ("quilograma", "quilogramas"),
    "mg": ("miligrama", "miligramas"),
    "ml": ("mililitro", "mililitros"),
    "min": ("minuto", "minutos"),
    "°C": ("grau Celsius", "graus Celsius"),
    "°F": ("grau Fahrenheit", "graus Fahrenheit"),
    # "º" (U+00BA, the masculine ordinal indicator) is a frequent typo for the
    # degree sign "°" (U+00B0) in "25ºC"; before C/F it can only be a degree.
    "ºC": ("grau Celsius", "graus Celsius"),
    "ºF": ("grau Fahrenheit", "graus Fahrenheit"),
    # Uppercase "L" is the SI-accepted litre symbol (BIPM SI Brochure, 9th
    # ed., table 8: "L or l").  It is only expanded right after a number and
    # never as a prefix label (see _PREFIX_UNIT_PATTERN).
    "L": ("litro", "litros"),
    "Ah": ("ampere-hora", "ampere-horas"),
    "Hz": ("hertz", "hertz"),
    "ha": ("hectare", "hectares"),
    "m": ("metro", "metros"),
    "g": ("grama", "gramas"),
    "l": ("litro", "litros"),
    "W": ("watt", "watts"),
    "V": ("volt", "volts"),
    "A": ("ampere", "amperes"),
    "h": ("hora", "horas"),
    "s": ("segundo", "segundos"),
}

_UNIT_PATTERN: Final = "|".join(
    re.escape(symbol) for symbol in sorted(_UNITS, key=len, reverse=True)
)
_NUMBER: Final = r"-?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?"
_UNIT_RE_BODY: Final = rf"(?<![\w])({_NUMBER})\s*({_UNIT_PATTERN})\b"


def _voiced_unit(symbol: str, number_text: str, ctx: MatchContext) -> str:
    singular, plural = _UNITS[symbol]
    value = decimal_value(number_text)
    noun = singular if value == 1 else plural
    # "hora" is feminine; all other unit nouns in the table are masculine.
    gender: Gender = "f" if symbol == "h" else "m"
    return f"{spell_numeric(number_text, ctx.options, gender=gender)} {noun}"


def _unit_handler(match: re.Match[str], ctx: MatchContext) -> str:
    raw = match.group()
    number_match = re.match(_NUMBER, raw)
    assert number_match is not None
    number_text = number_match.group()
    symbol = raw[len(number_text) :].strip()
    return _voiced_unit(symbol, number_text, ctx)


# Named inner groups: ``compose`` wraps every matcher in a numbered named
# group, so positional group indices would refer to the *other* matcher's
# groups when a unit_reverse match wins.
_PREFIX_UNIT_PATTERN: Final = "|".join(
    re.escape(symbol) for symbol in sorted(_UNITS, key=len, reverse=True) if symbol != "L"
)
_REVERSE_UNIT_RE_BODY: Final = (
    rf"(?<![\w])(?P<rev_symbol>{_PREFIX_UNIT_PATTERN})\s*(?P<rev_number>{_NUMBER})\b"
)

# A bare degree sign after a number is an angle or a temperature: "grau(s)".
# A typed "°" is also a common stand-in for the ordinal "º" ("1° lugar", "1°
# de maio"), so a following ordinal cue keeps the ordinal reading.
_ORDINAL_CUES: Final = (
    r"lugar|colocad[oa]s?|andar|ano|turno|tempo|semestre|trimestre|bimestre|"
    r"período|grau|dia|vez|edição|mandato|escalão|ciclo|de\s+(?i:"
    + "|".join(
        (
            "janeiro",
            "fevereiro",
            "março",
            "abril",
            "maio",
            "junho",
            "julho",
            "agosto",
            "setembro",
            "outubro",
            "novembro",
            "dezembro",
        )
    )
    + r")"
)
_DEGREE_RE_BODY: Final = (
    rf"(?<![\w])(?P<deg_number>{_NUMBER})\s*°(?![CF]\b)(?!\s*(?:{_ORDINAL_CUES})\b)"
)


def _degree_handler(match: re.Match[str], ctx: MatchContext) -> str:
    number_text = match.group("deg_number")
    noun = "grau" if decimal_value(number_text) == 1 else "graus"
    return f"{spell_numeric(number_text, ctx.options)} {noun}"


def _degree_ordinal_handler(match: re.Match[str], ctx: MatchContext) -> str:
    number_text = match.group("do_number")
    try:
        return spell_ordinal(int(number_text))
    except ValueError:
        return f"{spell_numeric(number_text, ctx.options)} graus"


def _reverse_unit_handler(match: re.Match[str], ctx: MatchContext) -> str:
    symbol = match.group("rev_symbol")
    number_text = match.group("rev_number")
    assert symbol is not None
    assert number_text is not None
    # A unit written before the number ("km 23") is a label, so it stays in
    # the singular: "quilômetro vinte e três".
    singular = _UNITS[symbol][0]
    gender: Gender = "f" if symbol == "h" else "m"
    number_words = spell_numeric(number_text, ctx.options, gender=gender)
    return f"{singular} {number_words}"


UNIT_MATCHERS: Final[tuple[Matcher, ...]] = (
    Matcher("unit", _UNIT_RE_BODY, _unit_handler),
    Matcher("unit_prefix", _REVERSE_UNIT_RE_BODY, _reverse_unit_handler),
    Matcher("degree", _DEGREE_RE_BODY, _degree_handler),
    Matcher(
        "degree_ordinal",
        rf"(?<![\w])(?P<do_number>\d{{1,6}})\s*°(?=\s*(?:{_ORDINAL_CUES})\b)",
        _degree_ordinal_handler,
    ),
)

_UNITS_RE, _UNITS_HANDLERS = compose(UNIT_MATCHERS)


def normalize_units(text: str, options: Options | None = None) -> str:
    """Normalize number+unit expressions in a string."""
    if options is None:
        options = Options()
    return apply_matchers(text, _UNITS_RE, _UNITS_HANDLERS, options)
