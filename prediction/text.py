"""Como o texto é lido.

O modelo, as sugestões e o servidor usam estas funções para tratar as palavras
do mesmo jeito.
"""

import re
import unicodedata

_PUNCTUATION = re.compile(r"[^\w\s]|_")
_SPACES = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Deixa o texto em minúsculas, sem pontuação e com espaços simples.

    Os acentos ficam, porque "é" e "e" são palavras diferentes. A pontuação
    vira espaço, então "xp?" vira "xp".
    """
    text = unicodedata.normalize("NFC", text).lower()
    text = _PUNCTUATION.sub(" ", text)
    return _SPACES.sub(" ", text).strip()


def tokenize(text: str) -> list[str]:
    """Normaliza o texto e divide em palavras."""
    normalized = normalize(text)
    return normalized.split(" ") if normalized else []


def split_input(text: str) -> tuple[list[str], str]:
    """Separa o que a pessoa digitou em palavras completas e palavra incompleta.

    A última palavra está incompleta quando o texto termina numa letra ou num
    número. Se termina com espaço ou pontuação, todas as palavras estão
    completas e a incompleta é "".

    >>> split_input("como iniciar u")
    (['como', 'iniciar'], 'u')
    >>> split_input("como iniciar ")
    (['como', 'iniciar'], '')
    """
    words = tokenize(text)
    if not words or not _ends_inside_word(text):
        return words, ""
    return words[:-1], words[-1]


STOPWORDS = frozenset(
    """
    a à ao aos as às até com como da das de do dos e é em entre essa esse
    esta este eu isso isto já la lá lhe mais mas me meu meus minha minhas na
    nas não nem no nos nós num numa o os ou para pela pelas pelo pelos por
    qual quando que quem se sem ser seu seus sua suas também te tem ter teu
    tua um uma umas uns você vocês
    """.split()
)


def content_words(words: list[str]) -> list[str]:
    """Tira as palavras comuns, como "como", "o" e "uma".

    Só a busca semântica usa esta função. As palavras comuns aparecem em quase
    todos os textos e deixariam todas as perguntas parecidas. A previsão de
    palavras precisa delas, porque elas fazem parte das perguntas.
    """
    return [word for word in words if word not in STOPWORDS]


def _ends_inside_word(text: str) -> bool:
    last = unicodedata.normalize("NFC", text)[-1:]
    return bool(last) and last.isalnum()
