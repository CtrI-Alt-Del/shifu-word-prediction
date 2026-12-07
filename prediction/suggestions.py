"""Montagem das perguntas completas com busca em feixe.

Responsável: pessoa 3. A assinatura abaixo é o contrato combinado pelo grupo.
A pessoa 3 escreve a implementação sem mudar nomes, parâmetros ou tipos. O
comportamento esperado está em documentation/architecture.md, seção Sugestões,
e em documentation/prd.md, seção Geração das sugestões.
"""

from prediction.contracts import NextWord, Prediction, Step, Suggestion
from prediction.model import NextWordModel
from prediction.text import normalize, split_input


def _sentence(typed: str, completion: str) -> str:
    return typed + completion


def _normalized(product: float, words: list[str]) -> float:
    """Dá a nota da frase: a média geométrica das probabilidades dos passos.

    A multiplicação pura favorece frases curtas, porque cada palavra a mais
    multiplica por mais um número menor que 1. Tirar a raiz pelo número de
    passos compara frases de tamanhos diferentes de forma justa.
    """
    return product ** (1 / len(words))


def _ranking(model: NextWordModel):
    """Ordena as frases pela nota, da maior para a menor.

    No empate, vem antes a frase cujas palavras são mais frequentes no
    histórico, comparando da primeira palavra para a última. Se ainda houver
    empate, vale a ordem alfabética.
    """

    def key(item: tuple[list[str], list[Step], float]):
        words, _, product = item
        return (
            -_normalized(product, words),
            [-model.frequency(word) for word in words],
            words,
        )

    return key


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
    normalized_text = normalize(text)
    if not normalized_text:
        return Prediction(
            context_word=None,
            unknown_word=False,
            next_word=None,
            suggestions=[],
        )

    complete_words, partial_word = split_input(text)
    if not complete_words:
        return Prediction(
            context_word=None,
            unknown_word=False,
            next_word=None,
            suggestions=[],
        )

    beam_width = max(0, beam_width)
    candidates_per_step = max(0, candidates_per_step)
    max_words = max(0, max_words)

    context_word = complete_words[-1]
    typed = text.rstrip()
    if not model.is_trained:
        return Prediction(context_word, False, None, [])
    if not model.knows(context_word):
        return Prediction(context_word, True, None, [])

    first_candidates = model.predict(
        context_word,
        k=candidates_per_step,
        prefix=partial_word,
    )
    if not first_candidates:
        return Prediction(context_word, False, None, [])

    others = max(
        0.0, 1.0 - sum(candidate.probability for candidate in first_candidates)
    )
    next_word = NextWord(candidates=first_candidates, others=others)
    if beam_width == 0 or max_words == 0:
        return Prediction(context_word, False, next_word, [])

    already_present = set(complete_words)
    beam: list[tuple[list[str], list[Step], float]] = []
    finished: list[tuple[list[str], list[Step], float]] = []

    for candidate in first_candidates:
        if candidate.word in already_present:
            continue
        step = Step(context_word, candidate.word, candidate.probability)
        beam.append(([candidate.word], [step], candidate.probability))

    if not beam:
        return Prediction(context_word, False, next_word, [])

    rank = _ranking(model)
    beam.sort(key=rank)
    beam = beam[:beam_width]

    for _ in range(max_words):
        next_beam: list[tuple[list[str], list[Step], float]] = []
        for words, steps, score in beam:
            current_word = words[-1]
            used_words = already_present.union(words)
            if len(words) >= max_words:
                finished.append((words, steps, score))
                continue

            candidates = model.predict(current_word, k=candidates_per_step)
            if not candidates:
                finished.append((words, steps, score))
                continue

            extensions = [
                candidate
                for candidate in candidates
                if candidate.word not in used_words
            ]
            if not extensions:
                finished.append((words, steps, score))

            for candidate in extensions:
                next_words = [*words, candidate.word]
                next_steps = [
                    *steps,
                    Step(current_word, candidate.word, candidate.probability),
                ]
                next_beam.append(
                    (next_words, next_steps, score * candidate.probability)
                )

        next_beam.sort(key=rank)
        beam = next_beam[:beam_width]
        if not beam:
            break

    finished.extend(beam)
    finished.sort(key=rank)

    suggestions: list[Suggestion] = []
    seen_completions: set[tuple[str, ...]] = set()
    normalized_history = {normalize(question) for question in history}
    for words, steps, product in finished:
        completion_key = tuple(words)
        if completion_key in seen_completions:
            continue
        seen_completions.add(completion_key)

        partial_already_complete = bool(partial_word and words[0] == partial_word)
        if partial_word and not partial_already_complete:
            first_remainder = words[0][len(partial_word) :]
            completion_parts = [first_remainder, *words[1:]]
            completion = " ".join(part for part in completion_parts if part)
        else:
            completion_words = words[1:] if partial_already_complete else words
            completion = " ".join(completion_words)
            if completion:
                completion = f" {completion}"

        full_sentence = _sentence(typed, completion)
        suggestions.append(
            Suggestion(
                typed=typed,
                completion=completion,
                score=_normalized(product, words),
                already_asked=normalize(full_sentence) in normalized_history,
                steps=steps,
            )
        )
        if len(suggestions) == beam_width:
            break

    return Prediction(context_word, False, next_word, suggestions)
