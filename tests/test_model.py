"""Testes do modelo. Responsável: pessoa 3."""

import pytest

from prediction.contracts import PairCount
from prediction.model import NextWordModel


def test_fit_counts_pairs_within_each_question():
    model = NextWordModel()
    model.fit(["Como iniciar uma atividade?", "como iniciar uma atividade"])

    assert model.pair_counts() == [
        PairCount("como", "iniciar", 2),
        PairCount("iniciar", "uma", 2),
        PairCount("uma", "atividade", 2),
    ]


def test_fit_does_not_create_pairs_across_questions():
    model = NextWordModel()
    model.fit(["criar", "um objetivo"])

    assert model.pair_counts() == [PairCount("um", "objetivo", 1)]
    assert not model.knows("criar")


def test_model_knows_words_that_have_a_following_word():
    model = NextWordModel()
    model.fit(["como criar um objetivo"])

    assert model.knows("COMO")
    assert model.knows("criar")
    assert model.knows("um")
    assert not model.knows("objetivo")
    assert not model.knows("inexistente")


def test_predict_returns_only_observed_following_words_in_probability_order():
    model = NextWordModel()
    model.fit(["iniciar uma atividade", "iniciar o diagnóstico"])

    candidates = model.predict("iniciar", k=3)

    assert {candidate.word for candidate in candidates} == {"uma", "o"}
    assert [candidate.probability for candidate in candidates] == sorted(
        (candidate.probability for candidate in candidates), reverse=True
    )
    assert all(candidate.probability > 0 for candidate in candidates)


def test_predict_filters_by_prefix_before_applying_limit():
    model = NextWordModel()
    model.fit(["criar um objetivo", "criar uma habilidade", "criar o objetivo"])

    candidates = model.predict("criar", k=1, prefix="u")

    assert len(candidates) == 1
    assert candidates[0].word in {"um", "uma"}
    assert candidates[0].probability < 1


def test_predict_returns_no_candidates_for_unknown_words_or_untrained_model():
    model = NextWordModel()

    assert model.predict("como") == []
    assert model.pair_counts() == []
    assert not model.is_trained

    model.fit(["como iniciar uma atividade"])
    assert model.predict("atividade") == []
    assert model.predict("desconhecida") == []


def test_refitting_with_no_pairs_clears_previous_training():
    model = NextWordModel()
    model.fit(["como iniciar uma atividade"])
    assert model.is_trained

    model.fit(["uma"])

    assert not model.is_trained
    assert not model.knows("como")
    assert model.pair_counts() == []
    assert model.predict("como") == []


def test_tied_candidates_prefer_the_word_more_frequent_in_history():
    model = NextWordModel()
    model.fit(["como cozinhar", "como estudar", "como pedir", "pedir ajuda", "pedir agora"])

    candidates = model.predict("como")

    assert [candidate.word for candidate in candidates] == ["pedir", "cozinhar", "estudar"]
    assert candidates[0].probability == candidates[1].probability


def test_tied_candidates_with_same_frequency_use_alphabetical_order():
    model = NextWordModel()
    model.fit(["como pedir", "como cozinhar", "como estudar"])

    assert [candidate.word for candidate in model.predict("como")] == [
        "cozinhar",
        "estudar",
        "pedir",
    ]


def test_frequency_counts_every_position_in_history():
    model = NextWordModel()
    model.fit(["Pedir ajuda", "como pedir", "pedir"])

    assert model.frequency("pedir") == 3
    assert model.frequency("PEDIR") == 3
    assert model.frequency("nunca") == 0


def test_pair_count_order_uses_alphabetical_ties():
    model = NextWordModel()
    model.fit(["b x", "a y"])

    assert model.pair_counts() == [
        PairCount("a", "y", 1),
        PairCount("b", "x", 1),
    ]


@pytest.mark.parametrize("question", ["", "   ", "?!"])
def test_fit_with_text_without_words_leaves_model_untrained(question):
    model = NextWordModel()
    model.fit([question])

    assert not model.is_trained
