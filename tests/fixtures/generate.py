"""Gera os exemplos de resposta desta pasta.

Responsável: pessoa 1. Os três exemplos descrevem o mesmo histórico, então os
totais e as contagens de pares são calculados aqui, e não escritos à mão. Para
mudar um exemplo, mude este arquivo e rode, na raiz do projeto:

    python -m tests.fixtures.generate
"""

import json
import math
from collections import Counter
from pathlib import Path

from prediction.text import tokenize

HERE = Path(__file__).parent

# Perguntas do histórico de exemplo, da enviada mais recentemente para a mais
# antiga, com quantas vezes cada uma foi enviada e quando foi a última vez.
SENDS = [
    ("como iniciar uma atividade da habilidade", 3, "2026-11-29T19:42:00-03:00"),
    ("como iniciar o diagnóstico", 2, "2026-11-29T19:31:00-03:00"),
    ("como ver meu progresso", 2, "2026-11-29T19:18:00-03:00"),
    ("o que é o mentor", 2, "2026-11-29T18:57:00-03:00"),
    ("como iniciar uma atividade de código", 2, "2026-11-29T18:40:00-03:00"),
    ("como ganhar xp", 2, "2026-11-29T18:22:00-03:00"),
    ("como criar um objetivo", 2, "2026-11-29T18:05:00-03:00"),
    ("como iniciar a avaliação", 1, "2026-11-29T17:49:00-03:00"),
    ("como adicionar uma habilidade", 1, "2026-11-29T17:30:00-03:00"),
    ("como falar com o mentor", 1, "2026-11-29T17:12:00-03:00"),
]

# Pergunta enviada no exemplo de /search.
SEARCHED = "como começo uma tarefa de programação"

RESULTS = [
    {
        "content_id": "atividade-de-codigo",
        "title": "Atividade de código",
        "category": "Atividades",
        "text": (
            "Na atividade de código você resolve uma tarefa de programação no editor "
            "do Shifu. Escreva o código, rode os testes e envie a solução quando todos "
            "passarem. Se o código falhar, o Shifu mostra qual teste não passou."
        ),
        "similarity": 0.81,
    },
    {
        "content_id": "iniciar-atividade",
        "title": "Como iniciar uma atividade da habilidade",
        "category": "Atividades",
        "text": (
            "Abra o Objetivo, escolha a Habilidade e toque em Continuar. O Shifu mostra "
            "a próxima atividade da Competência em foco. Cada atividade pode ser de "
            "escolha única ou de código."
        ),
        "similarity": 0.64,
    },
    {
        "content_id": "diagnostico",
        "title": "Diagnóstico da habilidade",
        "category": "Diagnóstico",
        "text": (
            "O diagnóstico é uma série curta de atividades que mede o que você já sabe "
            "da habilidade. Com o resultado, o Shifu decide por qual Competência começar."
        ),
        "similarity": 0.41,
    },
]

QUERY_WORDS = [
    {"word": "começo", "known": True, "nearest": "iniciar", "similarity": 0.58},
    {"word": "tarefa", "known": True, "nearest": "atividade", "similarity": 0.71},
    {"word": "programação", "known": True, "nearest": "código", "similarity": 0.76},
]


def word_pairs(text: str) -> list[tuple[str, str]]:
    words = tokenize(text)
    return list(zip(words, words[1:]))


def pair_counts(sends) -> list[tuple[tuple[str, str], int]]:
    counts = Counter()
    for text, times, *_ in sends:
        for pair in word_pairs(text):
            counts[pair] += times
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


def summary(sends) -> dict:
    return {
        "total_questions": sum(times for _, times, *_ in sends),
        "total_pairs": len(pair_counts(sends)),
    }


def step(from_word: str, word: str, probability: float) -> dict:
    return {"from_word": from_word, "word": word, "probability": probability}


def suggestion(completion: str, steps: list[dict]) -> dict:
    product = math.prod(item["probability"] for item in steps)
    score = product ** (1 / len(steps))
    return {
        "typed": "como iniciar",
        "completion": f" {completion}" if completion else completion,
        "score": round(score, 4),
        "already_asked": True,
        "steps": steps,
    }


def history() -> dict:
    return {
        **summary(SENDS),
        "questions": [
            {"text": text, "count": times, "last_sent_at": sent_at}
            for text, times, sent_at in SENDS
        ],
        "pairs": [
            {"from_word": a, "to_word": b, "count": count}
            for (a, b), count in pair_counts(SENDS)
        ],
    }


def predict() -> dict:
    return {
        "context_word": "iniciar",
        "unknown_word": False,
        "next_word": {
            "candidates": [
                {"word": "uma", "probability": 0.42},
                {"word": "o", "probability": 0.15},
                {"word": "a", "probability": 0.10},
            ],
            "others": 0.33,
        },
        "suggestions": [
            suggestion(
                "uma atividade da habilidade",
                [
                    step("iniciar", "uma", 0.42),
                    step("uma", "atividade", 0.38),
                    step("atividade", "da", 0.61),
                    step("da", "habilidade", 0.87),
                ],
            ),
            suggestion(
                "uma atividade de código",
                [
                    step("iniciar", "uma", 0.42),
                    step("uma", "atividade", 0.38),
                    step("atividade", "de", 0.34),
                    step("de", "código", 0.90),
                ],
            ),
            suggestion("o diagnóstico", [step("iniciar", "o", 0.15), step("o", "diagnóstico", 0.32)]),
            suggestion("a avaliação", [step("iniciar", "a", 0.10), step("a", "avaliação", 0.45)]),
        ],
        "history": summary(SENDS),
    }


def search() -> dict:
    return {
        "results": RESULTS,
        "query_words": QUERY_WORDS,
        "learned_pairs": [{"from_word": a, "to_word": b} for a, b in word_pairs(SEARCHED)],
        "history": summary([(SEARCHED, 1)] + SENDS),
    }


def write(name: str, data: dict) -> None:
    with open(HERE / f"{name}.json", "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")


if __name__ == "__main__":
    write("history", history())
    write("predict", predict())
    write("search", search())
