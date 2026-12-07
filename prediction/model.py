"""Modelo Naive Bayes que prevê a palavra seguinte.

Responsável: pessoa 3. As assinaturas abaixo são o contrato combinado pelo
grupo. A pessoa 3 escreve a implementação sem mudar nomes, parâmetros ou tipos.
O comportamento esperado está em documentation/architecture.md, seção Modelo.
"""

from prediction.contracts import Candidate, PairCount
from prediction.text import normalize, tokenize
from sklearn.naive_bayes import MultinomialNB
from sklearn.preprocessing import LabelEncoder, OneHotEncoder


class NextWordModel:
    def __init__(self) -> None:
        self._encoder: OneHotEncoder | None = None
        self._label_encoder: LabelEncoder | None = None
        self._classifier: MultinomialNB | None = None
        self._pair_frequencies: dict[tuple[str, str], int] = {}
        self._known_words: set[str] = set()
        self._word_frequencies: dict[str, int] = {}

    def fit(self, questions: list[str]) -> None:
        """Treina o modelo com os pares "palavra atual → palavra seguinte"."""
        pair_frequencies: dict[tuple[str, str], int] = {}
        word_frequencies: dict[str, int] = {}
        current_words: list[str] = []
        next_words: list[str] = []

        for question in questions:
            words = tokenize(question)
            for word in words:
                word_frequencies[word] = word_frequencies.get(word, 0) + 1
            for current_word, next_word in zip(words, words[1:]):
                pair = (current_word, next_word)
                pair_frequencies[pair] = pair_frequencies.get(pair, 0) + 1
                current_words.append(current_word)
                next_words.append(next_word)

        if not current_words:
            self._pair_frequencies = pair_frequencies
            self._known_words = {current for current, _ in pair_frequencies}
            self._word_frequencies = word_frequencies
            self._encoder = None
            self._label_encoder = None
            self._classifier = None
            return

        encoder = OneHotEncoder(handle_unknown="ignore")
        label_encoder = LabelEncoder()
        classifier = MultinomialNB()

        features = encoder.fit_transform([[word] for word in current_words])
        labels = label_encoder.fit_transform(next_words)
        classifier.fit(features, labels)

        self._pair_frequencies = pair_frequencies
        self._known_words = {current for current, _ in pair_frequencies}
        self._word_frequencies = word_frequencies
        self._encoder = encoder
        self._label_encoder = label_encoder
        self._classifier = classifier

    def predict(self, word: str, k: int = 3, prefix: str = "") -> list[Candidate]:
        """Devolve até `k` palavras que já vieram depois de `word`.

        A lista vem da mais provável para a menos provável. No empate, vem
        antes a palavra mais frequente no histórico e, depois, a primeira em
        ordem alfabética. Com `prefix`, só
        entram as palavras que começam com ele. Devolve uma lista vazia, sem
        erro, se `knows(word)` é falso ou se o modelo não foi treinado.
        """
        if not self.is_trained or not self.knows(word) or k <= 0:
            return []

        normalized_word = normalize(word)
        if not normalized_word or len(tokenize(normalized_word)) != 1:
            return []

        normalized_prefix = normalize(prefix)
        probabilities = self._classifier.predict_proba(
            self._encoder.transform([[normalized_word]])
        )[0]
        possible_next_words = {
            next_word
            for current_word, next_word in self._pair_frequencies
            if current_word == normalized_word and next_word.startswith(normalized_prefix)
        }

        candidates = [
            Candidate(word=str(next_word), probability=float(probabilities[class_index]))
            for class_index, next_word in enumerate(self._label_encoder.classes_)
            if next_word in possible_next_words
        ]
        candidates.sort(
            key=lambda candidate: (
                -candidate.probability,
                -self.frequency(candidate.word),
                candidate.word,
            )
        )
        return candidates[:k]

    def knows(self, word: str) -> bool:
        """Diz se `word` já veio antes de outra palavra no histórico."""
        normalized_word = normalize(word)
        if not normalized_word or len(tokenize(normalized_word)) != 1:
            return False
        return normalized_word in self._known_words

    def frequency(self, word: str) -> int:
        """Diz quantas vezes `word` aparece nas perguntas do histórico."""
        return self._word_frequencies.get(normalize(word), 0)

    def pair_counts(self) -> list[PairCount]:
        """Devolve os pares do mais frequente para o menos frequente."""
        pairs = [
            PairCount(from_word=from_word, to_word=to_word, count=count)
            for (from_word, to_word), count in self._pair_frequencies.items()
        ]
        return sorted(pairs, key=lambda pair: (-pair.count, pair.from_word, pair.to_word))

    @property
    def is_trained(self) -> bool:
        """Diz se o modelo tem pelo menos um par para prever."""
        return self._classifier is not None
