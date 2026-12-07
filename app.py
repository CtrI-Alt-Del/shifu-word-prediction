"""Rotas Flask.

Responsável: pessoa 1. As rotas só leem a requisição, chamam storage.py e os
modelos e devolvem JSON no formato de documentation/architecture.md.

Os dois modelos ficam na memória. Eles são treinados ao iniciar, com o
histórico salvo, e treinados de novo a cada /search, /examples e /reset.
O histórico fica em instance/history.json. Os testes passam outro arquivo em
HISTORY_PATH.
"""

from dataclasses import asdict
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from prediction.contracts import Content
from prediction.model import NextWordModel
from prediction.semantic import MIN_SIMILARITY, SemanticSearch
from prediction.suggestions import suggest
from prediction.text import normalize, tokenize
from storage import HistoryStore, load_contents, load_seed_questions


class BadRequest(Exception):
    """Corpo inválido ou campo faltando."""


class Models:
    """Os dois modelos, sempre treinados com o mesmo histórico."""

    def __init__(self, contents: list[Content], questions: list[str]) -> None:
        self.contents = contents
        self.train(questions)

    def train(self, questions: list[str]) -> None:
        next_word = NextWordModel()
        next_word.fit(questions)
        semantic = SemanticSearch()
        semantic.fit(self.contents, questions)
        self.questions = list(questions)
        self.next_word = next_word
        self.semantic = semantic


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(HISTORY_PATH=Path(app.instance_path) / "history.json")
    app.config.update(config or {})

    store = HistoryStore(app.config["HISTORY_PATH"])
    models = Models(load_contents(), store.questions())

    def retrain() -> None:
        models.train(store.questions())

    def history_summary() -> dict:
        return {
            "total_questions": len(models.questions),
            "total_pairs": len(models.next_word.pair_counts()),
        }

    def read_text_field(name: str) -> str:
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not isinstance(body.get(name), str):
            raise BadRequest(f'O corpo precisa ser JSON com o campo de texto "{name}".')
        return body[name]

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
        return render_template(
            "index.html", history=history_summary(), min_similarity=MIN_SIMILARITY
        )

    @app.post("/predict")
    def predict():
        text = read_text_field("text")
        prediction = suggest(models.next_word, text, models.questions)
        return jsonify({**asdict(prediction), "history": history_summary()})

    @app.post("/search")
    def search():
        question = read_text_field("question")
        if not normalize(question):
            raise BadRequest("A pergunta está vazia.")

        # A busca usa o modelo de antes da pergunta. A pergunta só ensina os
        # modelos para as próximas buscas.
        outcome = models.semantic.search(question)
        store.add([question])
        retrain()

        words = tokenize(question)
        learned_pairs = [
            {"from_word": from_word, "to_word": to_word}
            for from_word, to_word in zip(words, words[1:])
        ]
        return jsonify(
            {**asdict(outcome), "learned_pairs": learned_pairs, "history": history_summary()}
        )

    @app.get("/history")
    def history():
        return jsonify(
            {
                **history_summary(),
                "questions": store.question_counts(),
                "pairs": [asdict(pair) for pair in models.next_word.pair_counts()],
            }
        )

    @app.post("/examples")
    def examples():
        store.add(load_seed_questions())
        retrain()
        return jsonify(history_summary())

    @app.post("/reset")
    def reset():
        store.clear()
        retrain()
        return jsonify(history_summary())

    return app
