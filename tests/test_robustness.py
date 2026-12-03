"""normalize() is a total function over str (plan item P1-1).

A TTS pipeline must not abort a whole utterance because one token (an order
number, a key, a barcode, an out-of-range ordinal) cannot be spoken the usual
way.  ``spell_cardinal`` itself stays strict: it is a direct API.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from falabr import (
    Options,
    SsmlMode,
    normalize,
    normalize_ssml,
    normalize_with_spans,
    spell_cardinal,
)

_ASCII_DIGIT = re.compile(r"[0-9]")


@pytest.mark.parametrize(
    "source",
    ["9" * 19, "1234567890123456789012", "1" * 5000, "Pedido 12345678901234567890 ok"],
    ids=["19-nines", "22-digits", "5000-ones", "in-a-sentence"],
)
def test_normalize_never_raises_on_long_digit_runs(source: str) -> None:
    spoken = normalize(source)
    assert isinstance(spoken, str)
    assert not _ASCII_DIGIT.search(spoken)


def test_long_digit_run_is_read_in_groups_of_three_from_the_left() -> None:
    # Dictated codes are grouped from the left, three digits at a time, with
    # the same pause marker used for CPF/CEP groups.
    assert normalize("1" * 20).startswith("um um um")
    assert normalize("12345678901234567") == (
        "um dois três, quatro cinco seis, sete oito nove, zero um dois, três quatro cinco, seis sete"
    )
    assert normalize("12345678901234567", Options(digit_group_separator=" |")) == (
        "um dois três | quatro cinco seis | sete oito nove | zero um dois | três quatro cinco"
        " | seis sete"
    )


def test_fifteen_digits_are_still_a_cardinal() -> None:
    # 15 digits is the documented limit (MAX_SPOKEN_DIGITS).  10**14 has 15
    # digits and is "cem trilhões" in the short scale of numbers.py; 10**15
    # has 16 digits and is dictated.
    assert normalize("100000000000000") == "cem trilhões"
    assert normalize("1000000000000000").startswith("um zero zero, zero zero zero")


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        # The noun after an over-long amount or count is kept.
        ("R$ 12345678901234567890", "um dois três, quatro cinco seis, sete oito nove, "
         "zero um dois, três quatro cinco, seis sete oito, nove zero reais"),
        ("12345678901234567890%", "um dois três, quatro cinco seis, sete oito nove, "
         "zero um dois, três quatro cinco, seis sete oito, nove zero por cento"),
        ("-12345678901234567890", "menos um dois três, quatro cinco seis, sete oito nove, "
         "zero um dois, três quatro cinco, seis sete oito, nove zero"),
        ("1,1234567890123456", "um vírgula um dois três, quatro cinco seis, sete oito nove, "
         "zero um dois, três quatro cinco, seis"),
    ],
)  # fmt: skip
def test_long_numbers_inside_entities(source: str, expected: str) -> None:
    assert normalize(source) == expected


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        # Out-of-range tokens degrade to a plain reading instead of raising.
        ("0º", "zero"),
        ("123/0", "cento e vinte e três barra zero"),
        ("100/1", "cem barra um"),
        ("século IIII", "século IIII"),
        # Digits from another script (Arabic-Indic) match the regex digit
        # class but are not pt-BR numerals: they are read one by one.
        ("١٢٣", "um dois três"),
    ],
)
def test_out_of_range_tokens_degrade_gracefully(source: str, expected: str) -> None:
    assert normalize(source) == expected


def test_spell_cardinal_stays_strict() -> None:
    with pytest.raises(ValueError, match="at most"):
        spell_cardinal(10**18)


_NUMERIC_TEXT = st.text(alphabet="0123456789.,/:-ºª°%R$ xhkmL§\n", max_size=60)


@settings(max_examples=300, deadline=None)
@given(st.text(max_size=300))
def test_normalize_total_function(source: str) -> None:
    assert isinstance(normalize(source), str)
    # The SSML must also stay well-formed XML for arbitrary input.
    for mode in SsmlMode:
        ET.fromstring(normalize_ssml(source, Options(ssml_mode=mode)))


@settings(max_examples=500, deadline=None)
@given(_NUMERIC_TEXT)
def test_normalize_total_on_numeric_noise(source: str) -> None:
    # st.text() rarely builds numeric structure, so also try an alphabet of
    # digits, separators and the symbols that entity matchers react to.
    result = normalize_with_spans(source)
    assert isinstance(result.text, str)
    assert normalize_ssml(source).startswith("<speak>")


def test_ssml_drops_characters_that_xml_forbids() -> None:
    # XML 1.0 (W3C, section 2.2 "Characters") does not allow C0 control
    # characters other than tab, newline and carriage return, even escaped.
    assert normalize_ssml("a\x08b\x00c") == "<speak>abc</speak>"
