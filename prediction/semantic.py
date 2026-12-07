"""Busca semântica com word2vec.

Responsável: pessoa 2. As assinaturas abaixo são o contrato combinado pelo
grupo. O comportamento esperado está em documentation/architecture.md, seção
Busca semântica, e em documentation/prd.md, seção Busca semântica com word2vec.
"""

import re
import zlib

import numpy as np
from gensim.models import Word2Vec

from prediction.contracts import Content, QueryWord, SearchOutcome, SearchResult
from prediction.text import STOPWORDS, content_words, tokenize

_SENTENCE_END = re.compile(r"[.!?]+")

# Semelhança mínima para um conteúdo aparecer na busca. A página lê este valor
# do servidor para mostrar o mesmo número na mensagem sem resultados.
MIN_SIMILARITY = 0.3


def _stable_hash(word: str) -> int:
    # O hash padrão do Python muda a cada execução. O gensim 4 já sorteia os
    # vetores iniciais só com a `seed`, mas o plano pede um `hashfxn` fixo
    # para o treino não depender do hash em nenhuma versão. O crc32 dá
    # sempre o mesmo número para a mesma palavra.
    return zlib.crc32(word.encode("utf-8"))


def _sentences(text: str) -> list[list[str]]:
    sentences = (tokenize(part) for part in _SENTENCE_END.split(text))
    return [words for words in sentences if words]


def _mean_vector(model: Word2Vec, words: list[str]) -> np.ndarray | None:
    known = [word for word in content_words(words) if word in model.wv]
    if not known:
        return None
    # Com poucos textos, todos os vetores têm uma parte em comum, e todas as
    # médias ficariam parecidas. Tirar o vetor médio do vocabulário deixa só
    # o que diferencia cada palavra.
    center = model.wv.vectors.mean(axis=0)
    return np.mean([model.wv[word] - center for word in known], axis=0)


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    norm = np.linalg.norm(a) * np.linalg.norm(b)
    return float(np.dot(a, b) / norm) if norm else 0.0


class SemanticSearch:
    def __init__(self) -> None:
        self._model: Word2Vec | None = None
        self._contents: list[Content] = []
        self._vectors: list[np.ndarray | None] = []

    def fit(self, contents: list[Content], questions: list[str]) -> None:
        """Treina o word2vec com os conteúdos e as perguntas do histórico.

        Cada pergunta entra no treino uma vez só, mesmo que tenha sido enviada
        várias vezes. Com tão poucos textos, uma pergunta repetida puxaria as
        suas palavras umas para as outras e as afastaria dos conteúdos.
        """
        sentences: list[list[str]] = []
        for content in contents:
            sentences.append(tokenize(content.title))
            sentences.extend(_sentences(content.text))
        unique_questions = dict.fromkeys(tuple(tokenize(question)) for question in questions)
        sentences.extend(list(words) for words in unique_questions)
        sentences = [words for words in sentences if words]

        if not sentences:
            self._model = None
            self._contents = []
            self._vectors = []
            return

        model = Word2Vec(
            sentences,
            vector_size=50,
            window=3,
            min_count=1,
            sg=1,
            epochs=100,
            seed=42,
            workers=1,
            hashfxn=_stable_hash,
        )
        self._model = model
        self._contents = list(contents)
        self._vectors = [
            _mean_vector(model, tokenize(content.title + " " + content.text))
            for content in contents
        ]

    def search(
        self, query: str, k: int = 3, min_similarity: float = MIN_SIMILARITY
    ) -> SearchOutcome:
        """Devolve até `k` conteúdos parecidos com a pergunta.

        Os resultados vêm do mais parecido para o menos parecido, e todos têm
        semelhança de pelo menos `min_similarity`. `query_words` traz as
        palavras da pergunta depois de `content_words`, na ordem da pergunta.
        """
        words = content_words(tokenize(query))
        if self._model is None:
            return SearchOutcome(
                query_words=[QueryWord(word, False, None, None) for word in words],
                results=[],
            )

        query_words = [self._query_word(word) for word in words]

        found: list[tuple[float, Content]] = []
        query_vector = _mean_vector(self._model, words)
        if query_vector is not None:
            for content, vector in zip(self._contents, self._vectors):
                if vector is None:
                    continue
                similarity = _cosine(query_vector, vector)
                if similarity >= min_similarity:
                    found.append((similarity, content))
            # Filtra e ordena com o valor exato. Só a resposta é arredondada.
            found.sort(key=lambda item: item[0], reverse=True)

        results = [
            SearchResult(
                content_id=content.id,
                title=content.title,
                category=content.category,
                text=content.text,
                similarity=round(similarity, 2),
            )
            for similarity, content in found[:k]
        ]
        return SearchOutcome(query_words=query_words, results=results)

    def knows(self, word: str) -> bool:
        """Diz se o word2vec viu `word` no treino."""
        return self._model is not None and word in self._model.wv

    @property
    def is_trained(self) -> bool:
        """Diz se o word2vec já foi treinado."""
        return self._model is not None

    def _query_word(self, word: str) -> QueryWord:
        if not self.knows(word):
            return QueryWord(word, False, None, None)
        # Usa os vetores sem a parte em comum, como na busca. Sem isso, quase
        # todas as palavras teriam semelhança perto de 0,95.
        wv = self._model.wv
        centered = wv.vectors - wv.vectors.mean(axis=0)
        centered /= np.linalg.norm(centered, axis=1, keepdims=True)
        similarities = centered @ centered[wv.key_to_index[word]]
        for index in np.argsort(-similarities):
            other = wv.index_to_key[index]
            if other != word and other not in STOPWORDS:
                return QueryWord(word, True, other, round(float(similarities[index]), 2))
        return QueryWord(word, True, None, None)
