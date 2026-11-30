"""Montagem das perguntas completas com busca em feixe.

Responsável: pessoa 3. A assinatura abaixo é o contrato combinado pelo grupo.
A pessoa 3 escreve a implementação sem mudar nomes, parâmetros ou tipos. O
comportamento esperado está em documentation/architecture.md, seção Sugestões,
e em documentation/prd.md, seção Geração das sugestões.
"""

from prediction.contracts import Prediction
from prediction.model import NextWordModel


def suggest(
    model: NextWordModel,
    text: str,
    history: list[str],
    beam_width: int = 4,
    candidates_per_step: int = 3,
    max_words: int = 8,
) -> Prediction:
    """Monta as sugestões para o texto digitado.

    Com texto vazio, devolve uma `Prediction` sem sugestões.
    """
    raise NotImplementedError
