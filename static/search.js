/*
 * Campo, lista de sugestões, teclado e estados da busca.
 *
 * Responsável: pessoa 4. Use window.shifuApi para chamar o servidor e
 * window.shifuEvents com window.shifuEmit para conversar com os outros scripts.
 *
 * Durante a digitação, pede /predict 150 milissegundos depois da última letra
 * e mostra a lista de sugestões, a próxima palavra em cinza e os avisos "Sem
 * histórico" e "Sem continuação conhecida". Depois do envio, mostra os
 * conteúdos encontrados no lugar da lista.
 *
 * Dispara prediction:updated, question:sent e examples:loaded. Escuta
 * history:reset e history:question-selected.
 */
(function () {
  "use strict";

  const api = window.shifuApi;
  const events = window.shifuEvents;
  const emit = window.shifuEmit;
  const area = document.getElementById("search-area");
  if (!api || !events || !emit || !area) return;

  const form = document.getElementById("search-form");
  const input = document.getElementById("search-input");
  const button = document.getElementById("search-button");
  const ghost = document.getElementById("search-ghost");
  const ghostMirror = document.getElementById("search-ghost-mirror");
  const ghostWord = document.getElementById("search-ghost-word");
  const nextWordBar = document.getElementById("next-word-bar");
  const nextWordChip = document.getElementById("next-word-chip");
  const nextWordValue = document.getElementById("next-word-value");
  const nextWordProbability = document.getElementById("next-word-probability");
  const output = document.getElementById("search-output");
  const status = document.getElementById("search-status");

  const PREDICT_DELAY_MS = 150;
  /* O começo do texto de cada conteúdo: até duas frases, sem passar disto. */
  const EXCERPT_MAX_LENGTH = 160;
  const LIST_ID = "suggestion-list";
  const mobile = window.matchMedia("(max-width: 639px)");

  const TEXT = {
    emptyTitle: "Ainda não há histórico",
    emptyBody:
      "Envie a primeira pergunta ou carregue perguntas de exemplo. As sugestões aparecem a partir daí e melhoram a cada envio.",
    loadExamples: "Carregar perguntas de exemplo",
    loadingExamples: "Carregando perguntas…",
    unknownTitle: "Sem continuação conhecida",
    unknownBody: (word) =>
      `“${word}” nunca veio antes de outra palavra no histórico. Envie a pergunta para o modelo aprender.`,
    noResultsTitle: "Nenhum conteúdo parecido",
    noResultsBody: (minimum) =>
      `Nenhum conteúdo chegou à semelhança mínima de ${minimum}. Tente outras palavras, como as que aparecem nos títulos de ajuda.`,
    savedWithResults: "Pergunta salva no histórico. Os dois modelos foram treinados de novo.",
    savedWithoutResults: "Pergunta salva no histórico. Ela ensina palavras novas aos dois modelos.",
    alreadyAsked: "Já perguntada",
    keys: ["↑ ↓ navegar", "Enter escolher", "Esc fechar"],
    similarity: "semelhança",
  };

  const twoDecimals = new Intl.NumberFormat("pt-BR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

  const state = {
    totalQuestions: Number(area.dataset.totalQuestions) || 0,
    /* A semelhança mínima da busca, que o servidor manda na página. */
    minSimilarity: Number(area.dataset.minSimilarity) || 0,
    prediction: null,
    listOpen: true,
    activeIndex: -1,
    searchResponse: null,
    error: "",
    loadingExamples: false,
    searching: false,
  };

  let predictTimer = 0;
  let predictController = null;
  let predictNumber = 0;
  /* Muda a cada envio, carga de exemplos e "Zerar histórico". */
  let actionNumber = 0;

  /* Ajudantes */

  /*
   * Cria um elemento. O texto entra sempre como texto, nunca como HTML,
   * porque as palavras vêm do que a pessoa digitou.
   */
  function h(tag, attributes, children) {
    const element = document.createElement(tag);
    for (const [name, value] of Object.entries(attributes || {})) {
      if (value !== null && value !== undefined && value !== false) element.setAttribute(name, value);
    }
    for (const child of [].concat(children ?? [])) {
      if (child === null || child === undefined || child === false) continue;
      element.append(child instanceof Node ? child : String(child));
    }
    return element;
  }

  const SVG_NS = "http://www.w3.org/2000/svg";

  /* Ícone de traço, desenhado como nas telas do Penpot. */
  function icon(className, size, shapes) {
    const svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("class", className);
    svg.setAttribute("viewBox", `0 0 ${size} ${size}`);
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "1.5");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");
    for (const [tag, attributes] of shapes) {
      const shape = document.createElementNS(SVG_NS, tag);
      for (const [name, value] of Object.entries(attributes)) shape.setAttribute(name, value);
      svg.append(shape);
    }
    return svg;
  }

  const ICONS = {
    search: (className) =>
      icon(className, 16, [
        ["circle", { cx: "7.33", cy: "7.33", r: "5.33" }],
        ["path", { d: "M14 14 11.13 11.13" }],
      ]),
    history: (className) =>
      icon(className, 16, [
        ["path", { d: "M2 8C2 11.31 4.69 14 8 14S14 11.31 14 8 11.31 2 8 2C6.32 2.01 4.71 2.66 3.51 3.83L2 5.33" }],
        ["path", { d: "M2 2v3.33h3.33" }],
        ["path", { d: "M8 4.67V8l2.67 1.33" }],
      ]),
    info: (className) =>
      icon(className, 20, [
        ["circle", { cx: "10", cy: "10", r: "8.33" }],
        ["path", { d: "M10 13.33V10" }],
        ["path", { d: "M10 6.67h.01" }],
      ]),
    help: (className) =>
      icon(className, 20, [
        ["circle", { cx: "10", cy: "10", r: "8.33" }],
        ["path", { d: "M7.57 7.5C7.98 6.35 9.15 5.66 10.36 5.87 11.56 6.07 12.44 7.11 12.43 8.33 12.43 10 9.93 10.83 9.93 10.83" }],
        ["path", { d: "M10 14.17h.01" }],
      ]),
    searchOff: (className) =>
      icon(className, 20, [
        ["circle", { cx: "8.5", cy: "8.5", r: "5.5" }],
        ["path", { d: "M12.5 12.5 17 17" }],
        ["path", { d: "M6.5 6.5l4 4" }],
        ["path", { d: "M10.5 6.5l-4 4" }],
      ]),
    check: (className) => icon(className, 16, [["path", { d: "M13.33 4 6 11.33 2.67 8" }]]),
  };

  function decimal(value) {
    return twoDecimals.format(Number(value) || 0);
  }

  function plural(count, singular, pluralForm) {
    return `${count} ${count === 1 ? singular : pluralForm}`;
  }

  /*
   * O começo do texto: a primeira frase e, se couber em EXCERPT_MAX_LENGTH
   * letras, a segunda.
   */
  function excerpt(text) {
    const sentences = (String(text || "").match(/[^.!?]+[.!?]+(?=\s|$)|[^.!?]+$/g) || [])
      .map((sentence) => sentence.trim())
      .filter(Boolean);
    const [first = "", second] = sentences;
    const both = second ? `${first} ${second}` : first;
    return both.length <= EXCERPT_MAX_LENGTH ? both : first;
  }

  /*
   * A palavra incompleta, como em text.split_input do servidor: o texto
   * termina numa letra ou num número.
   */
  function partialWord(text) {
    const match = text.normalize("NFC").match(/[\p{L}\p{N}]+$/u);
    return match ? match[0].toLowerCase() : "";
  }

  /*
   * O que Tab acrescenta ao campo para aceitar a palavra mais provável.
   * Depois de um espaço entra a palavra inteira. Com uma palavra pela metade,
   * a dica só completa essa palavra, e some se a palavra não combina.
   */
  function nextWordInsertion(text, word) {
    if (!word) return "";
    if (!text || /\s$/.test(text)) return word;
    const partial = partialWord(text);
    return partial && word.startsWith(partial) ? word.slice(partial.length) : "";
  }

  function topCandidate() {
    const prediction = state.prediction;
    const candidates = (prediction && prediction.next_word && prediction.next_word.candidates) || [];
    return candidates[0] || null;
  }

  function suggestions() {
    return (state.prediction && state.prediction.suggestions) || [];
  }

  function updateTotal(total) {
    if (Number.isFinite(total)) state.totalQuestions = total;
  }

  /* Desenho */

  function suggestionId(index) {
    return `suggestion-${index}`;
  }

  function suggestionItem(suggestion, index) {
    const asked = Boolean(suggestion.already_asked);
    const item = h(
      "li",
      {
        class: `suggestion${index === state.activeIndex ? " is-active" : ""}`,
        id: suggestionId(index),
        role: "option",
        "aria-selected": index === state.activeIndex ? "true" : "false",
      },
      [
        asked ? ICONS.history("suggestion-icon") : ICONS.search("suggestion-icon"),
        h("span", { class: "suggestion-text" }, [
          h("span", { class: "suggestion-typed" }, suggestion.typed),
          h("span", { class: "suggestion-completion" }, suggestion.completion),
        ]),
        asked && h("span", { class: "suggestion-source" }, TEXT.alreadyAsked),
      ],
    );
    /* Sem isto, o clique tira o foco do campo antes de escolher. */
    item.addEventListener("mousedown", (event) => event.preventDefault());
    item.addEventListener("click", () => choose(index));
    return item;
  }

  function suggestionList() {
    return h("div", { class: "suggestions" }, [
      h(
        "ul",
        { class: "suggestion-list", id: LIST_ID, role: "listbox", "aria-label": "Sugestões" },
        suggestions().map(suggestionItem),
      ),
      h(
        "p",
        { class: "suggestion-keys", "aria-hidden": "true" },
        TEXT.keys.map((key) => h("span", null, key)),
      ),
    ]);
  }

  function note(iconName, title, body, extra) {
    return h("div", { class: "search-note" }, [
      ICONS[iconName]("search-note-icon"),
      h("div", { class: "search-note-text" }, [
        h("p", { class: "search-note-title" }, title),
        h("p", { class: "search-note-body" }, body),
        extra,
      ]),
    ]);
  }

  function emptyHistoryNote() {
    const load = h(
      "button",
      { class: "search-secondary-button", type: "button", disabled: state.loadingExamples },
      state.loadingExamples ? TEXT.loadingExamples : TEXT.loadExamples,
    );
    load.addEventListener("click", loadExamples);
    return note("info", TEXT.emptyTitle, TEXT.emptyBody, load);
  }

  function resultCard(result) {
    return h("article", { class: "result-card" }, [
      h("div", { class: "result-meta" }, [
        h("span", { class: "result-category" }, result.category),
        h("span", { class: "result-similarity" }, [
          h("span", { class: "result-similarity-label" }, TEXT.similarity),
          h("span", { class: "result-similarity-value" }, decimal(result.similarity)),
        ]),
      ]),
      h("h2", { class: "result-title" }, result.title),
      h("p", { class: "result-text" }, excerpt(result.text)),
    ]);
  }

  function resultNodes(response) {
    const results = response.results || [];
    if (results.length === 0) {
      return [
        h("div", { class: "result-card is-empty" }, [
          ICONS.searchOff("result-empty-icon"),
          h("h2", { class: "result-title" }, TEXT.noResultsTitle),
          h("p", { class: "result-text" }, TEXT.noResultsBody(decimal(state.minSimilarity))),
        ]),
        h("p", { class: "search-feedback" }, [
          ICONS.check("search-feedback-icon"),
          TEXT.savedWithoutResults,
        ]),
      ];
    }

    return [
      h("div", { class: "search-results" }, [
        h(
          "p",
          { class: "search-count" },
          plural(results.length, "conteúdo parecido", "conteúdos parecidos"),
        ),
        ...results.map(resultCard),
      ]),
      h("p", { class: "search-feedback" }, [ICONS.check("search-feedback-icon"), TEXT.savedWithResults]),
    ];
  }

  /* Decide o que aparece abaixo do campo. Só uma coisa aparece de cada vez. */
  function outputNodes() {
    if (state.searchResponse) return resultNodes(state.searchResponse);
    if (state.totalQuestions === 0) return [emptyHistoryNote()];

    const prediction = state.prediction;
    if (prediction && prediction.unknown_word && prediction.context_word) {
      return [note("help", TEXT.unknownTitle, TEXT.unknownBody(prediction.context_word))];
    }
    if (state.listOpen && suggestions().length > 0) return [suggestionList()];
    return [];
  }

  function statusText() {
    if (state.searchResponse) {
      const count = (state.searchResponse.results || []).length;
      return count === 0
        ? TEXT.noResultsTitle
        : plural(count, "conteúdo parecido", "conteúdos parecidos");
    }
    if (state.totalQuestions === 0) return TEXT.emptyTitle;
    const prediction = state.prediction;
    if (prediction && prediction.unknown_word) return TEXT.unknownTitle;
    const count = suggestions().length;
    return state.listOpen && count > 0 ? plural(count, "sugestão", "sugestões") : "";
  }

  function render() {
    const nodes = outputNodes();
    if (state.error) nodes.push(h("p", { class: "search-error", role: "alert" }, state.error));
    output.replaceChildren(...nodes);

    const listShown = Boolean(output.querySelector(`#${LIST_ID}`));
    input.setAttribute("aria-expanded", listShown ? "true" : "false");
    if (listShown && state.activeIndex >= 0) {
      input.setAttribute("aria-activedescendant", suggestionId(state.activeIndex));
    } else {
      input.removeAttribute("aria-activedescendant");
    }

    const text = statusText();
    if (status.textContent !== text) status.textContent = text;
    button.disabled = state.searching;
    /* Enquanto o servidor responde, o campo fica travado para a resposta não
       aparecer por cima de um texto novo. */
    input.readOnly = state.searching || state.loadingExamples;
    renderNextWord();
  }

  /* A próxima palavra: em cinza no desktop e num botão no celular. */
  function renderNextWord() {
    const candidate = state.searchResponse ? null : topCandidate();
    const text = input.value;
    const insertion = candidate && text.trim() ? nextWordInsertion(text, candidate.word) : "";

    nextWordBar.hidden = !insertion;
    if (insertion) {
      nextWordValue.textContent = candidate.word;
      nextWordProbability.textContent = decimal(candidate.probability);
      nextWordChip.setAttribute("aria-label", `Adicionar ${candidate.word} à busca`);
    }

    const caretAtEnd = input.selectionStart === text.length && input.selectionEnd === text.length;
    const showGhost = Boolean(insertion) && document.activeElement === input && caretAtEnd;
    ghostMirror.textContent = text;
    ghostWord.textContent = insertion;
    ghost.hidden = !showGhost;
    /* Se o texto já passa da largura do campo, a dica não tem onde ficar. */
    if (showGhost && ghost.scrollWidth > ghost.clientWidth) ghost.hidden = true;
  }

  /* Previsão */

  function cancelPrediction() {
    clearTimeout(predictTimer);
    if (predictController) predictController.abort();
    predictController = null;
  }

  function schedulePrediction(delay = PREDICT_DELAY_MS) {
    clearTimeout(predictTimer);
    predictTimer = setTimeout(requestPrediction, delay);
  }

  async function requestPrediction() {
    if (predictController) predictController.abort();
    const controller = new AbortController();
    predictController = controller;
    const number = ++predictNumber;
    const text = input.value;

    try {
      const prediction = await api.predict(text, { signal: controller.signal });
      /* Uma resposta antiga que chega depois de uma nova é descartada. */
      if (number !== predictNumber || text !== input.value) return;
      state.prediction = prediction;
      state.activeIndex = -1;
      state.error = "";
      updateTotal(prediction.history && prediction.history.total_questions);
      render();
      emit(events.PREDICTION_UPDATED, prediction);
    } catch (error) {
      if (error.name === "AbortError" || number !== predictNumber) return;
      state.prediction = null;
      state.error = error.message;
      render();
    } finally {
      if (predictController === controller) predictController = null;
    }
  }

  /* Escolha e envio */

  function fullText(suggestion) {
    return suggestion.typed + suggestion.completion;
  }

  function setValue(text) {
    input.value = text;
    input.setSelectionRange(text.length, text.length);
  }

  function choose(index) {
    const suggestion = suggestions()[index];
    if (!suggestion) return;
    setValue(fullText(suggestion));
    submit();
  }

  function acceptNextWord() {
    const candidate = topCandidate();
    const insertion = candidate ? nextWordInsertion(input.value, candidate.word) : "";
    if (!insertion) return false;
    setValue(`${input.value}${insertion} `);
    state.listOpen = true;
    state.activeIndex = -1;
    render();
    schedulePrediction(0);
    return true;
  }

  async function submit() {
    const question = input.value.trim();
    if (!question || state.searching || state.loadingExamples) {
      input.focus();
      return;
    }

    const action = ++actionNumber;
    cancelPrediction();
    state.searching = true;
    state.error = "";
    state.activeIndex = -1;
    render();

    try {
      const response = await api.search(question);
      /* Depois de "Zerar histórico", a resposta não vale mais. */
      if (action !== actionNumber) return;
      state.searchResponse = response;
      state.prediction = null;
      updateTotal(response.history && response.history.total_questions);
      emit(events.QUESTION_SENT, response);
      /* No celular o teclado cobriria os resultados, então ele fecha. */
      if (mobile.matches) input.blur();
    } catch (error) {
      if (action === actionNumber) state.error = error.message;
    } finally {
      if (action === actionNumber) {
        state.searching = false;
        render();
      }
    }
  }

  async function loadExamples() {
    if (state.loadingExamples) return;
    const action = ++actionNumber;
    state.loadingExamples = true;
    state.error = "";
    render();

    try {
      const summary = await api.loadExamples();
      if (action !== actionNumber) return;
      updateTotal(summary.total_questions);
      emit(events.EXAMPLES_LOADED, summary);
      input.focus();
      if (input.value.trim()) schedulePrediction(0);
    } catch (error) {
      if (action === actionNumber) state.error = error.message;
    } finally {
      if (action === actionNumber) {
        state.loadingExamples = false;
        render();
      }
    }
  }

  /* Teclado */

  /* No celular a dica em cinza fica escondida pelo CSS, e Tab volta ao normal. */
  function ghostVisible() {
    return !ghost.hidden && ghost.getClientRects().length > 0;
  }

  function moveActive(step) {
    const count = suggestions().length;
    if (count === 0) return;
    if (!state.listOpen) {
      state.listOpen = true;
      state.activeIndex = step > 0 ? 0 : count - 1;
    } else {
      /* Depois da última sugestão, volta ao texto digitado, como no Google. */
      const next = state.activeIndex + step;
      state.activeIndex = next < -1 ? count - 1 : next >= count ? -1 : next;
    }
    render();
  }

  input.addEventListener("keydown", (event) => {
    if (event.isComposing) return;
    const listShown = input.getAttribute("aria-expanded") === "true";

    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      if (state.searchResponse || suggestions().length === 0) return;
      event.preventDefault();
      moveActive(event.key === "ArrowDown" ? 1 : -1);
    } else if (event.key === "Enter") {
      event.preventDefault();
      if (listShown && state.activeIndex >= 0) choose(state.activeIndex);
      else submit();
    } else if (event.key === "Escape") {
      if (!listShown) return;
      event.preventDefault();
      state.listOpen = false;
      state.activeIndex = -1;
      render();
    } else if (event.key === "Tab" && !event.shiftKey && ghostVisible()) {
      if (acceptNextWord()) event.preventDefault();
    }
  });

  input.addEventListener("input", () => {
    state.searchResponse = null;
    state.error = "";
    state.listOpen = true;
    state.activeIndex = -1;
    render();
    schedulePrediction();
  });

  /* A dica em cinza só aparece com o cursor no fim do texto. */
  for (const name of ["focus", "blur", "click", "keyup", "select"]) {
    input.addEventListener(name, renderNextWord);
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    submit();
  });

  nextWordChip.addEventListener("click", () => {
    acceptNextWord();
    input.focus();
  });

  function updatePlaceholder() {
    if (!input.dataset.placeholderDesktop) input.dataset.placeholderDesktop = input.placeholder;
    input.placeholder = mobile.matches
      ? input.dataset.placeholderMobile
      : input.dataset.placeholderDesktop;
  }
  mobile.addEventListener("change", updatePlaceholder);
  updatePlaceholder();

  /* Eventos dos outros scripts */

  document.addEventListener(events.HISTORY_RESET, () => {
    cancelPrediction();
    predictNumber += 1;
    actionNumber += 1;
    setValue("");
    state.searching = false;
    state.loadingExamples = false;
    state.totalQuestions = 0;
    state.prediction = null;
    state.searchResponse = null;
    state.error = "";
    state.activeIndex = -1;
    render();
  });

  document.addEventListener(events.HISTORY_QUESTION_SELECTED, (event) => {
    const text = event.detail && event.detail.text;
    if (typeof text !== "string") return;
    setValue(text);
    state.searchResponse = null;
    state.error = "";
    state.listOpen = true;
    state.activeIndex = -1;
    input.focus();
    render();
    schedulePrediction(0);
  });

  render();
})();
