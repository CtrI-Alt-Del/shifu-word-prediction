"""Testes do comportamento das rotas reais. Responsável: pessoa 1.

A forma das respostas já é conferida em tests/test_contracts.py. Cada teste usa
um histórico numa pasta temporária, no lugar de instance/history.json.
"""

import json
from datetime import datetime

import pytest

from app import create_app
from storage import load_seed_questions

DEMO_QUESTION = "como começo uma tarefa de programação"


@pytest.fixture
def history_path(tmp_path):
    return tmp_path / "history.json"


@pytest.fixture
def client(history_path):
    return create_app({"TESTING": True, "HISTORY_PATH": history_path}).test_client()


def saved_questions(history_path):
    with open(history_path, encoding="utf-8") as file:
        return json.load(file)["questions"]


def next_words(client, text):
    next_word = client.post("/predict", json={"text": text}).get_json()["next_word"]
    return [candidate["word"] for candidate in next_word["candidates"]] if next_word else []


def send(client, question):
    return client.post("/search", json={"question": question}).get_json()


# Início


def test_the_app_starts_without_history(client):
    history = client.get("/history").get_json()
    assert history == {"total_questions": 0, "total_pairs": 0, "questions": [], "pairs": []}

    prediction = client.post("/predict", json={"text": "como iniciar "}).get_json()
    assert prediction["next_word"] is None
    assert prediction["suggestions"] == []
    assert prediction["unknown_word"] is False


def test_the_history_survives_a_restart(history_path):
    first = create_app({"TESTING": True, "HISTORY_PATH": history_path}).test_client()
    send(first, "como ver meu progresso")

    second = create_app({"TESTING": True, "HISTORY_PATH": history_path}).test_client()
    assert second.get("/history").get_json()["total_questions"] == 1
    assert next_words(second, "como ver ") == ["meu"]


def test_the_page_shows_the_saved_total(client):
    client.post("/examples")
    page = client.get("/").get_data(as_text=True)
    assert f"{len(load_seed_questions())} perguntas" in page


def test_the_page_receives_the_search_minimum(client, monkeypatch):
    monkeypatch.setattr("app.MIN_SIMILARITY", 0.45)
    page = client.get("/").get_data(as_text=True)
    assert 'data-min-similarity="0.45"' in page


# Perguntas de exemplo


def test_examples_are_saved_with_the_time_and_train_the_models(client, history_path):
    seeds = load_seed_questions()
    summary = client.post("/examples").get_json()

    assert summary["total_questions"] == len(seeds)
    assert summary["total_pairs"] > 0
    saved = saved_questions(history_path)
    assert [entry["text"] for entry in saved] == seeds
    assert datetime.fromisoformat(saved[0]["sent_at"]).tzinfo is not None
    assert "uma" in next_words(client, "como iniciar ")


def test_a_partial_word_filters_the_next_word(client):
    client.post("/examples")
    words = next_words(client, "como iniciar a")
    assert words
    assert all(word.startswith("a") for word in words)


# Envio


def test_a_sent_question_teaches_the_prediction(client):
    send(client, "Como iniciar uma atividade da habilidade?")

    prediction = client.post("/predict", json={"text": "como iniciar "}).get_json()
    suggestion = prediction["suggestions"][0]
    assert suggestion["typed"] + suggestion["completion"] == "como iniciar uma atividade da habilidade"
    assert suggestion["already_asked"] is True


def test_the_search_uses_the_model_from_before_the_question(client):
    first = send(client, "xilofone azul")
    assert first["query_words"][0] == {
        "word": "xilofone",
        "known": False,
        "nearest": None,
        "similarity": None,
    }

    second = send(client, "xilofone azul")
    assert second["query_words"][0]["known"] is True


def test_the_search_returns_every_pair_of_the_question(client):
    data = send(client, "como ver meu progresso")
    assert data["learned_pairs"] == [
        {"from_word": "como", "to_word": "ver"},
        {"from_word": "ver", "to_word": "meu"},
        {"from_word": "meu", "to_word": "progresso"},
    ]
    assert data["history"] == {"total_questions": 1, "total_pairs": 3}


@pytest.mark.parametrize("load_examples", [False, True])
def test_the_demo_question_finds_the_code_activity(client, load_examples):
    if load_examples:
        client.post("/examples")
    data = send(client, DEMO_QUESTION)

    assert data["results"][0]["content_id"] == "atividade-de-codigo"
    nearest = {word["word"]: word["nearest"] for word in data["query_words"]}
    assert nearest["programação"] == "código"


def test_an_empty_question_is_not_saved(client, history_path):
    assert client.post("/search", json={"question": "?!"}).status_code == 400
    assert client.get("/history").get_json()["total_questions"] == 0
    assert not history_path.exists()


# Histórico


def test_the_history_counts_each_send_of_the_same_question(client):
    send(client, "como ver meu progresso")
    send(client, "como criar um objetivo")
    send(client, "Como ver meu  progresso?")

    history = client.get("/history").get_json()
    assert history["total_questions"] == 3
    assert [(question["text"], question["count"]) for question in history["questions"]] == [
        ("como ver meu progresso", 2),
        ("como criar um objetivo", 1),
    ]
    assert history["pairs"][0] == {"from_word": "como", "to_word": "ver", "count": 2}
    assert history["total_pairs"] == len(history["pairs"])


def test_reset_clears_the_history_and_the_prediction(client, history_path):
    client.post("/examples")

    assert client.post("/reset").get_json() == {"total_questions": 0, "total_pairs": 0}
    assert saved_questions(history_path) == []
    assert next_words(client, "como iniciar ") == []
    # O word2vec continua treinado com os conteúdos.
    assert send(client, DEMO_QUESTION)["results"]
