(() => {
  "use strict";

  const api = window.shifuApi;
  const events = window.shifuEvents;
  const byId = id => document.getElementById(id);
  const form = byId("search-form");
  const input = byId("question");
  const list = byId("suggestions");
  const ghost = byId("ghost");
  const next = byId("next-word");
  const empty = byId("empty-history");
  const examples = byId("load-examples");
  const results = byId("search-results");
  const unknown = byId("no-continuation");
  const errorBox = byId("search-error");
  const status = byId("search-status");
  const keys = form.querySelector(".search-keys");
  const submit = form.querySelector(".search-submit");
  const number = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  let timer, controller, prediction;
  let generation = 0;
  let mutation = 0;
  let selected = -1;
  let suffix = "";

  function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function closeSuggestions() {
    clearTimeout(timer);
    controller?.abort();
    generation++;
    prediction = null;
    selected = -1;
    list.replaceChildren();
    list.hidden = keys.hidden = next.hidden = true;
    ghost.lastElementChild.textContent = suffix = "";
    ghost.firstElementChild.textContent = "";
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
  }

  function updateWord() {
    const candidate = prediction?.next_word?.candidates[0];
    suffix = "";
    if (candidate && input.selectionStart === input.value.length && input.selectionEnd === input.value.length) {
      const tail = input.value.match(/[\p{L}\p{N}]+$/u)?.[0] || "";
      if (!tail || tail.toLowerCase() === prediction.context_word) {
        suffix = (/\s$/u.test(input.value) ? "" : " ") + candidate.word;
      } else if (candidate.word.startsWith(tail.toLowerCase())) {
        suffix = candidate.word.slice(tail.length);
        if (!suffix) suffix = " ";
      }
    }
    ghost.firstElementChild.textContent = input.value;
    ghost.lastElementChild.textContent = suffix;
    ghost.scrollLeft = input.scrollLeft;
    next.hidden = !suffix;
    if (suffix) next.textContent = "Completar com “" + candidate.word + "” · " + number.format(candidate.probability);
  }

  function optionIcon(asked) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 20 20");
    svg.setAttribute("class", "search-icon");
    svg.setAttribute("aria-hidden", "true");
    svg.innerHTML = asked
      ? '<g stroke="currentColor" fill="none" stroke-width="1.5"><circle cx="10" cy="10" r="7"/><path d="M10 5v5l3 2"/></g>'
      : '<g stroke="currentColor" fill="none" stroke-width="1.5"><circle cx="8" cy="8" r="5.5"/><path d="m12 12 5 5"/></g>';
    return svg;
  }

  function renderPrediction(data) {
    prediction = data;
    empty.hidden = data.history.total_questions > 0;
    unknown.hidden = !empty.hidden || !(data.unknown_word || (data.context_word && !data.suggestions.length));
    for (const [index, suggestion] of data.suggestions.entries()) {
      const row = element("li", undefined, "search-option");
      row.id = "suggestion-" + index;
      row.setAttribute("role", "option");
      row.setAttribute("aria-selected", "false");
      const phrase = element("span", suggestion.typed, "search-phrase");
      phrase.append(element("strong", suggestion.completion));
      row.append(optionIcon(suggestion.already_asked), phrase);
      if (suggestion.already_asked) {
        row.append(element("span", "Já perguntada", "search-asked"));
        row.setAttribute("aria-label", phrase.textContent + ", já perguntada");
      }
      row.addEventListener("mousedown", event => event.preventDefault());
      row.addEventListener("click", () => choose(index));
      list.append(row);
    }
    list.hidden = keys.hidden = !list.childElementCount;
    input.setAttribute("aria-expanded", String(!list.hidden));
    updateWord();
    status.textContent = !empty.hidden ? "Ainda não há histórico" : !unknown.hidden
      ? unknown.textContent : list.childElementCount + " sugestões";
    window.shifuEmit(events.PREDICTION_UPDATED, data);
  }

  function showError(error) {
    errorBox.textContent = error.message;
    errorBox.hidden = false;
  }

  function schedule() {
    closeSuggestions();
    const version = generation;
    const text = input.value;
    results.hidden = unknown.hidden = errorBox.hidden = true;
    timer = setTimeout(async () => {
      controller = new AbortController();
      try {
        const data = await api.predict(text, { signal: controller.signal });
        if (version === generation) renderPrediction(data);
      } catch (error) {
        if (version === generation && error.name !== "AbortError") showError(error);
      }
    }, 150);
  }

  function choose(index) {
    const suggestion = prediction.suggestions[index];
    input.value = suggestion.typed + suggestion.completion;
    closeSuggestions();
    input.focus();
  }

  function acceptWord() {
    if (!suffix) return;
    input.value = (input.value + suffix).trimEnd() + " ";
    input.focus();
    schedule();
  }

  input.addEventListener("input", schedule);
  input.addEventListener("scroll", () => { ghost.scrollLeft = input.scrollLeft; });
  input.addEventListener("selectionchange", updateWord);
  next.addEventListener("click", acceptWord);
  input.addEventListener("keydown", event => {
    if (event.isComposing) return;
    if (event.key === "Escape") {
      closeSuggestions();
    } else if (event.key === "Tab" && !event.shiftKey && suffix) {
      event.preventDefault();
      acceptWord();
    } else if (!list.hidden && ["ArrowDown", "ArrowUp"].includes(event.key)) {
      event.preventDefault();
      const count = list.childElementCount;
      const down = event.key === "ArrowDown";
      selected = selected < 0 ? (down ? 0 : count - 1) : (selected + (down ? 1 : -1) + count) % count;
      Array.from(list.children).forEach((row, i) => row.setAttribute("aria-selected", String(i === selected)));
      input.setAttribute("aria-activedescendant", list.children[selected].id);
      list.children[selected].scrollIntoView({ block: "nearest" });
    } else if (event.key === "Enter" && selected >= 0) {
      event.preventDefault();
      choose(selected);
    }
  });

  function renderResults(data) {
    const count = data.results.length;
    const heading = count === 0 ? "Nenhum conteúdo parecido" : count === 1
      ? "1 conteúdo parecido encontrado" : count + " conteúdos parecidos encontrados";
    results.replaceChildren(element("h2", heading));
    if (!count) results.append(element("p", "Tente fazer a pergunta com outras palavras."));
    for (const result of data.results) {
      const card = element("article", undefined, "search-card");
      const meta = element("div", undefined, "search-meta");
      meta.append(element("span", result.category), element("span", "Semelhança " + number.format(result.similarity)));
      card.append(meta, element("h3", result.title), element("p", result.text));
      results.append(card);
    }
    results.append(element("p", "Pergunta salva. Os dois modelos foram treinados de novo.", "search-learned"));
    results.hidden = false;
    status.textContent = heading;
  }

  function lock(locked) {
    input.readOnly = submit.disabled = examples.disabled = locked;
  }

  form.addEventListener("submit", async event => {
    event.preventDefault();
    if (submit.disabled || !input.value.trim()) return;
    const version = ++mutation;
    closeSuggestions();
    unknown.hidden = results.hidden = errorBox.hidden = true;
    lock(true);
    try {
      const data = await api.search(input.value.trim());
      if (version !== mutation) return;
      empty.hidden = true;
      renderResults(data);
      window.shifuEmit(events.QUESTION_SENT, data);
    } catch (error) {
      if (version === mutation) showError(error);
    } finally {
      if (version === mutation) lock(false);
    }
  });

  examples.addEventListener("click", async () => {
    const version = ++mutation;
    closeSuggestions();
    errorBox.hidden = true;
    lock(true);
    try {
      const summary = await api.loadExamples();
      if (version !== mutation) return;
      empty.hidden = summary.total_questions > 0;
      window.shifuEmit(events.EXAMPLES_LOADED, summary);
      input.focus();
      schedule();
    } catch (error) {
      if (version === mutation) showError(error);
    } finally {
      if (version === mutation) lock(false);
    }
  });

  document.addEventListener(events.HISTORY_RESET, () => {
    mutation++;
    lock(false);
    closeSuggestions();
    input.value = "";
    results.hidden = unknown.hidden = errorBox.hidden = true;
    empty.hidden = false;
    status.textContent = "Ainda não há histórico";
  });
  document.addEventListener(events.HISTORY_QUESTION_SELECTED, event => {
    input.value = event.detail.text;
    input.focus();
    schedule();
  });
})();
