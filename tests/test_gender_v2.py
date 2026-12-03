"""Number/noun agreement in running text, second round (plan item P1-2).

Expected values follow the agreement rules in Celso Cunha & Lindley Cintra,
*Nova Gramática do Português Contemporâneo*, chapter "Numerais":

* "um"/"dois" and the hundreds from "duzentos" on vary in gender and agree
  with the counted noun ("duas casas", "duzentas pessoas");
* "mil" is invariable, so the numeral in front of it agrees with the noun
  that follows "mil" ("duas mil pessoas", "vinte e uma mil mulheres");
* "milhão"/"bilhão" are masculine nouns: their multiplier agrees with them,
  not with the counted noun ("dois milhões de pessoas").

Noun genders: VOLP (Academia Brasileira de Letras).  "mão" is feminine;
"telefonema" belongs to the masculine nouns in -ma of Greek origin listed by
Cunha & Cintra ("o telefonema", "o problema").  An adjective between the
numeral and the noun does not change the agreement ("duas grandes casas").
"""

from __future__ import annotations

import io

import pytest

from falabr import normalize
from falabr.cli import main

AGREEMENT_CASES: tuple[tuple[str, str], ...] = (
    ("2 mil pessoas", "duas mil pessoas"),
    ("21 mil mulheres", "vinte e uma mil mulheres"),
    ("200 mil pessoas", "duzentas mil pessoas"),
    ("32 mil vagas", "trinta e duas mil vagas"),
    ("2 grandes casas", "duas grandes casas"),
    ("2 mãos", "duas mãos"),
    ("2 telefonemas", "dois telefonemas"),
    # A number must never agree with a noun on the next line.
    ("linha um 1\nlinha dois 2", "linha um um\nlinha dois dois"),
    ("200 mil pessoas e 2 milhões de pessoas", "duzentas mil pessoas e dois milhões de pessoas"),
    # No regression on the masculine -a nouns.
    ("2 problemas", "dois problemas"),
)


@pytest.mark.parametrize(("source", "expected"), AGREEMENT_CASES)
def test_agreement(source: str, expected: str) -> None:
    assert normalize(source) == expected


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        # -ção, -são, -dade, -gem nouns are feminine (Cunha & Cintra, "Gênero
        # dos substantivos"); "coração" is the classic masculine exception.
        ("2 canções", "duas canções"),
        ("2 versões", "duas versões"),
        ("2 cidades", "duas cidades"),
        ("2 garagens", "duas garagens"),
        ("2 corações", "dois corações"),
        # -ema is not a rule: "gema" is feminine (VOLP).
        ("2 gemas", "duas gemas"),
        ("2 cores", "duas cores"),
        ("2 leis", "duas leis"),
        ("2 vezes", "duas vezes"),
        ("2 idiomas", "dois idiomas"),
        # Punctuation also ends the noun phrase.
        ("eram 2. Casas", "eram dois. Casas"),
        ("eram 2: casas", "eram dois: casas"),
        # "mil" is only looked past right after the number.
        ("2 mil reais", "dois mil reais"),
        ("2 mil", "dois mil"),
    ],
)
def test_agreement_extra(source: str, expected: str) -> None:
    assert normalize(source) == expected


def test_cli_does_not_agree_across_lines(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO("linha um 1\nlinha dois 2\n"))
    assert main([]) == 0
    # P3-11 strips the trailing newline of stdin, so no empty line is printed.
    assert capsys.readouterr().out.splitlines() == ["linha um um", "linha dois dois"]
