"""Testes das sugestões. Responsável: pessoa 3."""

import json
from pathlib import Path

import pytest

from prediction.contracts import Candidate
from prediction.model import NextWordModel
from prediction.suggestions import suggest
from prediction.text import normalize


class FakeModel:
    def __init__(self, transitions, trained=True, frequencies=None):
        self.transitions = transitions
        self.is_trained = trained
        self.frequencies = frequencies or {}

    def frequency(self, word):
        return self.frequencies.get(normalize(word), 0)

    def knows(self, word):
        return normalize(word) in self.transitions

    def predict(self, word, k=3, prefix=""):
        candidates = self.transitions.get(normalize(word), [])
        candidates = [
            candidate for candidate in candidates if candidate.word.startswith(prefix)
        ]
        return candidates[:k]


def sample_transitions():
    return {
        "iniciar": [
            Candidate("uma", 0.7),
            Candidate("um", 0.2),
            Candidate("o", 0.1),
        ],
        "uma": [Candidate("atividade", 0.8), Candidate("meta", 0.2)],
        "atividade": [Candidate("da", 0.8), Candidate("uma", 0.2)],
        "da": [Candidate("habilidade", 0.9)],
    }


def test_suggest_with_empty_or_incomplete_input_returns_no_suggestions():
    model = FakeModel(sample_transitions())

    assert suggest(model, "", []).suggestions == []
    assert suggest(model, "in", []).context_word is None
    assert suggest(model, "in", []).suggestions == []


def test_suggest_returns_empty_prediction_when_model_has_no_training():
    prediction = suggest(FakeModel({}, trained=False), "como iniciar ", [])

    assert prediction.context_word == "iniciar"
    assert prediction.unknown_word is False
    assert prediction.next_word is None
    assert prediction.suggestions == []


def test_suggest_marks_unknown_context_without_inventing_candidates():
    prediction = suggest(FakeModel(sample_transitions()), "como dançar ", [])

    assert prediction.context_word == "dançar"
    assert prediction.unknown_word is True
    assert prediction.next_word is None
    assert prediction.suggestions == []


def test_suggest_exposes_first_step_and_remaining_probability():
    prediction = suggest(FakeModel(sample_transitions()), "como iniciar ", [])

    assert prediction.context_word == "iniciar"
    assert prediction.unknown_word is False
    assert [candidate.word for candidate in prediction.next_word.candidates] == [
        "uma",
        "um",
        "o",
    ]
    assert prediction.next_word.others == pytest.approx(0)
    total = sum(candidate.probability for candidate in prediction.next_word.candidates)
    assert total + prediction.next_word.others == pytest.approx(1)


def test_suggest_builds_ranked_phrases_and_stops_before_repeated_words():
    history = ["como iniciar uma atividade da habilidade"]
    prediction = suggest(FakeModel(sample_transitions()), "como iniciar ", history)

    assert prediction.suggestions
    assert [suggestion.score for suggestion in prediction.suggestions] == sorted(
        (suggestion.score for suggestion in prediction.suggestions), reverse=True
    )
    best = prediction.suggestions[0]
    assert best.typed == "como iniciar"
    assert best.completion == " uma atividade da habilidade"
    assert best.already_asked is True
    assert [(step.from_word, step.word) for step in best.steps] == [
        ("iniciar", "uma"),
        ("uma", "atividade"),
        ("atividade", "da"),
        ("da", "habilidade"),
    ]
    assert all(
        "uma atividade da habilidade uma" not in suggestion.completion
        for suggestion in prediction.suggestions
    )


def test_partial_word_filters_only_the_first_step_and_joins_without_a_space():
    model = FakeModel(sample_transitions())
    prediction = suggest(model, "como iniciar u", [])

    assert [candidate.word for candidate in prediction.next_word.candidates] == ["uma", "um"]
    best = prediction.suggestions[0]
    assert best.typed == "como iniciar u"
    assert best.completion.startswith("ma ")
    assert best.typed + best.completion == "como iniciar uma atividade da habilidade"


def test_already_asked_uses_normalized_full_suggestion():
    prediction = suggest(
        FakeModel(sample_transitions()),
        "Como iniciar ",
        ["como iniciar uma atividade da habilidade?"],
    )

    assert prediction.suggestions[0].already_asked is True


def test_limits_control_beam_width_candidate_count_and_length():
    model = FakeModel(sample_transitions())
    prediction = suggest(
        model,
        "como iniciar ",
        [],
        beam_width=2,
        candidates_per_step=1,
        max_words=2,
    )

    assert len(prediction.next_word.candidates) == 1
    assert len(prediction.suggestions) <= 2
    assert all(len(suggestion.steps) <= 2 for suggestion in prediction.suggestions)


def test_real_seed_questions_train_a_model_that_completes_an_incomplete_word():
    seed_path = Path(__file__).parents[1] / "data" / "seed_history.json"
    questions = json.loads(seed_path.read_text(encoding="utf-8"))
    model = NextWordModel()
    model.fit(questions)

    prediction = suggest(model, "como iniciar u", questions)

    assert prediction.next_word is not None
    assert prediction.next_word.candidates
    assert any(candidate.word.startswith("u") for candidate in prediction.next_word.candidates)
    assert all(suggestion.completion.startswith("ma") for suggestion in prediction.suggestions)


def test_partial_word_that_already_matches_candidate_does_not_repeat_it():
    seed_path = Path(__file__).parents[1] / "data" / "seed_history.json"
    questions = json.loads(seed_path.read_text(encoding="utf-8"))
    model = NextWordModel()
    model.fit(questions)

    prediction = suggest(model, "como iniciar", questions)

    assert prediction.next_word is not None
    assert prediction.next_word.candidates[0].word == "iniciar"
    assert prediction.suggestions
    assert all(
        not suggestion.completion.startswith("iniciar")
        for suggestion in prediction.suggestions
    )
    assert all(
        (suggestion.typed + suggestion.completion).startswith("como iniciar ")
        for suggestion in prediction.suggestions
    )
    assert any(
        suggestion.typed + suggestion.completion
        == "como iniciar uma atividade da habilidade"
        for suggestion in prediction.suggestions
    )


def test_tied_sentences_prefer_words_more_frequent_in_history():
    transitions = {
        "como": [Candidate("cozinhar", 0.5), Candidate("pedir", 0.5)],
    }
    model = FakeModel(transitions, frequencies={"cozinhar": 1, "pedir": 3})

    prediction = suggest(model, "como ", [])

    assert [s.completion for s in prediction.suggestions] == [" pedir", " cozinhar"]


def test_tied_sentences_with_same_frequency_use_alphabetical_order():
    transitions = {
        "como": [Candidate("pedir", 0.5), Candidate("cozinhar", 0.5)],
    }
    model = FakeModel(transitions, frequencies={"cozinhar": 2, "pedir": 2})

    prediction = suggest(model, "como ", [])

    assert [s.completion for s in prediction.suggestions] == [" cozinhar", " pedir"]


def test_score_is_the_geometric_mean_and_does_not_favor_short_sentences():
    transitions = {
        "como": [Candidate("ver", 0.3), Candidate("iniciar", 0.25)],
        "ver": [Candidate("xp", 0.3)],
        "iniciar": [Candidate("uma", 0.5)],
        "uma": [Candidate("atividade", 0.5)],
    }
    model = FakeModel(transitions)

    prediction = suggest(model, "como ", [])

    assert [s.completion for s in prediction.suggestions] == [
        " iniciar uma atividade",
        " ver xp",
    ]
    # Pela multiplicação pura, "ver xp" venceria: 0,09 contra 0,0625.
    first, second = prediction.suggestions
    assert first.score == pytest.approx((0.25 * 0.5 * 0.5) ** (1 / 3))
    assert second.score == pytest.approx((0.3 * 0.3) ** (1 / 2))
