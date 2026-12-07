"""Confere os contratos de dados.

Responsável: pessoa 1. Estes testes garantem que os exemplos de tests/fixtures/
seguem os tipos de prediction/contracts.py e que as rotas devolvem respostas
nesse formato. O comportamento das rotas fica em tests/test_app.py.
"""

import json
import math
from dataclasses import fields
from datetime import datetime
from pathlib import Path

import pytest

from app import create_app
from prediction.contracts import (
    Candidate,
    NextWord,
    PairCount,
    Prediction,
    QueryWord,
    SearchOutcome,
    SearchResult,
    Step,
    Suggestion,
)

FIXTURES = Path(__file__).parent / "fixtures"
SUMMARY_KEYS = {"total_questions", "total_pairs"}


def load(name):
    with open(FIXTURES / f"{name}.json", encoding="utf-8") as file:
        return json.load(file)


def keys_of(cls):
    return {field.name for field in fields(cls)}


def assert_prediction_shape(data):
    assert set(data) == keys_of(Prediction) | {"history"}
    assert set(data["history"]) == SUMMARY_KEYS
    if data["next_word"] is not None:
        assert set(data["next_word"]) == keys_of(NextWord)
        for candidate in data["next_word"]["candidates"]:
            assert set(candidate) == keys_of(Candidate)
    for suggestion in data["suggestions"]:
        assert set(suggestion) == keys_of(Suggestion)
        for step in suggestion["steps"]:
            assert set(step) == keys_of(Step)


def assert_history_shape(data):
    assert set(data) == SUMMARY_KEYS | {"questions", "pairs"}
    for question in data["questions"]:
        assert set(question) == {"text", "count", "last_sent_at"}
    for pair in data["pairs"]:
        assert set(pair) == keys_of(PairCount)


def assert_search_shape(data):
    assert set(data) == keys_of(SearchOutcome) | {"learned_pairs", "history"}
    for result in data["results"]:
        assert set(result) == keys_of(SearchResult)
    for word in data["query_words"]:
        assert set(word) == keys_of(QueryWord)
        if not word["known"]:
            assert word["nearest"] is None and word["similarity"] is None
    for pair in data["learned_pairs"]:
        assert set(pair) == {"from_word", "to_word"}
    assert set(data["history"]) == SUMMARY_KEYS


# Exemplos


def test_predict_fixture_follows_the_contract():
    assert_prediction_shape(load("predict"))


def test_predict_fixture_scores_are_the_geometric_mean_of_the_steps():
    for suggestion in load("predict")["suggestions"]:
        steps = suggestion["steps"]
        product = math.prod(step["probability"] for step in steps)
        assert suggestion["score"] == pytest.approx(product ** (1 / len(steps)), abs=1e-4)


def test_predict_fixture_first_step_adds_up_to_one():
    next_word = load("predict")["next_word"]
    total = sum(candidate["probability"] for candidate in next_word["candidates"])
    assert total + next_word["others"] == pytest.approx(1)


def test_predict_fixture_suggestions_are_sorted_by_score():
    scores = [suggestion["score"] for suggestion in load("predict")["suggestions"]]
    assert scores == sorted(scores, reverse=True)


def test_history_fixture_follows_the_contract():
    assert_history_shape(load("history"))


def test_history_fixture_totals_match_the_lists():
    history = load("history")
    assert history["total_questions"] == sum(q["count"] for q in history["questions"])
    assert history["total_pairs"] == len(history["pairs"])


def test_history_fixture_is_sorted():
    history = load("history")
    sent_at = [datetime.fromisoformat(q["last_sent_at"]) for q in history["questions"]]
    assert sent_at == sorted(sent_at, reverse=True)
    counts = [pair["count"] for pair in history["pairs"]]
    assert counts == sorted(counts, reverse=True)


def test_fixtures_agree_on_the_history_summary():
    history = load("history")
    assert load("predict")["history"] == {key: history[key] for key in SUMMARY_KEYS}


def test_search_fixture_follows_the_contract():
    assert_search_shape(load("search"))


def test_search_fixture_results_are_sorted_and_above_the_minimum():
    similarities = [result["similarity"] for result in load("search")["results"]]
    assert similarities == sorted(similarities, reverse=True)
    assert all(similarity >= 0.3 for similarity in similarities)


def test_search_fixture_query_words_skip_common_words():
    from prediction.text import content_words, tokenize

    words = [word["word"] for word in load("search")["query_words"]]
    assert words == content_words(tokenize("como começo uma tarefa de programação"))


def test_fixtures_are_up_to_date_with_the_generator():
    from tests.fixtures import generate

    assert load("history") == generate.history()
    assert load("predict") == generate.predict()
    assert load("search") == generate.search()


# Rotas


@pytest.fixture
def client(tmp_path):
    """Servidor com um histórico temporário, já com as perguntas de exemplo."""
    app = create_app({"TESTING": True, "HISTORY_PATH": tmp_path / "history.json"})
    client = app.test_client()
    client.post("/examples")
    return client


def test_index_renders_the_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Histórico" in response.get_data(as_text=True)


def test_predict_returns_a_prediction(client):
    response = client.post("/predict", json={"text": "como iniciar "})
    assert response.status_code == 200
    assert_prediction_shape(response.get_json())


def test_predict_with_empty_text_has_no_suggestions(client):
    data = client.post("/predict", json={"text": ""}).get_json()
    assert_prediction_shape(data)
    assert data["next_word"] is None
    assert data["suggestions"] == []


def test_predict_with_unknown_word(client):
    data = client.post("/predict", json={"text": "como dançar "}).get_json()
    assert_prediction_shape(data)
    assert data["unknown_word"] is True
    assert data["context_word"] == "dançar"
    assert data["next_word"] is None


@pytest.mark.parametrize("body", [None, {}, {"text": 3}, ["como"]])
def test_predict_rejects_an_invalid_body(client, body):
    response = client.post("/predict", json=body)
    assert response.status_code == 400
    assert set(response.get_json()) == {"error"}


def test_search_returns_results_and_the_history(client):
    response = client.post("/search", json={"question": "como começo uma tarefa de programação"})
    assert response.status_code == 200
    data = response.get_json()
    assert_search_shape(data)
    assert data["results"]
    assert data["learned_pairs"][0] == {"from_word": "como", "to_word": "começo"}


def test_search_without_similar_content(client):
    data = client.post("/search", json={"question": "qual o preço da assinatura"}).get_json()
    assert_search_shape(data)
    assert data["results"] == []
    assert [word["word"] for word in data["query_words"]] == ["preço", "assinatura"]
    assert not any(word["known"] for word in data["query_words"])


@pytest.mark.parametrize("question", ["", "   ", "?!"])
def test_search_rejects_an_empty_question(client, question):
    response = client.post("/search", json={"question": question})
    assert response.status_code == 400
    assert set(response.get_json()) == {"error"}


def test_history_returns_questions_and_pairs(client):
    response = client.get("/history")
    assert response.status_code == 200
    assert_history_shape(response.get_json())


def test_reset_empties_the_history(client):
    response = client.post("/reset")
    assert response.status_code == 200
    assert response.get_json() == {"total_questions": 0, "total_pairs": 0}

    history = client.get("/history").get_json()
    assert_history_shape(history)
    assert history["questions"] == [] and history["pairs"] == []

    prediction = client.post("/predict", json={"text": "como iniciar "}).get_json()
    assert prediction["suggestions"] == []
    assert prediction["history"]["total_questions"] == 0


def test_examples_fill_the_history_again(client):
    client.post("/reset")
    response = client.post("/examples")
    assert response.status_code == 200
    assert set(response.get_json()) == SUMMARY_KEYS
    assert response.get_json()["total_questions"] > 0


def test_unknown_route_returns_json_error(client):
    response = client.get("/nada")
    assert response.status_code == 404
    assert set(response.get_json()) == {"error"}
