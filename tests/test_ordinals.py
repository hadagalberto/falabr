"""Ordinal vectors, masculine and feminine (1..999999).

Sources: Cunha & Cintra, *Nova Gramática do Português Contemporâneo* — ordinal
series; ABL/VOLP for "sétimo", "octogésimo", "milésimo"; Brazilian usage for
the univerbated compounds (no "e" between ordinal components).
"""

from __future__ import annotations

import pytest

from falabr import normalize, spell_ordinal

ORDINAL_CASES: tuple[tuple[int, str], ...] = (
    (1, "primeiro"),
    (2, "segundo"),
    (3, "terceiro"),
    (4, "quarto"),
    (5, "quinto"),
    (6, "sexto"),
    (7, "sétimo"),
    (8, "oitavo"),
    (9, "nono"),
    (10, "décimo"),
    (11, "décimo primeiro"),
    (12, "décimo segundo"),
    (15, "décimo quinto"),
    (19, "décimo nono"),
    (20, "vigésimo"),
    (21, "vigésimo primeiro"),
    (25, "vigésimo quinto"),
    (30, "trigésimo"),
    (33, "trigésimo terceiro"),
    (40, "quadragésimo"),
    (50, "quinquagésimo"),
    (60, "sexagésimo"),
    (70, "septuagésimo"),
    (80, "octogésimo"),
    (90, "nonagésimo"),
    (99, "nonagésimo nono"),
    (100, "centésimo"),
    (101, "centésimo primeiro"),
    (110, "centésimo décimo"),
    (111, "centésimo décimo primeiro"),
    (121, "centésimo vigésimo primeiro"),
    (200, "ducentésimo"),
    (300, "trecentésimo"),
    (400, "quadringentésimo"),
    (500, "quingentésimo"),
    (600, "sexcentésimo"),
    (700, "septingentésimo"),
    (800, "octingentésimo"),
    (900, "nongentésimo"),
    (999, "nongentésimo nonagésimo nono"),
    (1000, "milésimo"),
    (1001, "milésimo primeiro"),
    (1021, "milésimo vigésimo primeiro"),
    (1100, "milésimo centésimo"),
    (1234, "milésimo ducentésimo trigésimo quarto"),
    # P1-6 (docs/IMPROVEMENTS-2026-12.md): the thousands multiplier is an
    # ordinal.  The old values ("dois milésimo", "cem milésimo", ...) were
    # copied from falabr's output.  These were checked against num2words and
    # against the ordinal rule in Cunha & Cintra's table (10.000º "décimo
    # milésimo", 100.000º "centésimo milésimo"), not against falabr.
    (2000, "segundo milésimo"),
    (2024, "segundo milésimo vigésimo quarto"),
    (10000, "décimo milésimo"),
    (100000, "centésimo milésimo"),
    (999999, "nongentésimo nonagésimo nono milésimo nongentésimo nonagésimo nono"),
)


@pytest.mark.parametrize(
    ("number", "expected"), ORDINAL_CASES, ids=[str(n) for n, _ in ORDINAL_CASES]
)
def test_ordinal_masculine(number: int, expected: str) -> None:
    assert spell_ordinal(number) == expected


FEMININE_CASES: tuple[tuple[int, str], ...] = (
    (1, "primeira"),
    (2, "segunda"),
    (3, "terceira"),
    (4, "quarta"),
    (7, "sétima"),
    (9, "nona"),
    (10, "décima"),
    (11, "décima primeira"),
    (20, "vigésima"),
    (21, "vigésima primeira"),
    (100, "centésima"),
    (101, "centésima primeira"),
    (121, "centésima vigésima primeira"),
    (200, "ducentésima"),
    (500, "quingentésima"),
    (900, "nongentésima"),
    (1000, "milésima"),
    (1001, "milésima primeira"),
    # P1-6: corrected from the circular "duas milésima"; every component of a
    # feminine compound ordinal is feminine (Cunha & Cintra, "Numerais").
    (2000, "segunda milésima"),
    (2024, "segunda milésima vigésima quarta"),
)


@pytest.mark.parametrize(
    ("number", "expected"), FEMININE_CASES, ids=[str(n) for n, _ in FEMININE_CASES]
)
def test_ordinal_feminine(number: int, expected: str) -> None:
    assert spell_ordinal(number, gender="f") == expected


def test_ordinal_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="between"):
        spell_ordinal(0)
    with pytest.raises(ValueError, match="between"):
        spell_ordinal(1000000)
    with pytest.raises(ValueError, match="between"):
        spell_ordinal(-1)
    with pytest.raises(TypeError):
        spell_ordinal(True)
    with pytest.raises(TypeError):
        spell_ordinal("21")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="gender"):
        spell_ordinal(1, gender="x")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        # P1-6: the ordinal multiplier also applies in running text.  "º"/"ª"
        # pick the gender of the whole compound ordinal.
        ("o 2000º aniversário", "o segundo milésimo aniversário"),
        ("a 3000ª", "a terceira milésima"),
        ("o 10000º visitante", "o décimo milésimo visitante"),
    ],
)
def test_ordinal_thousands_in_text(source: str, expected: str) -> None:
    assert normalize(source) == expected
