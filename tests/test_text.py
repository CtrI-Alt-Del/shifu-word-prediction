import unicodedata

import pytest

from prediction.text import content_words, normalize, split_input, tokenize


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Como Ganhar XP?", "como ganhar xp"),
        ("  como   ver\tmeu\nprogresso  ", "como ver meu progresso"),
        ("o que é o mentor", "o que é o mentor"),
        ("como iniciar, de novo, o diagnóstico!", "como iniciar de novo o diagnóstico"),
        ("nível_2", "nível 2"),
        ("", ""),
        ("?!.", ""),
    ],
)
def test_normalize(raw, expected):
    assert normalize(raw) == expected


def test_normalize_keeps_accents_as_different_words():
    assert normalize("é") != normalize("e")


def test_normalize_joins_decomposed_accents():
    decomposed = unicodedata.normalize("NFD", "avaliação")
    assert normalize(decomposed) == "avaliação"


def test_tokenize():
    assert tokenize("Como criar um objetivo?") == ["como", "criar", "um", "objetivo"]


def test_tokenize_empty_text():
    assert tokenize("   ") == []


@pytest.mark.parametrize(
    ("raw", "complete", "partial"),
    [
        ("como iniciar u", ["como", "iniciar"], "u"),
        ("como iniciar ", ["como", "iniciar"], ""),
        ("como iniciar?", ["como", "iniciar"], ""),
        ("Como", [], "como"),
        ("", [], ""),
        ("   ", [], ""),
        ("o que é", ["o", "que"], "é"),
    ],
)
def test_split_input(raw, complete, partial):
    assert split_input(raw) == (complete, partial)


def test_content_words_removes_common_words():
    words = tokenize("Como começo uma tarefa de programação?")
    assert content_words(words) == ["começo", "tarefa", "programação"]


def test_content_words_keeps_the_order():
    assert content_words(["xp", "o", "nível", "e", "sequência"]) == ["xp", "nível", "sequência"]
