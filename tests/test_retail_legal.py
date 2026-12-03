"""Retail installments and legal citations (plan item P2-7).

Sources and reasoning:

* "10x" in Brazilian retail is "dez vezes" ("em dez vezes sem juros"); "vez"
  is a feminine noun (VOLP), so the numeral agrees: "uma vez", "duas vezes".
* Lei Complementar 95/1998, art. 10, structures laws into artigos ("art."),
  parágrafos (sign "§", "§§" for several, "parágrafo único"), incisos
  (roman numerals) and alíneas.  Articles 1 to 9 are ordinals and from 10 on
  cardinals (same article), which is how "art. 5º" and "art. 10" are written.
* Divisions numbered with roman numerals (capítulos, títulos, livros, partes)
  are read with the cardinal, like "século XXI": "Capítulo IV" is "Capítulo
  quatro".
* Dimensions "3 x 4" keep the existing reading "três por quatro".
"""

from __future__ import annotations

import pytest

from falabr import normalize

RETAIL_LEGAL_CASES: tuple[tuple[str, str], ...] = (
    ("em 10x sem juros", "em dez vezes sem juros"),
    ("3x por semana", "três vezes por semana"),
    ("art. 5º, § 2º", "artigo quinto, parágrafo segundo"),
    ("Capítulo IV", "Capítulo quatro"),
    ("3 x 4", "três por quatro"),
)


@pytest.mark.parametrize(("source", "expected"), RETAIL_LEGAL_CASES)
def test_retail_legal(source: str, expected: str) -> None:
    assert normalize(source) == expected


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("1x ao dia", "uma vez ao dia"),
        ("21x sem juros", "vinte e uma vezes sem juros"),
        ("2x de R$ 50", "duas vezes de cinquenta reais"),
        ("pague em 12x.", "pague em doze vezes."),
        ("placar 3x1", "placar três a um"),
        ("Art. 10 e §§ 1º e 2º", "artigo dez e parágrafos primeiro e segundo"),
        ("§ único", "parágrafo único"),
        ("arts. 5º e 6º", "artigos quinto e sexto"),
        ("inc. 3", "inciso três"),
        ("inc. IV", "inciso quatro"),
        ("inciso V", "inciso cinco"),
        ("al. (a)", "alínea (a)"),
        ("cap. II", "capítulo dois"),
        ("capítulo IX", "capítulo nove"),
        ("Parte II do livro", "Parte dois do livro"),
        ("Título III", "Título três"),
    ],
)
def test_retail_legal_extra(source: str, expected: str) -> None:
    assert normalize(source) == expected


@pytest.mark.parametrize("source", ["pop art.", "Parte C"])
def test_retail_legal_untouched(source: str) -> None:
    # "art." without a number is the noun "art"; "Parte C" is a lettered
    # division, not the numeral 100.
    assert normalize(source) == source


def test_score_is_not_an_installment() -> None:
    assert "vezes" not in normalize("o jogo terminou 10x2")


def test_installment_at_end_of_text_and_comparatives() -> None:
    assert normalize("10x") == "dez vezes"
    assert normalize("5x mais rápido") == "cinco vezes mais rápido"


def test_apple_inc_is_not_an_inciso() -> None:
    assert normalize("Apple Inc. II").startswith("Apple Inc.")
