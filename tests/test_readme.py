"""Executable documentation: every README example must hold (plan item P1-3).

Both ``README.md`` and ``README.en.md`` are parsed:

* Each two-column table row ``| `input` | `output` |`` must satisfy
  ``normalize(input) == output``.  A cell such as ``spell_fraction(3, 4)`` is
  evaluated as an expression instead.  A row that needs options carries an
  explicit marker in the input cell, for example
  ``<!-- opts: decimal_mode=digits -->``; without a marker every code span of
  the input cell is treated as an input, so a human-readable "com
  ``decimal_mode=digits``" note without a marker makes the row fail.
* Each ``python`` code block that imports nothing but ``falabr`` is executed
  statement by statement.  A top-level expression followed by a comment that
  holds a literal (``expr  # 'value'`` or the comment on the next lines) must
  evaluate to that literal.  Blocks that need other software (Piper, Coqui,
  HTTP) are only compiled.
* Each ``falabr "..."`` CLI line in a ``bash`` block runs through
  :func:`falabr.cli.main` and must exit 0.

The expected values are the documentation itself; they were reviewed by hand
against pt-BR usage, and the test exists so that docs and code cannot drift.
"""

from __future__ import annotations

import ast
import contextlib
import io
import re
import shlex
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

import pytest

import falabr
from falabr import (
    CatorzeStyle,
    DecimalMode,
    EmojiMode,
    Options,
    PhoneStyle,
    RomanContext,
    SsmlMode,
    normalize,
)
from falabr.cli import main

ROOT = Path(__file__).resolve().parent.parent
READMES = (ROOT / "README.md", ROOT / "README.en.md")

_OPTION_ENUMS: dict[str, type[Enum]] = {
    "catorze_style": CatorzeStyle,
    "decimal_mode": DecimalMode,
    "emoji_mode": EmojiMode,
    "phone_style": PhoneStyle,
    "roman_context": RomanContext,
    "ssml_mode": SsmlMode,
}

_CODE_SPAN = re.compile(r"`([^`]+)`")
_OPTS_MARKER = re.compile(r"<!--\s*opts:\s*(.*?)\s*-->")
_CALL = re.compile(r"^(?:normalize\w*|spell_\w+|parse_spoken_number)\(.*\)$")
_FENCE = re.compile(r"^```(\w*)\n(.*?)^```", re.MULTILINE | re.DOTALL)
_QUOTED = re.compile(r"'((?:[^'\\]|\\.)*)'")


@dataclass(frozen=True)
class Row:
    where: str
    source: str
    options: Options | None
    expected: str


@dataclass(frozen=True)
class Example:
    where: str
    expression: str
    expected: object


def _public_namespace() -> dict[str, Any]:
    return {name: getattr(falabr, name) for name in falabr.__all__}


def _parse_options(spec: str) -> Options:
    values: dict[str, Any] = {}
    for item in spec.split(";"):
        key, _, value = item.strip().partition("=")
        enum = _OPTION_ENUMS[key.strip()]
        values[key.strip()] = enum(value.strip())
    return Options(**values)


def _table_rows(path: Path) -> list[Row]:
    rows: list[Row] = []
    in_fence = False
    in_table = False
    example_table = False
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not line.startswith("|"):
            in_table = False
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if not in_table:
            # Only "Entrada | Saída" / "Input | Output" tables hold examples;
            # the API table lists signatures, not inputs.
            in_table = True
            example_table = cells in (["Entrada", "Saída"], ["Input", "Output"])
            continue
        if not example_table or len(cells) != 2:
            continue
        inputs = _CODE_SPAN.findall(cells[0])
        outputs = _CODE_SPAN.findall(cells[1])
        if not inputs or not outputs:
            continue  # header, separator or a non-example table (API, ...)
        marker = _OPTS_MARKER.search(cells[0])
        options = _parse_options(marker.group(1)) if marker else None
        sources = inputs[:1] if marker else inputs
        for source in sources:
            rows.append(Row(f"{path.name}:{number}", source, options, outputs[0]))
    return rows


def _comment_after(lines: list[str], node: ast.expr) -> str | None:
    """Return the comment that documents the value of a top-level expression."""
    assert node.end_lineno is not None
    assert node.end_col_offset is not None
    end_line = lines[node.end_lineno - 1]
    tail = end_line[node.end_col_offset :].strip()
    pieces: list[str] = []
    index = node.end_lineno  # 0-based index of the next line
    if tail.startswith("#"):
        pieces.append(tail.lstrip("#").strip())
    elif index < len(lines) and lines[index].startswith("# "):
        pieces.append(lines[index][2:].strip())
        index += 1
    else:
        return None
    # A long value continues on "#  ..." lines until its closing quote.
    while pieces[0].startswith("'") and not _QUOTED.match(" ".join(pieces)):
        if index >= len(lines) or not lines[index].startswith("#  "):
            break
        pieces.append(lines[index][1:].strip())
        index += 1
    return " ".join(pieces)


def _expected_from_comment(comment: str) -> object | None:
    if comment.startswith("'"):
        match = _QUOTED.match(comment)
        assert match is not None, f"unterminated expected value: {comment!r}"
        value: object = ast.literal_eval(match.group())
        return value
    number = re.match(r"-?\d+$", comment.split()[0]) if comment else None
    return int(number.group()) if number else None


def _python_blocks(path: Path) -> list[tuple[str, str]]:
    text = path.read_text(encoding="utf-8")
    blocks: list[tuple[str, str]] = []
    for match in _FENCE.finditer(text):
        language, body = match.group(1), match.group(2)
        line = text[: match.start()].count("\n") + 1
        blocks.append((f"{path.name}:{line}:{language}", body))
    return blocks


def _only_imports_falabr(tree: ast.Module) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(
            alias.name.split(".")[0] != "falabr" for alias in node.names
        ):
            return False
        if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] != "falabr":
            return False
    return True


def _run_block(where: str, body: str) -> list[Example]:
    """Execute a falabr-only block and return its checked examples."""
    tree = ast.parse(body)
    lines = body.splitlines()
    namespace = _public_namespace()
    examples: list[Example] = []
    for statement in tree.body:
        if isinstance(statement, ast.Expr):
            comment = _comment_after(lines, statement.value)
            expected = _expected_from_comment(comment) if comment else None
            value = eval(compile(ast.Expression(statement.value), where, "eval"), namespace)
            if expected is not None:
                expression = ast.get_source_segment(body, statement.value) or ""
                examples.append(Example(where, expression, expected))
                assert value == expected, f"{where}: {expression}"
        else:
            module = ast.Module(body=[statement], type_ignores=[])
            exec(compile(module, where, "exec"), namespace)
    return examples


ROWS = [row for path in READMES for row in _table_rows(path)]
BLOCKS = [block for path in READMES for block in _python_blocks(path)]


def test_readmes_have_enough_examples() -> None:
    examples = [
        example
        for where, body in BLOCKS
        if where.endswith(":python") and _only_imports_falabr(ast.parse(body))
        for example in _run_block(where, body)
    ]
    # The acceptance bar of plan item P1-3: more than 80 rows/examples.
    assert len(ROWS) + len(examples) > 80


@pytest.mark.parametrize("row", ROWS, ids=[f"{r.where}:{r.source}" for r in ROWS])
def test_readme_table_row(row: Row) -> None:
    if _CALL.match(row.source):
        assert row.options is None, f"{row.where}: options marker on an expression row"
        actual = eval(row.source, _public_namespace())
    else:
        actual = normalize(row.source, row.options)
    assert actual == row.expected, row.where


@pytest.mark.parametrize(("where", "body"), BLOCKS, ids=[where for where, _ in BLOCKS])
def test_readme_code_block(where: str, body: str) -> None:
    if where.endswith(":python"):
        tree = ast.parse(body)  # every Python example must at least be valid code
        if _only_imports_falabr(tree):
            _run_block(where, body)
        return
    if where.endswith(":bash"):
        for line in body.splitlines():
            if not line.startswith('falabr "'):
                continue
            with contextlib.redirect_stdout(io.StringIO()) as out:
                assert main(shlex.split(line)[1:]) == 0, f"{where}: {line}"
            assert out.getvalue().strip(), f"{where}: {line}"


@pytest.mark.parametrize("path", READMES, ids=[path.name for path in READMES])
def test_azure_recipe_is_well_formed_ssml(path: Path) -> None:
    """The W3C SSML namespace is lowercase and XML namespaces are case-sensitive."""
    blocks = [body for where, body in _python_blocks(path) if "<voice name=" in body]
    assert len(blocks) == 1
    namespace = _public_namespace()
    exec(compile(blocks[0], f"{path.name}:azure", "exec"), namespace)
    function = next(n for n in ast.parse(blocks[0]).body if isinstance(n, ast.FunctionDef))
    recipe = namespace[function.name]
    root = ET.fromstring(recipe("Paguei R$ 10 & R$ 5 em 05/03"))
    assert root.tag == "{http://www.w3.org/2001/10/synthesis}speak"
    assert "2001/10/Synthesis" not in path.read_text(encoding="utf-8")
