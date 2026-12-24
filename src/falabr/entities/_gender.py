"""Noun-gender detection for number/noun agreement in running text.

A number spoken before a noun agrees with that noun in Portuguese
("uma filha", "duzentas pessoas").  The pipeline's generic number matchers used
to always spell masculine, which produced "um filha" and "duzentos pessoas".

The lexicon below is deliberately curated (common nouns, units and frequent
measure words drawn from the same families already used by ``units`` and
``measures``); a documented morphological heuristic handles unseen nouns.
Sources: Cunha & Cintra, *Nova Gramática do Português Contemporâneo*, chapter
"Numerais"; ABL/VOLP for the masculine ``-a`` exceptions (``grama``, ``dia``,
``problema``, ``programa``, ``sistema``, ``mapa``, ``tema``, ``clima``).
"""

from __future__ import annotations

import re
from typing import Final

from ..options import Gender

__all__ = ["agreement_gender", "following_noun", "noun_gender"]

# Nouns whose grammatical gender cannot be inferred reliably from their ending.
_FEMININE: Final[frozenset[str]] = frozenset(
    {
        # people / kinship
        "filha",
        "filhas",
        "pessoa",
        "pessoas",
        "mulher",
        "mulheres",
        "mãe",
        "mães",
        "irmã",
        "irmãs",
        "tia",
        "tias",
        "avó",
        "avós",
        "neta",
        "netas",
        "sobrinha",
        "sobrinhas",
        "prima",
        "primas",
        "amiga",
        "amigas",
        "colega",
        "colegas",
        "menina",
        "meninas",
        "moça",
        "moças",
        "senhora",
        "senhoras",
        "doutora",
        "doutoras",
        "professora",
        "professoras",
        "rainha",
        "rainhas",
        "princesa",
        "princesas",
        "elizabeth",
        "maria",
        "ana",
        "isabel",
        "catarina",
        "joana",
        "sofia",
        "beatriz",
        "clara",
        "rita",
        "teresa",
        "cristina",
        "helena",
        "luíza",
        # time / units / measures (feminine)
        "hora",
        "horas",
        "semana",
        "semanas",
        "vez",
        "vezes",
        "tonelada",
        "toneladas",
        "colher",
        "colheres",
        "xícara",
        "xícaras",
        "pitada",
        "pitadas",
        "gota",
        "gotas",
        "manhã",
        "tarde",
        "noite",
        "noites",
        "madrugada",
        "libra",
        "libras",
        # places / abstract nouns
        "cidade",
        "cidades",
        "casa",
        "casas",
        "rua",
        "ruas",
        "avenida",
        "avenidas",
        "praça",
        "praças",
        "escola",
        "escolas",
        "universidade",
        "universidades",
        "empresa",
        "empresas",
        "organização",
        "organizações",
        "instituição",
        "instituições",
        "associação",
        "associações",
        "situação",
        "situações",
        "informação",
        "informações",
        "pergunta",
        "perguntas",
        "resposta",
        "respostas",
        "solução",
        "soluções",
        "questão",
        "questões",
        "razão",
        "razões",
        "versão",
        "versões",
        "decisão",
        "decisões",
        "opinião",
        "opiniões",
        "ideia",
        "ideias",
        "notícia",
        "notícias",
        "história",
        "histórias",
        "memória",
        "memórias",
        "linguagem",
        "mensagem",
        "mensagens",
        "imagem",
        "imagens",
        "viagem",
        "viagens",
        "chave",
        "chaves",
        "ponte",
        "pontes",
        "frente",
        "classes",
        "classe",
        "base",
        "fase",
        "crise",
        "análise",
        "taxa",
        "moeda",
        "medida",
        "medidas",
        "altura",
        "largura",
        "profundidade",
        "distância",
        "velocidade",
        "temperatura",
        "pressão",
        "energia",
        "força",
        "potência",
        "corrente",
        "tensão",
        "resistência",
        "sessão",
        "sessões",
        "seção",
        "seções",
        "coleção",
        "coleções",
        "direção",
        "direções",
        "produção",
        "produções",
        "construção",
        "construções",
        # P1-2: feminine nouns that do not end in -a (Cunha & Cintra, "Gênero
        # dos substantivos"; gender as recorded in VOLP).  Plurals are listed
        # because "-es"/"-ões" plurals cannot be reduced by dropping one "s".
        "mão",
        "mãos",
        "cor",
        "cores",
        "flor",
        "flores",
        "dor",
        "dores",
        "lei",
        "leis",
        "nação",
        "nações",
        "voz",
        "vozes",
        "luz",
        "luzes",
        "cruz",
        "cruzes",
        "paz",
        "ordem",
        "ordens",
        "nuvem",
        "nuvens",
        "parede",
        "paredes",
        "rede",
        "redes",
        "árvore",
        "árvores",
        "fonte",
        "fontes",
        "parte",
        "partes",
        "arte",
        "artes",
        "morte",
        "mortes",
        "carne",
        "carnes",
        "torre",
        "torres",
        "gente",
        "febre",
        "pele",
        "peles",
        "ave",
        "aves",
        "nave",
        "naves",
        # feminine nouns in -o (shortened forms and a few others)
        "foto",
        "fotos",
        "moto",
        "motos",
        "tribo",
        "tribos",
    }
)

# P1-2: noun suffixes that are always feminine in Portuguese (Cunha & Cintra,
# "Gênero dos substantivos": abstract nouns in -ção/-são, -dade, -tude and
# -gem are feminine).  "coração" is the classic exception and is listed in
# _MASCULINE, which is consulted first.
_FEMININE_SUFFIXES: Final[tuple[str, ...]] = (
    "ção",
    "ções",
    "são",
    "sões",
    "dade",
    "dades",
    "tude",
    "tudes",
    "gem",
    "gens",
)

_MASCULINE: Final[frozenset[str]] = frozenset(
    {
        # P1-2: masculine nouns in -ema/-oma/-ama/-eta of Greek origin.  Cunha &
        # Cintra list them among the masculine nouns ending in -a (o cinema,
        # o clima, o diploma, o drama, o emblema, o enigma, o fantasma, o
        # idioma, o lema, o poema, o problema, o programa, o sistema, o
        # telefonema, o tema, o teorema).  This stays a curated list: "-ema"
        # is not a rule ("a gema", "a cama", "a soma" are feminine).
        "telefonema",
        "telefonemas",
        "esquema",
        "esquemas",
        "diploma",
        "diplomas",
        "idioma",
        "idiomas",
        "drama",
        "dramas",
        "planeta",
        "planetas",
        "poema",
        "poemas",
        "teorema",
        "teoremas",
        "dilema",
        "dilemas",
        "lema",
        "lemas",
        "emblema",
        "emblemas",
        "enigma",
        "enigmas",
        "fantasma",
        "fantasmas",
        "cometa",
        "cometas",
        "sintoma",
        "sintomas",
        "aroma",
        "aromas",
        "coração",
        "corações",
        # -a endings that are masculine (VOLP)
        "grama",
        "gramas",
        "dia",
        "dias",
        "problema",
        "problemas",
        "programa",
        "programas",
        "sistema",
        "sistemas",
        "mapa",
        "mapas",
        "tema",
        "temas",
        "clima",
        "climas",
        "cinema",
        "cinemas",
        "documento",
        "documentos",
        "monumento",
        "monumentos",
        "instrumento",
        "instrumentos",
        "movimento",
        "movimentos",
        "sentimento",
        "sentimentos",
        "conhecimento",
        "conhecimentos",
        "desenvolvimento",
        "desenvolvimentos",
        "sushi",
        "dólar",
        "dólares",
        "real",
        "reais",
        "euro",
        "euros",
        "rico",
        "amigo",
        "amigos",
        # feminine-looking -e nouns that are masculine
        "leite",
        "gelo",
        "gelos",
        "rio",
        "rios",
        "livro",
        "livros",
        "carro",
        "carros",
        "minuto",
        "minutos",
        "segundo",
        "segundos",
        "litro",
        "litros",
        "quilômetro",
        "quilômetros",
        "quilograma",
        "quilogramas",
        "metro",
        "metros",
        "quilowatt",
        "watts",
        "watt",
        "volts",
        "volt",
        "ampere",
        "amperes",
        "gigabyte",
        "gigabytes",
        "megabyte",
        "megabytes",
        "grau",
        "graus",
        "hectare",
        "hectares",
        "hertz",
    }
)

# Words that may stand between a number and the noun it counts ("2 das
# vítimas", "2 outras casas").  Every other function word (articles, "em",
# "na", "com", "para", "e", ...) starts a new phrase, so the noun after it is
# not the counted one: "em 2002 a empresa", "nota 2 em matemática".
_SKIP_WORDS: Final[frozenset[str]] = frozenset(
    {
        "de",
        "dos",
        "das",
        "mais",
        "menos",
        "outro",
        "outra",
        "outros",
        "outras",
        "novo",
        "nova",
        "novos",
        "novas",
        "primeiro",
        "primeira",
        "último",
        "última",
    }
)
_PHRASE_END: Final[frozenset[str]] = frozenset(
    [
        "do",
        "da",
        "e",
        "em",
        "no",
        "na",
        "nos",
        "nas",
        "um",
        "uma",
        "uns",
        "umas",
        "o",
        "a",
        "os",
        "as",
        "à",
        "às",
        "ao",
        "aos",
        "que",
        "com",
        "por",
        "para",
        "muito",
        "muitos",
        "muitas",
        "pouco",
        "poucos",
        "poucas",
        "cada",
        "todo",
        "toda",
        "todos",
        "todas",
        "aproximadamente",
        "cerca",
        "sobre",
        "num",
        "numa",
        "pelo",
        "pela",
        "pelos",
        "pelas",
        "se",
        "ou",
    ]
)
# "às 2 da tarde", "às 2 e meia": the counted noun is the unwritten "horas".
_HOURS_RE: Final = re.compile(r"[ \t]+(?:da[ \t]+(?:manhã|tarde|noite|madrugada)|e[ \t]+meia)\b")

# Adjectives that may stand between a number and its noun ("2 grandes casas").
# The value is the adjective's own gender, or None when it has one form for
# both genders.  At most _MAX_ADJECTIVES are skipped (P1-2).
_ADJECTIVES: Final[dict[str, Gender | None]] = {
    "grande": None,
    "grandes": None,
    "enorme": None,
    "enormes": None,
    "excelente": None,
    "excelentes": None,
    "importante": None,
    "importantes": None,
    "diferente": None,
    "diferentes": None,
    "principal": None,
    "principais": None,
    "maior": None,
    "maiores": None,
    "menor": None,
    "menores": None,
    "melhor": None,
    "melhores": None,
    "pior": None,
    "piores": None,
    "pequeno": "m",
    "pequenos": "m",
    "pequena": "f",
    "pequenas": "f",
    "bom": "m",
    "bons": "m",
    "boa": "f",
    "boas": "f",
    "belo": "m",
    "belos": "m",
    "bela": "f",
    "belas": "f",
    "velho": "m",
    "velhos": "m",
    "velha": "f",
    "velhas": "f",
    "lindo": "m",
    "lindos": "m",
    "linda": "f",
    "lindas": "f",
    "ótimo": "m",
    "ótimos": "m",
    "ótima": "f",
    "ótimas": "f",
    "mesmo": "m",
    "mesmos": "m",
    "mesma": "f",
    "mesmas": "f",
    "primeiros": "m",
    "primeiras": "f",
    "últimos": "m",
    "últimas": "f",
}
_MAX_ADJECTIVES: Final = 2

# Only horizontal whitespace may separate the number from its noun: a newline
# (or any punctuation, since a letter must follow) ends the noun phrase.  The
# CLI used to agree "1" with the next line ("linha um 1\nlinha" -> "uma").
_WORD_RE: Final = re.compile(r"^[ \t ]+([^\W\d_]+)", re.UNICODE)


def following_noun(after: str) -> tuple[Gender | None, str | None]:
    """Return ``(gender, noun)`` for the token following a number.

    ``de``/``dos``/``das`` are skipped so that ``" de pessoas"`` still yields
    ``("f", "pessoas")``; any other function word ends the noun phrase, except
    in clock hours ("2 da tarde", "2 e meia").  The invariable
    ``mil`` right after the number is looked past, because the number agrees
    with the counted noun ("duas mil pessoas"); ``milhão``/``bilhão`` are
    masculine nouns and are returned as such.  Up to two adjectives are
    skipped ("duas grandes casas"); if no noun follows them, the last gendered
    adjective decides.  ``(None, None)`` is returned when no noun follows
    (end of text, line break, punctuation, another number).
    """
    if _HOURS_RE.match(after):
        return "f", None
    rest = after
    adjectives = 0
    adjective_gender: Gender | None = None
    for position in range(8):
        match = _WORD_RE.match(rest)
        if match is None:
            break
        word = match.group(1).lower()
        rest = rest[match.end() :]
        if position == 0 and word == "mil":
            continue
        if word in _PHRASE_END:
            break
        if word in _SKIP_WORDS:
            continue
        if word in _ADJECTIVES and adjectives < _MAX_ADJECTIVES:
            adjectives += 1
            adjective_gender = _ADJECTIVES[word] or adjective_gender
            continue
        return noun_gender(word), word
    return adjective_gender, None


def noun_gender(word: str | None) -> Gender | None:
    """Best-effort grammatical gender of a lowercase noun token.

    ``None`` means "no opinion" (no noun or unknown token); callers then keep
    the masculine default.  The morphological fallback is documented and
    intentionally conservative:

    * ``-ção``/``-são``/``-dade``/``-tude``/``-gem`` (and plurals) ->
      feminine, except the curated masculine exceptions ("coração");
    * ``-a`` -> feminine, except the curated masculine exceptions;
    * ``-o``, ``-e``, other endings -> masculine, except curated feminine -e
      nouns such as ``noite``/``chave``;
    * loanwords ending in a consonant or in ``-i``/``-u`` default to masculine.
    """
    if not word:
        return None
    token = word.lower()
    for candidate in (token, token[:-1] if token.endswith("s") else token):
        if candidate in _FEMININE:
            return "f"
        if candidate in _MASCULINE:
            return "m"
    if token.endswith(_FEMININE_SUFFIXES):
        return "f"
    # A regular plural is classified by its singular ("crianças" -> "criança").
    stem = token[:-1] if token.endswith("s") else token
    if stem.endswith("a"):
        return "f"
    return "m"


def agreement_gender(after: str) -> Gender:
    """Gender to use for a number, derived from the noun that follows it."""
    gender, _noun = following_noun(after)
    return gender or "m"
