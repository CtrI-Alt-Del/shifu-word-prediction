"""Rotas Flask.

Estas rotas ainda são falsas. Elas devolvem os exemplos de tests/fixtures/ no
formato combinado em documentation/architecture.md, para que a página possa ser
feita antes do modelo existir. A pessoa 2 troca cada rota pela versão real, que
chama storage.py e a previsão, sem mudar o formato das respostas.

O estado falso só tem uma chave: se o histórico está vazio. "/reset" esvazia o
histórico e "/examples" ou "/search" voltam a mostrar os exemplos.

Em "/search", uma pergunta sem nenhuma palavra dos exemplos, como "qual o preço
da assinatura", devolve o estado "Nenhum conteúdo parecido". Qualquer outra
pergunta devolve os resultados de exemplo.
"""

import json
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from prediction.text import content_words, normalize, split_input, tokenize

FIXTURES = Path(__file__).parent / "tests" / "fixtures"

EMPTY_HISTORY = {"total_questions": 0, "total_pairs": 0}


class BadRequest(Exception):
    """Corpo inválido ou campo faltando."""


def load_fixture(name: str) -> dict:
    with open(FIXTURES / f"{name}.json", encoding="utf-8") as file:
        return json.load(file)


def fake_vocabulary() -> set[str]:
    texts = [question["text"] for question in load_fixture("history")["questions"]]
    for result in load_fixture("search")["results"]:
        texts += [result["title"], result["text"]]
    return {word for text in texts for word in tokenize(text)}


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(FAKE_HISTORY_EMPTY=False)
    app.config.update(config or {})

    def history_is_empty() -> bool:
        return app.config["FAKE_HISTORY_EMPTY"]

    def history_summary() -> dict:
        if history_is_empty():
            return dict(EMPTY_HISTORY)
        return load_fixture("predict")["history"]

    def read_text_field(name: str) -> str:
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not isinstance(body.get(name), str):
            raise BadRequest(f'O corpo precisa ser JSON com o campo de texto "{name}".')
        return body[name]

    def empty_prediction(context_word: str | None = None, unknown_word: bool = False) -> dict:
        return {
            "context_word": context_word,
            "unknown_word": unknown_word,
            "next_word": None,
            "suggestions": [],
            "history": history_summary(),
        }

    @app.errorhandler(BadRequest)
    def bad_request(error: BadRequest):
        return jsonify(error=str(error)), 400

    @app.errorhandler(HTTPException)
    def http_error(error: HTTPException):
        return jsonify(error=error.description), error.code

    @app.errorhandler(Exception)
    def unexpected_error(error: Exception):
        app.logger.exception(error)
        return jsonify(error="Erro inesperado no servidor."), 500

    @app.get("/")
    def index():
        return render_template("index.html", history=history_summary())

    @app.post("/predict")
    def predict():
        text = read_text_field("text")
        complete, _partial = split_input(text)
        if history_is_empty() or not complete:
            return jsonify(empty_prediction())

        context_word = complete[-1]
        known_words = {pair["from_word"] for pair in load_fixture("history")["pairs"]}
        if context_word not in known_words:
            return jsonify(empty_prediction(context_word, unknown_word=True))

        return jsonify(load_fixture("predict"))

    @app.post("/search")
    def search():
        question = read_text_field("question")
        if not normalize(question):
            raise BadRequest("A pergunta está vazia.")
        app.config["FAKE_HISTORY_EMPTY"] = False
        response = load_fixture("search")

        words = tokenize(question)
        response["learned_pairs"] = [
            {"from_word": a, "to_word": b} for a, b in zip(words, words[1:])
        ]

        vocabulary = fake_vocabulary()
        query_words = content_words(words)
        if not any(word in vocabulary for word in query_words):
            response["results"] = []
            response["query_words"] = [
                {"word": word, "known": False, "nearest": None, "similarity": None}
                for word in query_words
            ]
        return jsonify(response)

    @app.get("/history")
    def history():
        if history_is_empty():
            return jsonify({**EMPTY_HISTORY, "questions": [], "pairs": []})
        return jsonify(load_fixture("history"))

    @app.post("/examples")
    def examples():
        app.config["FAKE_HISTORY_EMPTY"] = False
        return jsonify(history_summary())

    @app.post("/reset")
    def reset():
        app.config["FAKE_HISTORY_EMPTY"] = True
        return jsonify(history_summary())

    return app
