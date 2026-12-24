"""Source alignment and the SSML ``sub`` mode (plan item P2-8).

Every span carries ``src_start``/``src_end``, offsets into the input text, so
callers can highlight the written token while it is spoken.  ``SsmlMode.SUB``
uses them to emit ``<sub alias="spoken">original</sub>`` (SSML 1.1, W3C
Recommendation 2010, section 3.1.10: the alias is spoken in place of the
element's text).
"""

from __future__ import annotations

import re
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Literal

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from falabr import Options, Span, SsmlMode, normalize_ssml, normalize_with_spans

GOLDEN_DIR: Path = Path(__file__).parent / "golden"
GOLDEN_INPUTS: tuple[Path, ...] = tuple(sorted(GOLDEN_DIR.glob("*.in.txt")))


def _golden_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip()


def test_golden_inputs_exist() -> None:
    assert len(GOLDEN_INPUTS) >= 8


@pytest.mark.parametrize("path", GOLDEN_INPUTS, ids=lambda path: path.stem)
def test_source_offsets(path: Path) -> None:
    text = _golden_text(path)
    result = normalize_with_spans(text)
    assert result.spans, "every golden paragraph has entities"
    previous_end = 0
    for span in result.spans:
        assert span.src_start is not None
        assert span.src_end is not None
        assert text[span.src_start : span.src_end] == span.original
        assert result.text[span.start : span.end] == span.spoken
        # Spans come in input order and never overlap.
        assert span.src_start >= previous_end
        previous_end = span.src_end


@pytest.mark.parametrize("path", GOLDEN_INPUTS, ids=lambda path: path.stem)
@pytest.mark.parametrize("mode", list(SsmlMode))
def test_golden_ssml_parses_in_every_mode(path: Path, mode: SsmlMode) -> None:
    ssml = normalize_ssml(_golden_text(path), Options(ssml_mode=mode))
    root = ET.fromstring(ssml)
    assert root.tag == "speak"


@pytest.mark.parametrize("path", GOLDEN_INPUTS, ids=lambda path: path.stem)
def test_sub_aliases_read_like_normalized_mode(path: Path) -> None:
    """Speaking every alias gives exactly the default (normalized) SSML."""
    text = _golden_text(path)
    sub = normalize_ssml(text, Options(ssml_mode=SsmlMode.SUB))
    spoken = re.sub(r'<sub alias="([^"]*)">[^<]*</sub>', r"\1", sub)
    assert spoken == normalize_ssml(text)


@pytest.mark.parametrize("path", GOLDEN_INPUTS, ids=lambda path: path.stem)
def test_sub_elements_keep_the_written_tokens(path: Path) -> None:
    text = _golden_text(path)
    root = ET.fromstring(normalize_ssml(text, Options(ssml_mode=SsmlMode.SUB)))
    changed = [span for span in normalize_with_spans(text).spans if span.spoken != span.original]
    subs = list(root.iter("sub"))
    assert [(sub.get("alias"), sub.text) for sub in subs] == [
        (span.spoken, span.original) for span in changed
    ]


def test_sub_money() -> None:
    ssml = normalize_ssml("R$ 10", Options(ssml_mode=SsmlMode.SUB))
    assert ssml == '<speak><sub alias="dez reais">R$ 10</sub></speak>'


def test_sub_escapes_alias_and_text() -> None:
    # "&" is read "e" (symbols entity); both the alias and the element text
    # must be escaped for the document to stay well formed.
    ssml = normalize_ssml("P&D", Options(ssml_mode=SsmlMode.SUB))
    assert "&amp;" in ssml
    assert ET.fromstring(ssml).tag == "speak"
    ssml = normalize_ssml('"3 & 4"', Options(ssml_mode=SsmlMode.SUB))
    assert '<sub alias="e">&amp;</sub>' in ssml
    assert ET.fromstring(ssml).tag == "speak"


def test_sub_escapes_ampersand_and_quote_inside_alias() -> None:
    # The spoken text itself carries "&" and '"': inside a double-quoted
    # attribute both must be escaped (XML 1.0, section 2.3, AttValue).
    options = Options(ssml_mode=SsmlMode.SUB, user_lexicon={"Acme": 'Acme & "Filhos"'})
    ssml = normalize_ssml("Compre na Acme hoje", options)
    assert ssml == (
        '<speak>Compre na <sub alias="Acme &amp; &quot;Filhos&quot;">Acme</sub> hoje</speak>'
    )
    sub = ET.fromstring(ssml).find("sub")
    assert sub is not None
    assert sub.get("alias") == 'Acme & "Filhos"'
    assert sub.text == "Acme"


def test_sub_keeps_unchanged_tokens_as_text() -> None:
    # Nothing to substitute: no <sub> element at all.
    assert normalize_ssml("bom dia", Options(ssml_mode=SsmlMode.SUB)) == "<speak>bom dia</speak>"


def test_sub_with_sentence_breaks() -> None:
    ssml = normalize_ssml("Paguei R$ 10. Depois 5 reais.", Options(ssml_mode=SsmlMode.SUB))
    assert ssml == (
        '<speak>Paguei <sub alias="dez reais">R$ 10</sub>. <break strength="medium"/> '
        'Depois <sub alias="cinco reais">5 reais</sub>.</speak>'
    )


def test_offsets_ignore_collapsed_whitespace() -> None:
    text = "  Oi   R$ 10\tagora"
    span = normalize_with_spans(text).spans[0]
    assert (span.src_start, span.src_end) == (7, 12)
    assert text[span.src_start : span.src_end] == "R$ 10"


def test_hand_built_span_keeps_positional_compatibility() -> None:
    span = Span(0, 3, "abc", "abc", "test")
    assert span.src_start is None
    assert span.src_end is None


@settings(max_examples=300, deadline=None)
@given(st.text(alphabet=st.sampled_from("0123456789 ,./:-R$ºª%&<>\"'abcXIV\n"), max_size=60))
def test_offsets_hold_for_arbitrary_text(text: str) -> None:
    for span in normalize_with_spans(text).spans:
        assert span.src_start is not None
        assert span.src_end is not None
        assert text[span.src_start : span.src_end] == span.original
    ET.fromstring(normalize_ssml(text, Options(ssml_mode=SsmlMode.SUB)))


@pytest.mark.parametrize("form", ["NFC", "NFD"])
def test_source_offsets_index_the_original_text(form: Literal["NFC", "NFD"]) -> None:
    # NFD input is composed before matching, but offsets and ``original`` must
    # still refer to the caller's text.
    text = unicodedata.normalize(form, "Às 14h, 2 mães: \u22125 °C e R$ 2 milhões às 9h.")
    result = normalize_with_spans(text)
    assert result.text == (
        "Às quatorze horas, duas mães: menos cinco graus Celsius "
        "e dois milhões de reais às nove horas."
    )
    assert [span.original for span in result.spans] == [
        "14h",
        "2",
        "\u22125 °C",
        unicodedata.normalize(form, "R$ 2 milhões"),
        "9h",
    ]
    for span in result.spans:
        assert text[span.src_start : span.src_end] == span.original
