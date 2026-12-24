# falabr — English overview

Brazilian Portuguese text normalization for **text-to-speech**, voice assistants, audiobooks
and voice-overs. Turns written pt-BR into exactly what a narrator would say.

> `R$ 1.234,56` → "mil duzentos e trinta e quatro reais e cinquenta e seis centavos"

Zero runtime dependencies, Python ≥ 3.10, fully typed for `mypy --strict`, MIT licensed.
The project is **not** published to PyPI. The primary documentation is [README.md](README.md)
(in Portuguese); this file is a complete English mirror of the essentials.

## Install

The package is not on PyPI. Install it straight from Git (the `main` branch):

```bash
python -m pip install "falabr @ git+https://github.com/hadagalberto/falabr"
```

Once a version tag exists, pin it by appending `@v0.1.0` to the URL
(`git+https://github.com/hadagalberto/falabr@v0.1.0`); no tag exists yet.

For development, from a clone:

```bash
python -m pip install -e ".[dev]"
```

## Quick start

```python
from falabr import Options, PhoneStyle, SsmlMode, normalize, normalize_ssml

normalize("Dia 05/03, às 14h30")
# 'Dia cinco de março, às quatorze horas e trinta minutos'

normalize("(11) 98765-4321", Options(phone_style=PhoneStyle.NATURAL))
# 'onze, nove, oito sete seis cinco, quatro três dois um'

normalize_ssml("R$ 10")
# '<speak>dez reais</speak>'  (default: spoken words, no <say-as>)

normalize_ssml("R$ 10", Options(ssml_mode=SsmlMode.SAY_AS))
# '<speak><say-as interpret-as="currency">R$ 10</say-as></speak>'

normalize_ssml("R$ 10", Options(ssml_mode=SsmlMode.SUB))
# '<speak><sub alias="dez reais">R$ 10</sub></speak>'
```

## Before / after

Every row of these tables and every `# 'output'` example is executed by `tests/test_readme.py`;
rows that need options carry a `<!-- opts: ... -->` marker.

### Numbers, fractions, percentages

| Input | Output |
| --- | --- |
| `1101` | `mil cento e um` |
| `spell_cardinal(200, gender="f")` | `duzentas` |
| `1.000.000` | `um milhão` |
| `1.000.001` | `um milhão e um` |
| `-30` | `menos trinta` |
| `3,14` | `três vírgula quatorze` |
| `3,14` with `decimal_mode=digits` <!-- opts: decimal_mode=digits --> | `três vírgula um quatro` |
| `14` with `catorze_style=catorze` <!-- opts: catorze_style=catorze --> | `catorze` |
| `21º` | `vigésimo primeiro` |
| `1000ª` | `milésima` |
| `spell_fraction(3, 4)` | `três quartos` |
| `spell_fraction(5, 12)` | `cinco doze avos` |
| `normalize("3/4")` | `três de abril` |
| `normalize("1/2 xícara")` | `meia xícara` |
| `normalize("3/4 de xícara")` | `três quartos de xícara` |
| `normalize("2 1/2 xícaras")` | `duas xícaras e meia` |
| `12,5%` | `doze vírgula cinco por cento` |
| `10-20%` | `de dez a vinte por cento` |

### Money

| Input | Output |
| --- | --- |
| `R$ 1.234,56` | `mil duzentos e trinta e quatro reais e cinquenta e seis centavos` |
| `R$ 2 mi` | `dois milhões de reais` |
| `R$ 3,5 bi` | `três vírgula cinco bilhões de reais` |
| `10 mil reais` | `dez mil reais` |
| `-R$ 10` | `menos dez reais` |

### Dates, times, centuries

| Input | Output |
| --- | --- |
| `05/03/2026` | `cinco de março de dois mil e vinte e seis` |
| `31/12` | `trinta e um de dezembro` |
| `1/2` | `um de fevereiro` |
| `12/10` | `doze de outubro` |
| `2026-03-05` | `cinco de março de dois mil e vinte e seis` |
| `5 de mar.` | `cinco de março.` (the sentence-final period is kept) |
| `14h30` / `14:30` | `quatorze horas e trinta minutos` |
| `2h da manhã` | `duas horas da manhã` |
| `século XXI` | `século vinte e um` |
| `Dom Pedro II` | `Dom Pedro segundo` |
| `anos 90` | `anos noventa` |

`dd/mm` and `d/m` are read as a date whenever they form a valid one (day 1–31,
month 1–12). To force the fraction reading in a recipe/measure context, put a
measure noun after it: `1/2 xícara` → `meia xícara`, `1/3 de xícara` →
`um terço de xícara`, `3/4 xícara` → `três quartos de xícara`. Dates with a
year (`05/03/2026`) are never ambiguous.

### Units, identifiers, phone styles

| Input | Output |
| --- | --- |
| `1,5 km` | `um vírgula cinco quilômetros` |
| `80 km/h` | `oitenta quilômetros por hora` |
| `25 °C` | `vinte e cinco graus Celsius` |
| `CPF 123.456.789-09` | `cê pê efe um dois três, quatro cinco seis, sete oito nove, zero nove` |
| `CNPJ 12.ABC.345/01DE-35` | `cê ene pê jota um dois, á bê cê, três quatro cinco, zero um dê e, três cinco` |
| `Protocolo 2026/12345` | `Protocolo dois zero dois seis, um dois três quatro cinco` |
| `(11) 98765-4321` (natural) | `onze, nove, oito sete seis cinco, quatro três dois um` |
| `(11) 98765-4321` (digits) <!-- opts: phone_style=digits --> | `um um, nove oito sete seis cinco, quatro três dois um` |
| `(11) 98765-4321` (pairs) <!-- opts: phone_style=pairs --> | `onze, noventa e oito, setenta e seis, cinquenta e quatro, trinta e dois, um` |

The alphanumeric CNPJ, issued since July 2026 (Instrução Normativa RFB nº 2.229/2024), is read
letter by letter and digit by digit. Without punctuation, a CNPJ is recognised right after its
label: `CNPJ 12ABC34501DE35`.

`phone_style='natural'` is the default: the area code is read as a number and the subscriber
is grouped the way Brazilians say it. `digits` reads every digit (verification), `pairs`
groups into two-digit numbers.

### Abbreviations, acronyms, shorthand, web, emoji

| Input | Output |
| --- | --- |
| `Dr. Silva` | `doutor Silva` |
| `Av. Paulista, nº 1000` | `avenida Paulista, número mil` |
| `O INSS, o PIX e a USP` | `O i ene esse esse, o pix e a usp` |
| `mande e-mail p/ ana@exemplo.com.br` | `mande e-mail para ana arroba exemplo ponto com ponto br` |
| `c/ café e s/ açúcar` | `com café e sem açúcar` |
| `Vc tb quer? Pq sim, q. fazer?` | `você também quer? porque sim, que fazer?` |
| `www.exemplo.com.br` | `dáblio dáblio dáblio ponto exemplo ponto com ponto br` |
| `joao@example.com` | `joao arroba example ponto com` |
| `#BomDia @JoaoSilva 🎉` | `hashtag bom dia arroba joao silva` |
| `#BomDia 🎉` with `emoji_mode=describe` <!-- opts: emoji_mode=describe --> | `hashtag bom dia festa` |

Common shorthand (`p/`, `c/`, `s/`, `q`, `vc`, `tb`, `tbm`, `pq`, `obs.`, `ex.`) expands before
web/symbol handling, but only as standalone tokens — never inside URLs or paths.

### Ranges and scores

| Input | Output |
| --- | --- |
| `de 10-20` | `de dez a vinte` |
| `páginas 10-20` | `páginas de dez a vinte` |
| `10–20` | `de dez a vinte` |
| `placar 3-1` | `placar três a um` |
| `2:1` | `dois a um` |

A bare hyphen (`10-20`) is not forced into a range; `14:30` remains a clock time.

## API

- `normalize(text, options=None) -> str`
- `normalize_with_spans(text, options=None) -> Normalized` — `Span(start, end, original, spoken, kind, src_start, src_end)`: `start`/`end` refer to the **normalized** text and `src_start`/`src_end` to the **input** text (`text[src_start:src_end] == original`), for subtitle/TTS alignment.
- `normalize_ssml(text, options=None) -> str` — `<speak>` with `<break>` and XML escaping. `Options.ssml_mode` selects the strategy: `SsmlMode.NORMALIZED` (default, spoken words only), `SsmlMode.SAY_AS` (original tokens inside `<say-as>`) or `SsmlMode.SUB` (`<sub alias="spoken">original</sub>`, for captions and highlighting).
- `split_sentences(text, max_chars=None) -> list[str]`
- Spellers: `spell_cardinal`, `spell_number`, `spell_ordinal`, `spell_fraction`, `spell_percentage`, `spell_money`, `spell_roman`, `spell_acronym`.
- Parsers: `parse_spoken_number`, `roman_to_int`, `int_to_roman`.
- Entity helpers: `normalize_money`, `normalize_datetime`, `normalize_units`, `normalize_abbreviations`, `normalize_identifiers`, `normalize_web`, `normalize_symbols`, `normalize_emoji`, `normalize_shorthand`, `normalize_ranges`, `describe_emoji`, `split_camel`.

`Options` is a frozen dataclass: `catorze_style`, `decimal_mode`, `emoji_mode`, `phone_style`,
`acronym_overrides`, `user_lexicon`, `digit_group_separator`, `roman_context`, `ssml_mode`.

### SSML strategies

Three documented strategies are available (never put an **already-spoken** word inside
`<say-as>`: engines re-interpret it — "trinta e um de dezembro" can become a fraction or
another date):

- `SsmlMode.NORMALIZED` (default): fully spoken words plus `<break>` structure only. Use
  with engines that do not implement SSML or that consume plain running text.
- `SsmlMode.SAY_AS`: entities with a declared interpretation carry the **original** token
  inside `<say-as interpret-as="...">` (`date`, `currency`, `digits`, `ordinal`, `cardinal`,
  `characters`, `time`); everything else stays spoken. Use with engines that implement
  SSML and should do the interpretation themselves.
- `SsmlMode.SUB`: every changed token becomes `<sub alias="spoken">original</sub>` (the
  SSML 1.1 `<sub>` element); the engine speaks the alias while the written text stays in
  the document, for captions and word highlighting.

## CLI

```bash
falabr "Dia 14, comprei 1.234,56 reais"
falabr -f texto.txt --ssml
echo "século XXI" | falabr --ssml
falabr "total: 12,5 reais" --json
falabr "(11) 98765-4321" --phone-style pairs
falabr "Um. Dois. Três." --sentences --max-chars 20
```

Flags: `-f/--file`, `--json` (spans with normalized `start`/`end` and input `src_start`/`src_end`), `--ssml`, `--ssml-mode normalized|say-as|sub`, `--version`, `--sentences`, `--max-chars`, `--catorze`,
`--decimal-mode cardinal|digits`, `--emoji-mode remove|describe`,
`--roman-context cardinal|regnal`, `--phone-style digits|pairs|natural`,
`--digit-group-separator`, `--acronym-override KEY=VALUE` (repeatable),
`--user-lexicon KEY=VALUE` (repeatable).

## Integration recipes

### Piper (local TTS)

Piper reads text from stdin. Resolve its executable through `PATH` — never through the
Python runtime path.

```python
import subprocess
from falabr import normalize


def speak_piper(text: str, model: str = "pt_BR-faber-medium.onnx", out: str = "out.wav") -> None:
    subprocess.run(
        ["piper", "--model", model, "--output_file", out],
        input=normalize(text),
        text=True,
        check=True,
    )
```

### Coqui XTTS (voice cloning)

```python
from TTS.api import TTS  # install in your app; not a falabr dependency
from falabr import normalize

tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to("cuda")
tts.tts_to_file(
    text=normalize("Dia 05/03, às 14h30"),
    speaker_wav="reference.wav",
    language="pt-br",
    file_path="out.wav",
)
```

### ElevenLabs (HTTP API)

ElevenLabs does not accept SSML; send plain `normalize()` output. Standard library only:

```python
import json
import urllib.request
from pathlib import Path
from falabr import normalize


def speak_elevenlabs(text: str, api_key: str, voice_id: str) -> None:
    body = json.dumps(
        {
            "text": normalize(text),
            "model_id": "eleven_multilingual_v2",
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
        data=body,
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        method="POST",
    )
    with urllib.request.urlopen(request) as response:
        Path("out.mp3").write_bytes(response.read())
```

### Azure Speech (SSML)

Keep the body of `normalize_ssml()` and swap the root node for Azure's:

```python
from falabr import normalize_ssml


def azure_ssml(text: str, voice: str = "pt-BR-FranciscaNeural") -> str:
    generated = normalize_ssml(text)
    body = generated.removeprefix("<speak>").removesuffix("</speak>")
    return (
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
        'xml:lang="pt-BR">'
        f'<voice name="{voice}">{body}</voice>'
        "</speak>"
    )
```

## Development

```bash
python -m ruff check . && python -m ruff format --check .
python -m mypy
python -m pytest
python -m coverage run -m pytest && python -m coverage report
python -m build
```

CI runs on Ubuntu, Windows and macOS with Python 3.10–3.14. `.gitattributes` forces LF for
text files (including golden fixtures) and the workflow sets `PYTHONUTF8=1`. See
`CONTRIBUTING.md` and `SPEC.md`.

## License

MIT — Hadagalberto Junior. See `LICENSE`.
