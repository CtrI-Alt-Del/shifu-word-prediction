"""Tipos que passam entre o modelo, as sugestões e o servidor.

Estes tipos são um contrato do grupo. Mudar um campo afeta todas as pessoas,
então qualquer mudança precisa ser combinada antes. Os nomes dos campos são os
mesmos do JSON da API, descrito em documentation/architecture.md.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Candidate:
    """Uma palavra que pode vir depois da palavra atual."""

    word: str
    probability: float


@dataclass(frozen=True)
class Step:
    """Um passo da frase: a palavra escolhida depois de `from_word`."""

    from_word: str
    word: str
    probability: float


@dataclass(frozen=True)
class Suggestion:
    """Uma pergunta completa sugerida.

    `typed` é o que a pessoa digitou e `completion` é o trecho previsto. A
    pergunta inteira é `typed + completion`: `completion` começa com espaço
    quando inicia uma palavra nova e sem espaço quando completa uma palavra
    incompleta. `score` é a média geométrica das probabilidades dos passos.
    """

    typed: str
    completion: str
    score: float
    already_asked: bool
    steps: list[Step]


@dataclass(frozen=True)
class NextWord:
    """As candidatas do primeiro passo e quanto sobra para as outras palavras."""

    candidates: list[Candidate]
    others: float


@dataclass(frozen=True)
class Prediction:
    """Tudo o que a página precisa para mostrar a previsão."""

    context_word: str | None
    unknown_word: bool
    next_word: NextWord | None
    suggestions: list[Suggestion]


@dataclass(frozen=True)
class PairCount:
    """Quantas vezes `to_word` veio logo depois de `from_word` no histórico."""

    from_word: str
    to_word: str
    count: int


@dataclass(frozen=True)
class Content:
    """Um conteúdo de ajuda do Shifu, lido de data/content.json."""

    id: str
    title: str
    category: str
    text: str


@dataclass(frozen=True)
class SearchResult:
    """Um conteúdo encontrado pela busca semântica.

    `similarity` é o cosseno entre o vetor da pergunta e o do conteúdo.
    """

    content_id: str
    title: str
    category: str
    text: str
    similarity: float


@dataclass(frozen=True)
class QueryWord:
    """Uma palavra da pergunta como o word2vec a vê.

    `nearest` é a palavra mais parecida do vocabulário, sem contar ela mesma e
    as palavras comuns. `nearest` e `similarity` são None quando `known` é
    falso.
    """

    word: str
    known: bool
    nearest: str | None
    similarity: float | None


@dataclass(frozen=True)
class SearchOutcome:
    """O resultado da busca semântica para uma pergunta."""

    query_words: list[QueryWord]
    results: list[SearchResult]
