"""Acronym readings, second round (plan item P1-4).

Source for word vs letter-by-letter: the press rule for acronyms (Manual da
Redação da Folha de S.Paulo, entry "sigla"; same rule in the Estadão manual).
Acronyms of four or more letters keep only the initial capital when they are
pronounced as a word ("Petrobras", "Anvisa", "Detran", "Fifa", "Nasa") and
stay in full capitals when they are spelled ("IBGE", "INSS", "IPVA").  For
three letters or fewer the rule gives no evidence; ONU/USP/PT follow
established Brazilian usage and the existing test suite.

Letter names are the ones falabr already uses (ABL alphabet; falabr names E
"e", so "IBGE" is "i bê gê e").
"""

from __future__ import annotations

import pytest

from falabr import Options, normalize, spell_acronym

ACRONYM_CASES: tuple[tuple[str, str], ...] = (
    ("IBGE", "i bê gê e"),
    ("IPVA", "i pê vê á"),
    ("FIFA", "fifa"),
    ("NASA", "nasa"),
    ("DETRAN", "detran"),
    ("ANVISA", "anvisa"),
    ("PETROBRAS", "petrobras"),
    ("INSS", "i ene esse esse"),
    ("PT", "pê tê"),
    ("ONU", "onu"),
    ("USP", "usp"),
)


@pytest.mark.parametrize(("token", "expected"), ACRONYM_CASES)
def test_acronym_reading(token: str, expected: str) -> None:
    assert normalize(token) == expected
    assert spell_acronym(token) == expected


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        # Heuristic, not in the lexicon: Portuguese syllable shapes (Cunha &
        # Cintra, "sílaba"; onset clusters such as "tr", codas r/s/l/m/n).
        ("UNIRIO", "unirio"),  # u-ni-ri-o
        ("FENATRAN", "fenatran"),  # more than six letters: a capitalized word
        ("ABRAS", "abras"),  # a-bras
        ("CONAR", "conar"),  # co-nar
        ("XPTO", "xis pê tê ó"),  # "xpt" is no Portuguese onset
        ("IIII", "i i i i"),  # no consonant: not a word (and not a roman numeral)
        ("ABC", "á bê cê"),  # three letters: spelled unless curated
        # No vowel, so a word reading is impossible.
        ("CNH", "cê ene agá"),
        # The ABL name of the letter Q is "quê".
        ("QR", "quê erre"),
    ],
)
def test_acronym_heuristic(token: str, expected: str) -> None:
    assert spell_acronym(token) == expected


def test_all_caps_sentence_reads_long_words_as_words() -> None:
    assert normalize("COMPRE AGORA, URGENTE") == "compre agora, urgente"


def test_overrides_still_win_over_the_lexicon() -> None:
    options = Options(acronym_overrides={"IBGE": "word", "FIFA": "spell"})
    assert normalize("IBGE e FIFA", options) == "ibge e efe i efe á"


def test_lexicon_wins_over_roman_numerals() -> None:
    # "CD" is a canonical roman numeral (400) but in running text it is the
    # disc; "XXI" outside the lexicon is still a numeral.
    assert normalize("um CD") == "um cê dê"
    assert normalize("século XXI") == "século vinte e um"
