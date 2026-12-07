/*
 * Painel "Por dentro do modelo".
 *
 * Responsável: pessoa 5. Use window.shifuApi para chamar o servidor e
 * window.shifuEvents com window.shifuEmit para conversar com os outros scripts.
 *
 * Durante a digitação, o painel mostra a disputa do primeiro passo, os passos
 * da sugestão em destaque e a nota da frase. Depois do envio, mostra as
 * palavras da pergunta no word2vec e os pares que o Naive Bayes aprendeu.
 *
 * Escuta prediction:updated, com a resposta de /predict, e question:sent, com
 * a resposta de /search. Volta ao estado vazio com history:reset e
 * examples:loaded.
 */
(function () {
  "use strict";

  const events = window.shifuEvents;
  const body = document.getElementById("inspector-body");
  if (!events || !body) return;

  const TEXT = {
    empty:
      "As probabilidades de cada palavra aparecem aqui quando houver sugestões para o que você digitar.",
    unknownWord:
      "O modelo nunca viu essa palavra seguida de outra. Por isso não há probabilidades para mostrar.",
    steps:
      "Cada passo usa só a palavra anterior. A nota da frase é a média geométrica das probabilidades dos passos, para não favorecer frases curtas.",
    search:
      "A pergunta vira a média dos vetores das suas palavras, sem as palavras comuns. Cada conteúdo é comparado com ela pelo cosseno. Os pares novos vão para o Naive Bayes.",
    searchUnknown:
      "Nenhuma palavra da pergunta tem vetor no word2vec, então não há com o que comparar. Depois de aparecer em algumas perguntas, essas palavras passam a ter vetor.",
    searchCommonOnly:
      "A pergunta só tem palavras comuns, que a busca deixa de fora. Por isso não há com o que comparar. Os pares novos vão para o Naive Bayes.",
  };

  const twoDecimals = new Intl.NumberFormat("pt-BR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  const twoDigits = new Intl.NumberFormat("pt-BR", { maximumSignificantDigits: 2 });

  /* Probabilidade ou semelhança, como "0,42". */
  function decimal(value) {
    return twoDecimals.format(Number(value) || 0);
  }

  /* Nota da frase, que fica pequena depressa: 0,0847 vira "0,085". */
  function score(value) {
    return twoDigits.format(Number(value) || 0);
  }

  function arrow(from, to) {
    return `${from} → ${to}`;
  }

  /*
   * Cria um elemento. O texto entra sempre como texto, nunca como HTML,
   * porque as palavras vêm do que a pessoa digitou.
   */
  function h(tag, attributes, children) {
    const element = document.createElement(tag);
    for (const [name, value] of Object.entries(attributes || {})) {
      if (value === undefined || value === null || value === false) continue;
      if (name === "class") element.className = value;
      else element.setAttribute(name, value === true ? "" : String(value));
    }
    for (const child of [].concat(children ?? [])) {
      if (child === undefined || child === null || child === false) continue;
      element.append(child instanceof Node ? child : String(child));
    }
    return element;
  }

  function bar(value) {
    const fill = h("span", { class: "bar-fill" });
    fill.style.setProperty("--value", String(Math.min(1, Math.max(0, Number(value) || 0))));
    return h("span", { class: "bar", "aria-hidden": "true" }, fill);
  }

  function note(text) {
    return h("p", { class: "inspector-note" }, text);
  }

  function section(className, label, list) {
    return h("section", { class: `inspector-section ${className}` }, [
      h("h3", { class: "inspector-label caption" }, label),
      list,
    ]);
  }

  function show(nodes) {
    body.replaceChildren(...nodes.filter(Boolean));
  }

  /* Estados */

  function renderEmpty() {
    show([note(TEXT.empty)]);
  }

  function renderUnknownWord(word) {
    show([
      h("p", { class: "inspector-used-word" }, [
        "Previsão a partir de",
        h("span", { class: "word-chip-small mono" }, word),
      ]),
      note(TEXT.unknownWord),
    ]);
  }

  function candidatesSection(contextWord, nextWord) {
    const rows = nextWord.candidates.map((candidate, index) => {
      const winner = index === 0;
      return h("li", { class: winner ? "candidate is-winner" : "candidate" }, [
        h("span", { class: "candidate-word mono" }, candidate.word),
        bar(candidate.probability),
        h("span", { class: "candidate-probability mono" }, decimal(candidate.probability)),
        winner && h("span", { class: "candidate-winner-label caption" }, "mais provável"),
      ]);
    });

    let remainder = `Só entram palavras que já vieram depois de “${contextWord}”.`;
    if (typeof nextWord.others === "number") {
      remainder += ` O resto, ${decimal(nextWord.others)}, vai para as outras palavras.`;
    }

    return h("section", { class: "inspector-section", "aria-label": "Próxima palavra" }, [
      h("p", { class: "inspector-context" }, [
        h("span", { class: "caption" }, "Próxima palavra depois de"),
        h("span", { class: "word-chip-small mono" }, contextWord),
      ]),
      h("ol", { class: "inspector-list" }, rows),
      h("p", { class: "candidate-remainder caption" }, remainder),
    ]);
  }

  function suggestionNodes(suggestion) {
    const steps = suggestion.steps || [];
    const text = suggestion.typed + suggestion.completion;

    return [
      h("section", { class: "inspector-section inspector-suggestion" }, [
        h("h3", { class: "inspector-label caption" }, "Sugestão em destaque"),
        h("p", { class: "inspector-suggestion-text" }, text),
      ]),
      steps.length > 0 &&
        section(
          "inspector-steps",
          "Como a frase foi montada",
          h(
            "ol",
            { class: "inspector-list" },
            steps.map((step) =>
              h("li", { class: "step" }, [
                h("span", { class: "step-words mono" }, arrow(step.from_word, step.word)),
                bar(step.probability),
                h("span", { class: "step-probability mono" }, decimal(step.probability)),
              ]),
            ),
          ),
        ),
      h("hr", { class: "inspector-divider" }),
      h("p", { class: "inspector-score" }, [
        h("span", { class: "inspector-score-label" }, "Nota da frase"),
        h("span", { class: "inspector-score-value" }, score(suggestion.score)),
      ]),
      note(TEXT.steps),
    ];
  }

  function renderPrediction(prediction) {
    if (!prediction) {
      renderEmpty();
      return;
    }

    const nextWord = prediction.next_word;
    if (prediction.context_word && nextWord && (nextWord.candidates || []).length > 0) {
      const highlighted = (prediction.suggestions || [])[0];
      show([
        candidatesSection(prediction.context_word, nextWord),
        ...(highlighted ? suggestionNodes(highlighted) : []),
      ]);
      return;
    }

    if (prediction.unknown_word && prediction.context_word) {
      renderUnknownWord(prediction.context_word);
      return;
    }

    renderEmpty();
  }

  function queryWordRow(queryWord) {
    if (queryWord.known && queryWord.nearest) {
      return h("li", { class: "query-word" }, [
        h("span", { class: "query-word-text mono" }, `${queryWord.word} ≈ ${queryWord.nearest}`),
        h("span", { class: "query-word-similarity mono" }, decimal(queryWord.similarity)),
      ]);
    }
    return h("li", { class: "query-word" }, [
      h("span", { class: "query-word-text mono" }, queryWord.word),
      h(
        "span",
        { class: "query-word-unknown" },
        queryWord.known ? "sem palavra parecida" : "palavra desconhecida",
      ),
    ]);
  }

  function renderSearch(outcome) {
    if (!outcome) {
      renderEmpty();
      return;
    }

    const queryWords = outcome.query_words || [];
    const pairs = outcome.learned_pairs || [];

    let explanation = TEXT.search;
    if (queryWords.length === 0) explanation = TEXT.searchCommonOnly;
    else if (!queryWords.some((word) => word.known)) explanation = TEXT.searchUnknown;

    show([
      queryWords.length > 0 &&
        section(
          "",
          "Palavras da busca no word2vec",
          h("ul", { class: "inspector-list" }, queryWords.map(queryWordRow)),
        ),
      pairs.length > 0 &&
        section(
          "",
          "Pares aprendidos com a pergunta",
          h(
            "ul",
            { class: "inspector-list" },
            pairs.map((pair) => h("li", { class: "learned-pair mono" }, arrow(pair.from_word, pair.to_word))),
          ),
        ),
      note(explanation),
    ]);
  }

  document.addEventListener(events.PREDICTION_UPDATED, (event) => renderPrediction(event.detail));
  document.addEventListener(events.QUESTION_SENT, (event) => renderSearch(event.detail));
  document.addEventListener(events.HISTORY_RESET, renderEmpty);
  document.addEventListener(events.EXAMPLES_LOADED, renderEmpty);
})();
