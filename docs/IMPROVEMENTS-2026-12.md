# Improvements 2026-12

This file tracks the improvement plan of 2026-12-03 (review of commit `49c3f91`,
score 6/10). Every item's evidence was reproduced before it was fixed. Each fix
landed with tests whose expected values come from independent sources:
`num2words` (test-only oracle), pt-BR grammar references cited in the test
comments, or the SSML 1.1 and XML 1.0 specifications. Nothing was published:
no PyPI upload, no tag and no release.

## Status

| Item | Title | Status | Tests |
| --- | --- | --- | --- |
| P1-1 | `normalize()` never raises on running text | DONE | `tests/test_robustness.py` (long digit runs, out-of-range tokens, other-script digits, Hypothesis total-function tests incl. SSML parsing in every mode, XML-invalid control characters) |
| P1-2 | Gender agreement across "mil", adjectives and line breaks | DONE | `tests/test_gender_v2.py` (the plan's 8 cases + 2 extras + CLI stdin test) |
| P1-3 | README and docs examples run as written | DONE | `tests/test_readme.py` (every before/after table row, every falabr-only Python block, CLI lines, Azure recipe parsed as XML) |
| P1-4 | Acronym reading (curated lexicon + syllable heuristic) | DONE | `tests/test_acronyms_v2.py`; corrected `tests/test_abbrev_entity.py` and `tests/golden/news.out.txt` ("o i bê gê e") with item comments |
| P1-5 | Frequent written forms (month/year, °C, L, 1.º, seconds, "2ª-feira") | DONE | `tests/test_common_forms.py` (the 11 inputs + the 3 negative cases) |
| P1-6 | Ordinals of 2000 and above | DONE | `tests/test_ordinals.py` (corrected vectors with item comment, in-text ordinals), `tests/test_oracle_num2words.py` |
| P2-7 | Installments, legal citations, numbered divisions | DONE | `tests/test_retail_legal.py`; `tests/test_milestone6.py` corrected ("Capítulo V" → "Capítulo cinco") with item comment |
| P2-8 | Source offsets and SSML `<sub>` mode | DONE | `tests/test_alignment.py` (every golden input, SUB output, `&` and `"` escaping inside `alias`, XML parse in every mode, Hypothesis offsets); `tests/test_cli.py::test_json_spans`, `::test_ssml_sub_mode` |
| P2-9 | Quadratic regex on long dotted tokens | DONE | `tests/test_performance_redos.py` (k=2000 under 1.0 s scaled for coverage, k=2000/k=500 ratio below 6, entity-dense inputs linear) |
| P2-10 | num2words as an external oracle | DONE | `tests/test_oracle_num2words.py` (cardinals over `range(0, 1_000_000, 7)` + 2,000 seeded values; ordinals 1–999, every multiple of 1000, 2,000 seeded values). Verified to fail when "duzentos" is mutated to "dozentos". |
| P3-11 | CLI `--version` and trailing newline | DONE | `tests/test_cli.py::test_version_flag`, `::test_ssml_stdin_no_inner_newline`, `::test_stdin_trailing_newline_plain`, `::test_file_trailing_newline_json` |
| P3-12 | Packaging metadata and CI matrix | PARTIAL: no `v0.1.0` tag was created, because this work must not create tags or releases. The README documents the `git+https` install from `main` today and the `@v0.1.0` form for when a tag exists. Everything else is done. | `tests/test_packaging.py` (classifiers match the non-experimental CI matrix, project URLs, no workflow uploads a package); `python -m build` and `twine check` pass locally (no upload) |

## Decisions and known gaps

- **num2words differences.** num2words writes the non-standard hundreds ordinals
  "quadrigentésimo", "septigentésimo" and "octigentésimo", plus the variants
  "tricentésimo" and "seiscentésimo". The oracle test maps them to the forms
  falabr uses ("quadringentésimo", "septingentésimo", "octingentésimo",
  "trecentésimo", "sexcentésimo"). Above one million, num2words links an inner
  group below 100 with "e"; falabr links only the last group. `SPEC.md`
  documents this style difference.
- **DNA and HIV** keep their earlier word reading ("dna", "hiv") through explicit
  "word" entries in the lexicon, because existing tests in
  `tests/test_abbrev_entity.py` pin that reading and the plan does not list
  them. Many speakers spell them ("dê ene á", "agá i vê"); this is a known gap.
  Use `acronym_overrides` to spell them.
- **A bare `º` stays an ordinal.** Only `ºC`/`ºF` are treated as the common typo
  for `°C`/`°F`. The degree sign `°` after a number is read as an ordinal only
  after an ordinal cue (for example "o 1° lugar"); otherwise it reads as "grau(s)".
- **"2 novas"** stays masculine ("dois novas"): "novas" is a skip word for the
  adjective rule and no noun follows. This is a deliberate limit of the
  two-adjective window, not a regression.
- **Clock minutes and seconds are validated (0–59); hours are not.** `25:99` reads
  "vinte e cinco a noventa e nove" (the reading of `16:9`), `14h75` is preserved, and
  `36:00` or `25h` stay durations.
- **Long numbers.** Numbers with more than 15 digits are read digit by digit, in
  groups of three separated by a pause, because the cardinal speller stops below
  10^15.
- **Sentence breaks in SSML** are now placed only in text outside entity spans,
  so a `<break>` can never land inside an element or an attribute value.
- **Python 3.15** runs in CI as an experimental job (`continue-on-error`) on
  Ubuntu until it is listed as supported.
