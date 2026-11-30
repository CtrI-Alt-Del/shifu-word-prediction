"""Modelo Naive Bayes que prevê a palavra seguinte.

Responsável: pessoa 2. As assinaturas abaixo são o contrato combinado pelo
grupo. A pessoa 2 escreve a implementação sem mudar nomes, parâmetros ou tipos.
O comportamento esperado está em documentation/architecture.md, seção Modelo.
"""

from prediction.contracts import Candidate, PairCount


class NextWordModel:
    def fit(self, questions: list[str]) -> None:
        """Treina o modelo com os pares "palavra atual → palavra seguinte"."""
        raise NotImplementedError

    def predict(self, word: str, k: int = 3, prefix: str = "") -> list[Candidate]:
        """Devolve até `k` palavras que já vieram depois de `word`.

        A lista vem da mais provável para a menos provável. Com `prefix`, só
        entram as palavras que começam com ele. Devolve uma lista vazia, sem
        erro, se `knows(word)` é falso ou se o modelo não foi treinado.
        """
        raise NotImplementedError

    def knows(self, word: str) -> bool:
        """Diz se `word` já veio antes de outra palavra no histórico."""
        raise NotImplementedError

    def pair_counts(self) -> list[PairCount]:
        """Devolve os pares do mais frequente para o menos frequente."""
        raise NotImplementedError

    @property
    def is_trained(self) -> bool:
        """Diz se o modelo tem pelo menos um par para prever."""
        raise NotImplementedError
