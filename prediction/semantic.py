"""Busca semântica com word2vec.

Responsável: pessoa 2. As assinaturas abaixo são o contrato combinado pelo
grupo. O comportamento esperado está em documentation/architecture.md, seção
Busca semântica, e em documentation/prd.md, seção Busca semântica com word2vec.
"""

from prediction.contracts import Content, SearchOutcome


class SemanticSearch:
    def fit(self, contents: list[Content], questions: list[str]) -> None:
        """Treina o word2vec com os conteúdos e as perguntas do histórico."""
        raise NotImplementedError

    def search(self, query: str, k: int = 3, min_similarity: float = 0.3) -> SearchOutcome:
        """Devolve até `k` conteúdos parecidos com a pergunta.

        Os resultados vêm do mais parecido para o menos parecido, e todos têm
        semelhança de pelo menos `min_similarity`. `query_words` traz as
        palavras da pergunta depois de `content_words`, na ordem da pergunta.
        """
        raise NotImplementedError

    def knows(self, word: str) -> bool:
        """Diz se o word2vec viu `word` no treino."""
        raise NotImplementedError

    @property
    def is_trained(self) -> bool:
        """Diz se o word2vec já foi treinado."""
        raise NotImplementedError
