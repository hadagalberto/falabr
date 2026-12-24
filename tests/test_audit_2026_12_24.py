"""Regression vectors of the 2026-12-24 audit (docs/AUDIT-2026-12-24.md).

Expected values are written by hand from the pt-BR grammar cited per table.
"""

from __future__ import annotations

import pytest

from falabr import normalize


# A capital letter before a number is an article, a preposition or a label,
# never "ampere"/"volt"; only "km" marks a road position (tests/test_milestone6.py).
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("A 10 km daqui", "A dez quilômetros daqui"),
        ("A 5 dias do Natal", "A cinco dias do Natal"),
        ("Plano A 3", "Plano A três"),
        ("ha 5 anos", "ha cinco anos"),
        ("50 cm2", "cinquenta cm2"),
        ("Km 23", "quilômetro vinte e três"),
    ],
)
def test_letter_before_number_is_not_a_unit(source: str, expected: str) -> None:
    assert normalize(source) == expected


# Cunha & Cintra, "Numerais": the numeral agrees with the noun it counts.  An
# article or a preposition starts another phrase, so a year or a label does not
# agree with the noun after it.  Hours are feminine ("às duas [horas]").
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("em 2002 a empresa cresceu", "em dois mil e dois a empresa cresceu"),
        ("a Copa de 2002 na Coreia", "a Copa de dois mil e dois na Coreia"),
        ("o capítulo 2 da novela", "o capítulo dois da novela"),
        ("Quarto 1 da casa", "Quarto um da casa"),
        ("nota 2 em matemática", "nota dois em matemática"),
        ("em 2002 e Maria", "em dois mil e dois e Maria"),
        ("1 das vítimas", "uma das vítimas"),
        ("2 outras casas", "duas outras casas"),
        ("às 2 da tarde", "às duas da tarde"),
        ("às 2 e meia", "às duas e meia"),
        ("Chegou às 2.", "Chegou às duas."),
        ("as 2 da frente", "as duas da frente"),
        ("nas 2 em que joguei", "nas duas em que joguei"),
        ("1 ou 2 pessoas", "uma ou duas pessoas"),
        ("de 2 a 3 semanas", "de duas a três semanas"),
        ("2 pizzas", "duas pizzas"),
    ],
)
def test_gender_stops_at_the_end_of_the_noun_phrase(source: str, expected: str) -> None:
    assert normalize(source) == expected


# "ter" and "dom" are also ordinary words, so they need a calendar context.
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("Eu vou ter. Depois saio.", "Eu vou ter. Depois saio."),
        ("Cantar é um dom. Treine.", "Cantar é um dom. Treine."),
        ("seg. e ter. fechado", "segunda-feira e terça-feira fechado"),
        ("Aberto: ter. a dom.", "Aberto: terça-feira a domingo."),
        ("na ter. 14h", "na terça-feira quatorze horas"),
        ("ter., 5/3", "terça-feira, cinco de março"),
    ],
)
def test_ambiguous_weekday_abbreviations(source: str, expected: str) -> None:
    assert normalize(source) == expected


# A capital at the start of a sentence or title does not change the reading.
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("Século XXI", "Século vinte e um"),
        ("Séc. XX", "Século vinte"),
    ],
)
def test_capitalised_century(source: str, expected: str) -> None:
    assert normalize(source) == expected


# A middle initial is not a numeral, and an acronym after a capitalised word is
# still an acronym.
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("João C. Silva", "João C. Silva"),
        ("Maria C. Souza", "Maria C. Souza"),
        ("Carlos M. Pereira", "Carlos M. Pereira"),
        ("Novo CD", "Novo cê dê"),
        ("Nova CLI", "Nova CLI"),
        ("Fase III", "Fase três"),
        ("Tamanho XL", "Tamanho xis ele"),
        ("Pio X", "Pio décimo"),
        ("Ricardo III", "Ricardo terceiro"),
        ("Luiz XV", "Luiz quinze"),
        ("Fernando V. Silva", "Fernando V. Silva"),
        ("D. Pedro I", "Dom Pedro primeiro"),
    ],
)
def test_capitalised_word_before_roman_letters(source: str, expected: str) -> None:
    assert normalize(source) == expected


# "D." is "Dom" before a name, but it is also a middle initial and a label.
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("Tome vitamina D. Ela ajuda.", "Tome vitamina D. Ela ajuda."),
        ("Maria D. Souza", "Maria D. Souza"),
        ("Roberto D. Souza", "Roberto D. Souza"),
        ("Quando D. Pedro chegou", "Quando Dom Pedro chegou"),
        ("Marque a opção D.", "Marque a opção D."),
        ("Ao rei D. João VI", "Ao rei Dom João sexto"),
        ("a Praça D. Bosco", "a Praça Dom Bosco"),
    ],
)
def test_letter_d_is_not_always_dom(source: str, expected: str) -> None:
    assert normalize(source) == expected


# Function words of a headline in capitals are words, not acronyms.
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("PROMOÇÃO DE NATAL", "PROMOÇÃO de natal"),
        ("ENTREGA EM 2 DIAS", "entrega em dois dias"),
        ("MINISTÉRIO DO TRABALHO", "MINISTÉRIO do trabalho"),
        ("O DO publicou a lei", "O dê ó publicou a lei"),
    ],
)
def test_function_words_in_all_caps_text(source: str, expected: str) -> None:
    assert normalize(source) == expected


# "14:30h", "14hs" and "12h30m" are common written forms of a clock time.
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("às 14:30h", "às quatorze horas e trinta minutos"),
        ("às 14:30 h.", "às quatorze horas e trinta minutos."),
        ("14:00hs", "quatorze horas"),
        ("14hs", "quatorze horas"),
        ("8 hrs", "oito horas"),
        ("12h30m", "doze horas e trinta minutos"),
    ],
)
def test_clock_time_with_hour_suffix(source: str, expected: str) -> None:
    assert normalize(source) == expected


# SPEC.md: "de" before the currency after an exact scale.
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("R$ 5 trilhões", "cinco trilhões de reais"),
        ("R$ 1,5 trilhão", "um vírgula cinco trilhões de reais"),
        ("US$ 2 tri", "dois trilhões de dólares"),
    ],
)
def test_money_in_trillions(source: str, expected: str) -> None:
    assert normalize(source) == expected


# SPEC.md, "Grammar of numbers": "10-20" is "de dez a vinte" in context; a unit,
# a currency or a percent sign is that context.  The hyphen is never "menos".
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("Desconto 10-20%", "Desconto de dez a vinte por cento"),
        ("com 10-20% de desconto", "com dez a vinte por cento de desconto"),
        ("5%-10%", "cinco por cento a dez por cento"),
        ("10-20 reais", "de dez a vinte reais"),
        ("R$ 10-20", "de dez a vinte reais"),
        ("R$ 10-R$ 20", "de dez reais a vinte reais"),
        ("£ 1-2 mil", "de uma a duas mil libras"),
        ("Use 1,5-2 kg", "Use de um vírgula cinco a dois quilogramas"),
        ("de 10-20 km", "de dez a vinte quilômetros"),
        ("entre 10–20 kg", "entre dez e vinte quilogramas"),
        ("10–20 kg", "de dez a vinte quilogramas"),
        ("de 1-2 horas", "de uma a duas horas"),
        ("1–2 h", "de uma a duas horas"),
        ("14h-16h", "quatorze horas às dezesseis horas"),
        ("12h-1h", "doze horas à uma hora"),
        ("14:30-15:30", "quatorze horas e trinta minutos às quinze horas e trinta minutos"),
        ("2 kg - R$ 15,90", "dois quilogramas - quinze reais e noventa centavos"),
        ("Queda de -2%", "Queda de menos dois por cento"),
    ],
)
def test_ranges_with_a_unit(source: str, expected: str) -> None:
    assert normalize(source) == expected


# Mixed numbers: the whole part takes the noun, "e" links the fraction.
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("1 1/2 xícara", "uma xícara e meia"),
        ("2 1/2 xícaras de leite", "duas xícaras e meia de leite"),
        ("2 1/2 litros", "dois litros e meio"),
        ("1 3/4 xícara", "uma xícara e três quartos"),
        ("1/2 kg", "meio quilograma"),
        ("1/4 kg", "um quarto de quilograma"),
        ("2 1/2 kg", "dois quilogramas e meio"),
    ],
)
def test_mixed_fractions(source: str, expected: str) -> None:
    assert normalize(source) == expected


# The dot that ends an abbreviation also ends the sentence before a capital.
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("Pão, leite etc. Depois volte.", "Pão, leite etcétera. Depois volte."),
        ("Silva Ltda. Fechou.", "Silva limitada. Fechou."),
        (
            "Fundada em 500 a.C. Roma cresceu.",
            "Fundada em quinhentos antes de Cristo. Roma cresceu.",
        ),
        ("pão etc. e leite", "pão etcétera e leite"),
    ],
)
def test_sentence_period_after_abbreviation(source: str, expected: str) -> None:
    assert normalize(source) == expected


# "0800-123-4567" is as common as the spaced form.
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("0800-123-4567", "zero oitocentos, um dois três, quatro cinco seis sete"),
        ("0800 123-4567", "zero oitocentos, um dois três, quatro cinco seis sete"),
        ("0800 1234567", "zero oitocentos, um dois três, quatro cinco seis sete"),
    ],
)
def test_service_phone_with_hyphens(source: str, expected: str) -> None:
    assert normalize(source) == expected


# U+2212 is the minus sign; NFD text (macOS, PDF extraction) is canonically
# equivalent to NFC text (Unicode Standard Annex #15).
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("\u22125 °C", "menos cinco graus Celsius"),
        ("R$ \u22125", "menos cinco reais"),
        ("a \u2212 b", "a \u2212 b"),
        ("5 de marc\u0327o", "cinco de março"),
        ("R$ 2 milho\u0303es", "dois milhões de reais"),
    ],
)
def test_unicode_minus_and_decomposed_text(source: str, expected: str) -> None:
    assert normalize(source) == expected


# Instrução Normativa RFB nº 2.229/2024: twelve letters or digits plus two
# numeric check digits.  The numbers below are synthetic.
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (
            "CNPJ 12.ABC.345/01DE-35",
            "cê ene pê jota um dois, á bê cê, três quatro cinco, zero um dê e, três cinco",
        ),
        (
            "CNPJ: 12ABC34501DE35",
            "cê ene pê jota: um dois, á bê cê, três quatro cinco, zero um dê e, três cinco",
        ),
        (
            "CNPJ 12345678000195",
            "cê ene pê jota um dois, três quatro cinco, seis sete oito, zero zero zero um, nove cinco",
        ),
        (
            "CNPJ AB.123.4C5/0001-07",
            "cê ene pê jota á bê, um dois três, quatro cê cinco, zero zero zero um, zero sete",
        ),
    ],
)
def test_alphanumeric_cnpj(source: str, expected: str) -> None:
    assert normalize(source) == expected


# Two years joined by a hyphen are a period; other 4-4 groups stay phones.
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        (
            "Temporada 2024-2025",
            "Temporada de dois mil e vinte e quatro a dois mil e vinte e cinco",
        ),
        ("em 1998-1999", "em mil novecentos e noventa e oito a mil novecentos e noventa e nove"),
        ("(11) 2024-2025", "onze, dois zero dois quatro, dois zero dois cinco"),
        ("Tel.: 2024-2025", "telefone: dois zero dois quatro, dois zero dois cinco"),
        ("telefone 2024-2025", "telefone dois zero dois quatro, dois zero dois cinco"),
        ("3333-4444", "três três três três, quatro quatro quatro quatro"),
    ],
)
def test_year_range_is_not_a_phone_number(source: str, expected: str) -> None:
    assert normalize(source) == expected


# A range ends with its line: the next one may start with a list marker or with
# a word that looks like a unit symbol.
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("placar de 2-1\nA torcida vibrou", "placar de dois a um\nA torcida vibrou"),
        ("páginas 10–20\nA seguir", "páginas de dez a vinte\nA seguir"),
        ("Pix: 5%\n- 10% à vista", "Pix: cinco por cento\n- dez por cento à vista"),
        ("14h\n- 16h", "quatorze horas\n- dezesseis horas"),
        ("R$ 10\n- R$ 20", "dez reais\n- vinte reais"),
    ],
)
def test_range_does_not_cross_a_line_break(source: str, expected: str) -> None:
    assert normalize(source) == expected
