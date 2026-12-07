"""Testes da busca semântica. Responsável: pessoa 2.

Os conteúdos abaixo são provisórios, só para os testes. Os testes conferem as
regras da busca, e não os números exatos de semelhança.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from prediction.contracts import Content
from prediction.semantic import SemanticSearch
from tests.fixtures.generate import SENDS

CONTENTS = [
    Content(
        "codigo",
        "Atividade de código",
        "Atividades",
        "Na atividade de código você resolve uma tarefa de programação. "
        "Escreva o código no editor e rode os testes. "
        "Se o código falhar, o teste mostra o erro. "
        "A programação é treinada com uma tarefa por vez.",
    ),
    Content(
        "xp",
        "O que é XP",
        "XP",
        "O XP são os pontos de experiência do Shifu. "
        "Cada atividade concluída dá XP ao estudante. "
        "O XP total aparece no perfil. "
        "Uma atividade difícil dá mais XP.",
    ),
    Content(
        "mentor",
        "O que é o Mentor",
        "Mentor",
        "O Mentor é o assistente que ajuda o estudante. "
        "Pergunte ao Mentor quando tiver dúvida. "
        "O Mentor explica o assunto com exemplos. "
        "O assistente dá dicas, mas não entrega a resposta.",
    ),
]

QUESTIONS = ["como ganhar xp", "como falar com o mentor"]


@pytest.fixture(scope="module")
def search() -> SemanticSearch:
    semantic = SemanticSearch()
    semantic.fit(CONTENTS, QUESTIONS)
    return semantic


def test_not_trained_before_fit():
    semantic = SemanticSearch()
    assert not semantic.is_trained
    assert not semantic.knows("código")


def test_search_before_fit_finds_nothing():
    outcome = SemanticSearch().search("tarefa de programação")
    assert outcome.results == []
    assert [word.word for word in outcome.query_words] == ["tarefa", "programação"]
    assert not any(word.known for word in outcome.query_words)


def test_fit_with_no_text_stays_untrained():
    semantic = SemanticSearch()
    semantic.fit([], [])
    assert not semantic.is_trained


def test_fit_trains_and_knows_words(search):
    assert search.is_trained
    assert search.knows("código")
    assert search.knows("mentor")
    assert not search.knows("bicicleta")


def test_questions_enter_the_vocabulary():
    semantic = SemanticSearch()
    semantic.fit(CONTENTS, ["como ganhar medalha"])
    assert semantic.knows("medalha")


def test_search_works_with_empty_history():
    semantic = SemanticSearch()
    semantic.fit(CONTENTS, [])
    outcome = semantic.search("escrever código")
    assert outcome.results[0].content_id == "codigo"


def test_search_finds_the_matching_content(search):
    outcome = search.search("tarefa de programação")
    assert outcome.results[0].content_id == "codigo"
    outcome = search.search("pontos de experiência")
    assert outcome.results[0].content_id == "xp"


def test_results_follow_the_contract(search):
    result = search.search("código", k=3, min_similarity=-1).results[0]
    assert result.content_id == "codigo"
    assert result.title == "Atividade de código"
    assert result.category == "Atividades"
    assert result.text == CONTENTS[0].text


def test_results_are_sorted_and_above_the_minimum(search):
    outcome = search.search("assistente ajuda código", k=3, min_similarity=0.2)
    similarities = [result.similarity for result in outcome.results]
    assert similarities == sorted(similarities, reverse=True)
    assert all(similarity >= 0.2 for similarity in similarities)


def test_k_limits_the_results(search):
    outcome = search.search("código xp mentor", k=2, min_similarity=-1)
    assert len(outcome.results) == 2
    assert len(search.search("código", k=1, min_similarity=-1).results) == 1


def test_min_similarity_filters_results(search):
    everything = search.search("código", k=10, min_similarity=-1).results
    assert len(everything) == len(CONTENTS)
    assert search.search("código", k=10, min_similarity=1.01).results == []


def test_query_words_drop_common_words_and_keep_order(search):
    words = search.search("como ganhar xp com o mentor").query_words
    assert [word.word for word in words] == ["ganhar", "xp", "mentor"]


def test_known_query_word_has_nearest_word(search):
    word = search.search("código").query_words[0]
    assert word.known
    assert word.nearest is not None and word.nearest != "código"
    assert word.nearest not in {"o", "de", "a", "com", "que", "uma"}
    assert -1 <= word.similarity <= 1


def test_unknown_query_word_has_no_nearest_word(search):
    word = search.search("bicicleta").query_words[0]
    assert not word.known
    assert word.nearest is None
    assert word.similarity is None


def test_question_with_only_unknown_words_finds_nothing(search):
    outcome = search.search("receita de bolo")
    assert outcome.results == []
    assert not any(word.known for word in outcome.query_words)


def test_empty_query(search):
    outcome = search.search("")
    assert outcome.query_words == []
    assert outcome.results == []


def test_similarities_have_two_decimal_places(search):
    outcome = search.search("tarefa de programação", k=10, min_similarity=-1)
    similarities = [result.similarity for result in outcome.results]
    similarities += [word.similarity for word in outcome.query_words]
    assert similarities
    assert all(similarity == round(similarity, 2) for similarity in similarities)


# Treina num processo novo e devolve a busca em JSON. O hash do Python muda
# com o PYTHONHASHSEED, então dois processos só concordam se o treino não
# depende dele: nem o gensim, nem a ordem de um set no nosso código.
TRAIN_IN_SUBPROCESS = """
import dataclasses, json, sys
from prediction.semantic import SemanticSearch
from tests.test_semantic import CONTENTS, QUESTIONS
semantic = SemanticSearch()
semantic.fit(CONTENTS, QUESTIONS)
queries = ["tarefa de programação", "pontos de experiência", "assistente"]
outcomes = [semantic.search(query, k=10, min_similarity=-1) for query in queries]
json.dump([dataclasses.asdict(outcome) for outcome in outcomes], sys.stdout)
"""


def test_repeated_question_trains_like_a_single_send():
    question = "como pedir dica ao assistente"
    once = SemanticSearch()
    once.fit(CONTENTS, [question])
    repeated = SemanticSearch()
    repeated.fit(CONTENTS, [question] * 13 + ["Como pedir dica ao assistente?"])

    assert repeated.search(question) == once.search(question)


def test_training_is_deterministic_across_processes():
    root = Path(__file__).parent.parent
    outputs = []
    for hash_seed in ["1", "2", "3"]:
        env = {**os.environ, "PYTHONHASHSEED": hash_seed}
        process = subprocess.run(
            [sys.executable, "-c", TRAIN_IN_SUBPROCESS],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        outputs.append(process.stdout)
    assert outputs[0] == outputs[1] == outputs[2]


def test_real_contents_answer_the_demo_question():
    path = Path(__file__).parent.parent / "data" / "content.json"
    contents = [Content(**item) for item in json.loads(path.read_text("utf-8"))]
    assert len(contents) >= 18
    semantic = SemanticSearch()
    semantic.fit(contents, [])
    outcome = semantic.search("como começo uma tarefa de programação")
    assert outcome.results[0].content_id == "atividade-de-codigo"
    assert all(word.known for word in outcome.query_words)
    assert semantic.search("receita de bolo").results == []


def test_demo_state_finds_the_code_activity():
    # Estado do passo 6 do roteiro: os 3 envios do passo 2 e o histórico de
    # exemplo de tests/fixtures/generate.py, com cada pergunta repetida
    # quantas vezes foi enviada.
    path = Path(__file__).parent.parent / "data" / "content.json"
    contents = [Content(**item) for item in json.loads(path.read_text("utf-8"))]
    questions = ["como iniciar uma atividade da habilidade"] * 3
    questions += [question for question, times, _ in reversed(SENDS) for _ in range(times)]
    semantic = SemanticSearch()
    semantic.fit(contents, questions)
    outcome = semantic.search("como começo uma tarefa de programação")
    assert outcome.results[0].content_id == "atividade-de-codigo"
    nearest = {word.word: word.nearest for word in outcome.query_words}
    assert nearest["programação"] == "código"
