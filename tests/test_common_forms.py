"""Frequent written forms that used to come out as garbage (plan item P1-5).

Sources and reasoning for the expected readings:

* Month/year: a month and year are said "<mês> de <ano>", the same
  preposition as in a full date ("15 de março de 2018", the date line of the
  Manual de Redação da Presidência da República); "08/2025" and "jan/2025"
  abbreviate that phrase.  A month above 12 is not a month, so "13/2025" must
  not become one.
* Degrees: the SI names the unit "grau Celsius" (BIPM, *The International
  System of Units*, 9th ed., table 4); "º" (U+00BA, ordinal indicator) before
  "C" is a typo for "°" (U+00B0).  A bare "°" after a number is "grau(s)".
* Litre: the SI accepts both "l" and "L" as the litre symbol (BIPM SI
  Brochure, 9th ed., table 8).  A lone "L" is not a unit.
* "1.º"/"2.ª": "1.º" and "1º" are two spellings of the same abbreviated
  ordinal (the dot only marks the abbreviation, the style used in Portugal),
  so the reading is the ordinal itself.
* "14:30:15": the clock reading already used for "14:30" ("quatorze horas e
  trinta minutos") extended with "e quinze segundos".
* "3ª feira": the weekday names are compounds "segunda-feira" ...
  "sexta-feira" (VOLP).
* "v. 2": ABNT NBR 6023 abbreviates "volume" as "v." in references.
* "1,2 milhão": the noun agrees with the integer part ("um vírgula dois
  milhão"); this must not change.
"""

from __future__ import annotations

import pytest

from falabr import normalize

COMMON_FORMS: tuple[tuple[str, str], ...] = (
    ("08/2025", "agosto de dois mil e vinte e cinco"),
    ("jan/2025", "janeiro de dois mil e vinte e cinco"),
    ("25ºC", "vinte e cinco graus Celsius"),
    ("3°", "três graus"),
    ("25°", "vinte e cinco graus"),
    ("1.º lugar", "primeiro lugar"),
    ("2.ª", "segunda"),
    ("14:30:15", "quatorze horas e trinta minutos e quinze segundos"),
    ("2 L de água", "dois litros de água"),
    ("3ª feira", "terça-feira"),
    ("v. 2", "volume dois"),
)


@pytest.mark.parametrize(("source", "expected"), COMMON_FORMS)
def test_common_forms(source: str, expected: str) -> None:
    assert normalize(source) == expected


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("1/2025", "janeiro de dois mil e vinte e cinco"),
        ("set/2024", "setembro de dois mil e vinte e quatro"),
        ("1 L", "um litro"),
        ("1°", "um grau"),
        ("1°C", "um grau Celsius"),
        ("14:00:01", "quatorze horas e um segundo"),
        ("6ª-feira", "sexta-feira"),
        ("5ª feira", "quinta-feira"),
        ("o 1.000º cliente", "o milésimo cliente"),
        # A typed "°" followed by an ordinal cue is the ordinal "º".
        ("1° lugar", "primeiro lugar"),
        ("1° de maio", "primeiro de maio"),
        ("Livro v. 2", "Livro volume dois"),
    ],
)
def test_common_forms_extra(source: str, expected: str) -> None:
    assert normalize(source) == expected


def test_invalid_month_is_not_a_month() -> None:
    spoken = normalize("13/2025")
    assert not any(
        month in spoken for month in ("janeiro", "fevereiro", "dezembro", "treze de", "de dois mil")
    )


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("L", "L"),
        ("L 2", "L dois"),  # a prefix "L" is a label, not a litre
        ("1,2 milhão", "um vírgula dois milhão"),
        ("1/1000", "um milésimo"),  # not "janeiro de mil"
        ("21º", "vigésimo primeiro"),  # a bare "º" stays an ordinal
        ("v. de", "v. de"),  # "v." without a number is not expanded
    ],
)
def test_common_forms_negative(source: str, expected: str) -> None:
    assert normalize(source) == expected
