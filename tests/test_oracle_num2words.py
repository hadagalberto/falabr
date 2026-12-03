"""External oracle: compare falabr's number spelling with ``num2words``.

``num2words`` (https://github.com/savoirfairelinux/num2words) is an
independent, established implementation of pt-BR number words.  It is a
test-only dependency (``dev`` extra) and never a runtime dependency of falabr;
the module is skipped when it is not installed.

Known, deliberate differences are normalized before comparing, and each one is
justified below.  Nothing here is derived from falabr's own output.

Cardinals (``num2words(n, lang="pt_BR")``):

* "catorze" vs "quatorze": both spellings are correct (ABL/VOLP); falabr's
  default is ``CatorzeStyle.QUATORZE``, so the oracle's "catorze" is mapped.
* commas: ``num2words`` writes a comma between the thousands and the units
  class ("novecentos e noventa e nove mil, novecentos ...").  Cunha & Cintra
  (*Nova Gramática do Português Contemporâneo*, "Numerais") and Teyssier
  (*Manual de Língua Portuguesa*, pp. 181-182) only use a pause between classes
  of milhão and above; below 10**6 falabr writes no comma.  Commas are dropped
  from both sides before comparing.  Above 10**6 the two libraries also differ
  in where "e" is placed; that style difference is documented in SPEC.md and
  is not compared here.

Ordinals (``num2words(n, lang="pt_BR", to="ordinal")``): see
``_NUM2WORDS_NONSTANDARD_HUNDREDS``.
"""

from __future__ import annotations

import random
import re

import pytest

from falabr import spell_cardinal, spell_ordinal

num2words_module = pytest.importorskip(
    "num2words",
    reason="num2words is a test-only oracle; install it with pip install -e '.[dev]'",
)
num2words = num2words_module.num2words

# num2words is wrong or non-standard on these hundreds ordinals.  The forms
# falabr uses are the classical ones given in the ordinal table of Cunha &
# Cintra (*Nova Gramática do Português Contemporâneo*, "Numerais"):
# trecentésimo, quadringentésimo, sexcentésimo, septingentésimo,
# octingentésimo.  They continue the Latin ordinals quadringentesimus,
# septingentesimus and octingentesimus, so num2words' "quadrigentésimo",
# "septigentésimo" and "octigentésimo" (without the "n") are misspellings;
# "tricentésimo" and "seiscentésimo" are later variants.  Map the oracle's
# words to the classical forms before comparing.
_NUM2WORDS_NONSTANDARD_HUNDREDS: dict[str, str] = {
    "quadrigentésimo": "quadringentésimo",
    "septigentésimo": "septingentésimo",
    "octigentésimo": "octingentésimo",
    "tricentésimo": "trecentésimo",
    "seiscentésimo": "sexcentésimo",
}


def _oracle_cardinal(number: int) -> str:
    text = str(num2words(number, lang="pt_BR"))
    return text.replace(",", "").replace("catorze", "quatorze")


def _oracle_ordinal(number: int) -> str:
    text = str(num2words(number, lang="pt_BR", to="ordinal"))
    return re.sub(
        "|".join(_NUM2WORDS_NONSTANDARD_HUNDREDS),
        lambda match: _NUM2WORDS_NONSTANDARD_HUNDREDS[match.group()],
        text,
    )


def _mismatches(numbers: list[int], ours: object, oracle: object) -> list[tuple[int, str, str]]:
    assert callable(ours)
    assert callable(oracle)
    found: list[tuple[int, str, str]] = []
    for number in numbers:
        mine = str(ours(number)).replace(",", "")
        theirs = str(oracle(number))
        if mine != theirs:
            found.append((number, mine, theirs))
    return found


def test_cardinals_match_num2words_below_one_million() -> None:
    # Every 7th number in 0..999,999 (142,858 values) plus 2,000 seeded random
    # values; one loop keeps the run fast even under coverage tracing.
    rng = random.Random(20261203)
    numbers = [*range(0, 1_000_000, 7), *(rng.randrange(1_000_000) for _ in range(2000))]
    mismatches = _mismatches(numbers, spell_cardinal, _oracle_cardinal)
    assert not mismatches, f"{len(mismatches)} mismatches, first: {mismatches[:5]}"


def test_ordinals_match_num2words_below_one_thousand() -> None:
    mismatches = _mismatches(list(range(1, 1000)), spell_ordinal, _oracle_ordinal)
    assert not mismatches, f"{len(mismatches)} mismatches, first: {mismatches[:5]}"


def test_ordinals_of_whole_thousands_match_num2words() -> None:
    # Every multiple of 1000 from 1000 to 999,000.  This is the range where the
    # thousands multiplier must itself be an ordinal ("segundo milésimo").
    numbers = list(range(1000, 1_000_000, 1000))
    mismatches = _mismatches(numbers, spell_ordinal, _oracle_ordinal)
    assert not mismatches, f"{len(mismatches)} mismatches, first: {mismatches[:5]}"


def test_ordinals_mixed_values_match_num2words() -> None:
    rng = random.Random(7)
    numbers = [rng.randrange(1000, 1_000_000) for _ in range(2000)]
    mismatches = _mismatches(numbers, spell_ordinal, _oracle_ordinal)
    assert not mismatches, f"{len(mismatches)} mismatches, first: {mismatches[:5]}"
