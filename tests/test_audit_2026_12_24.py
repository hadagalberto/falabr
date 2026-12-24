"""Regression vectors of the 2026-12-24 audit (docs/AUDIT-2026-12-24.md).

Expected values are written by hand from the pt-BR grammar cited per table.
"""

from __future__ import annotations

import pytest

from falabr import normalize


# A capital letter before a number is an article, a preposition or a label,
# never "ampere"/"volt"; only "km" marks a road position (tests/test_milestone6.py).
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("A 10 km daqui", "A dez quilômetros daqui"),
        ("A 5 dias do Natal", "A cinco dias do Natal"),
        ("Plano A 3", "Plano A três"),
        ("ha 5 anos", "ha cinco anos"),
        ("50 cm2", "cinquenta cm2"),
        ("Km 23", "quilômetro vinte e três"),
    ],
)
def test_letter_before_number_is_not_a_unit(source: str, expected: str) -> None:
    assert normalize(source) == expected
