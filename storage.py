"""Leitura e gravação do histórico e dos conteúdos.

Responsável: pessoa 1. É o único arquivo que lê e grava arquivos. Os formatos
de instance/history.json, data/content.json e data/seed_history.json estão em
documentation/architecture.md, seção Armazenamento.
"""

import json
from datetime import datetime
from pathlib import Path

from prediction.contracts import Content
from prediction.text import normalize

DATA = Path(__file__).parent / "data"


def load_contents(path: Path = DATA / "content.json") -> list[Content]:
    """Lê os conteúdos de ajuda."""
    with open(path, encoding="utf-8") as file:
        return [Content(**item) for item in json.load(file)]


def load_seed_questions(path: Path = DATA / "seed_history.json") -> list[str]:
    """Lê as perguntas de exemplo."""
    with open(path, encoding="utf-8") as file:
        return list(json.load(file))


class HistoryStore:
    """Cada envio salvo em um arquivo JSON, inclusive as repetições."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def questions(self) -> list[str]:
        """Todos os envios, do mais antigo para o mais recente."""
        return [entry["text"] for entry in self._entries()]

    def add(self, questions: list[str]) -> None:
        """Salva os envios com o horário atual e o fuso horário local."""
        sent_at = datetime.now().astimezone().isoformat(timespec="seconds")
        new_entries = [{"text": " ".join(text.split()), "sent_at": sent_at} for text in questions]
        self._write(self._entries() + new_entries)

    def clear(self) -> None:
        self._write([])

    def question_counts(self) -> list[dict]:
        """Junta os envios da mesma pergunta, do envio mais recente para o mais antigo.

        Duas perguntas são a mesma quando ficam iguais depois de `normalize`, e
        a lista mostra esse texto normalizado, que é o que os modelos leem.
        """
        grouped: dict[str, dict] = {}
        for entry in self._entries():
            text = normalize(entry["text"])
            # Tirar e pôr de novo deixa a pergunta enviada por último no fim.
            question = grouped.pop(text, {"text": text, "count": 0})
            question["count"] += 1
            question["last_sent_at"] = entry["sent_at"]
            grouped[text] = question
        return list(reversed(grouped.values()))

    def _entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        with open(self.path, encoding="utf-8") as file:
            return json.load(file)["questions"]

    def _write(self, entries: list[dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Grava num arquivo ao lado e troca de uma vez, para não deixar o
        # histórico pela metade se o servidor parar no meio.
        temporary = self.path.with_suffix(".tmp")
        with open(temporary, "w", encoding="utf-8") as file:
            json.dump({"questions": entries}, file, ensure_ascii=False, indent=2)
        temporary.replace(self.path)
