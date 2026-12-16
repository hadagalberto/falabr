"""Date/time/decade/century vectors, including invalid-date vectors."""

from __future__ import annotations

import pytest

from falabr import normalize, normalize_datetime

DATE_CASES: tuple[tuple[str, str], ...] = (
    ("05/03/2026", "cinco de março de dois mil e vinte e seis"),
    ("5/3/2026", "cinco de março de dois mil e vinte e seis"),
    ("05/03/26", "cinco de março de vinte e seis"),
    ("2026-03-05", "cinco de março de dois mil e vinte e seis"),
    ("5 de mar.", "cinco de março"),
    ("5 de março", "cinco de março"),
    ("5 de Março de 2026", "cinco de março de dois mil e vinte e seis"),
    ("1 de janeiro", "um de janeiro"),
    ("25 de dezembro de 2025", "vinte e cinco de dezembro de dois mil e vinte e cinco"),
    # SPEC.md: a valid bare d/m is a DATE by default.  a57e3a1 inverted this
    # rule and rewrote these six expectations to fractions; restore the date
    # readings (milestone 7).  Only a partitive "do/da/dos/das/de + noun" or a
    # following measure noun makes a d/m pair a fraction.
    ("05/03", "cinco de março"),
    ("dia 5/3", "dia cinco de março"),
    ("data 5/3", "data cinco de março"),
    ("31/12", "trinta e um de dezembro"),
    ("1/2", "um de fevereiro"),
    ("3/4", "três de abril"),
    ("12/10", "doze de outubro"),
    ("5/3", "cinco de março"),
)

TIME_CASES: tuple[tuple[str, str], ...] = (
    ("14h", "quatorze horas"),
    ("14h30", "quatorze horas e trinta minutos"),
    ("14:30", "quatorze horas e trinta minutos"),
    ("14h30min", "quatorze horas e trinta minutos"),
    ("1h", "uma hora"),
    ("2h", "duas horas"),
    ("0h", "zero horas"),
    ("2h da manhã", "duas horas da manhã"),
    ("3h da madrugada", "três horas da madrugada"),
    ("18h da tarde", "dezoito horas da tarde"),
    ("20h da noite", "vinte horas da noite"),
    ("9h05", "nove horas e cinco minutos"),
    ("14:01", "quatorze horas e um minuto"),
)

PERIOD_CASES: tuple[tuple[str, str], ...] = (
    ("século XXI", "século vinte e um"),
    ("séc. XX", "século vinte"),
    ("sec. IV", "século quatro"),
    ("século 21", "século vinte e um"),
    ("anos 90", "anos noventa"),
    ("anos 2000", "anos dois mil"),
    ("década de 80", "década de oitenta"),
)

WEEKDAY_CASES: tuple[tuple[str, str], ...] = (
    ("seg.", "segunda-feira"),
    ("Seg.", "segunda-feira"),
    ("ter.", "terça-feira"),
    ("qua.", "quarta-feira"),
    ("qui.", "quinta-feira"),
    ("sex.", "sexta-feira"),
    ("sáb.", "sábado"),
    ("dom.", "domingo"),
)

DATETIME_INVALID_CASES: tuple[str, ...] = (
    "32/13/2026",
    "2026-13-40",
    "99/99/9999",
)

ALL_CASES: tuple[tuple[str, str], ...] = DATE_CASES + TIME_CASES + PERIOD_CASES + WEEKDAY_CASES


@pytest.mark.parametrize(("source", "expected"), ALL_CASES)
def test_datetime_entity(source: str, expected: str) -> None:
    assert normalize_datetime(source) == expected


@pytest.mark.parametrize("source", DATETIME_INVALID_CASES)
def test_datetime_entity_invalid_date_is_preserved(source: str) -> None:
    assert normalize_datetime(source) == source


def test_datetime_entity_in_context() -> None:
    assert normalize("Dia 05/03, às 14h30") == (
        "Dia cinco de março, às quatorze horas e trinta minutos"
    )


def test_decade_and_century_in_context() -> None:
    assert normalize("Nos anos 90, no século XX") == "Nos anos noventa, no século vinte"


# A clock has minutes and seconds 0-59.  An impossible time is never voiced as
# one ("doze horas e sessenta minutos"), just as an impossible date is never
# voiced as a date.  A bare "N:NN" takes the "X a Y" reading already used for
# the same notation in "16:9"; other shapes are preserved.  Hours are not
# checked: "36:00" and "25h" are durations.
INVALID_CLOCK_CASES: tuple[tuple[str, str], ...] = (
    ("25:99", "vinte e cinco a noventa e nove"),
    ("12:60", "doze a sessenta"),
    ("14h75", "14h75"),
    ("14:30:75", "14:30:75"),
    ("16:90 da tarde", "16:90 da tarde"),
)

VALID_CLOCK_EDGE_CASES: tuple[tuple[str, str], ...] = (
    ("23:59", "vinte e três horas e cinquenta e nove minutos"),
    ("14:59:59", "quatorze horas e cinquenta e nove minutos e cinquenta e nove segundos"),
    ("36:00", "trinta e seis horas"),
    # A single minute digit after "h" was matched but silently dropped.
    ("14h5", "quatorze horas e cinco minutos"),
)


@pytest.mark.parametrize(("source", "expected"), INVALID_CLOCK_CASES + VALID_CLOCK_EDGE_CASES)
def test_clock_minutes_and_seconds_are_validated(source: str, expected: str) -> None:
    assert normalize_datetime(source) == expected
    assert normalize(source) == expected
