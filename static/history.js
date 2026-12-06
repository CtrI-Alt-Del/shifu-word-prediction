/*
 * Painel de histórico, abas e "Zerar histórico".
 *
 * Responsável: pessoa 5. Use window.shifuApi para chamar o servidor e
 * window.shifuEvents com window.shifuEmit para conversar com os outros scripts.
 *
 * O botão "Histórico" do cabeçalho abre o painel. No desktop ele é um painel
 * lateral e, no celular, uma folha em tela cheia. As abas mostram as perguntas
 * e os pares de /history. Clicar numa pergunta dispara
 * history:question-selected com { text }. "Zerar histórico" pede confirmação,
 * chama /reset e dispara history:reset com a resposta.
 *
 * O contador do botão acompanha question:sent, examples:loaded e
 * prediction:updated, que trazem o total de perguntas.
 */
(function () {
  "use strict";

  const api = window.shifuApi;
  const events = window.shifuEvents;
  const emit = window.shifuEmit;

  const historyButton = document.getElementById("history-button");
  const historyCount = document.getElementById("history-count");
  const panel = document.getElementById("history-panel");
  const dialog = document.getElementById("reset-dialog");
  if (!api || !events || !emit || !historyButton || !panel || !dialog) return;

  /* Quantas linhas cabem em cada aba, como nas telas do Penpot. */
  const MAX_QUESTIONS = 7;
  const MAX_PAIRS = 8;

  const summary = document.getElementById("history-summary");
  const closeButton = document.getElementById("history-close");
  const tabs = Array.from(panel.querySelectorAll('[role="tab"]'));
  const questionsHint = document.getElementById("questions-hint");
  const questionList = document.getElementById("question-list");
  const questionsMore = document.getElementById("questions-more");
  const pairsHint = document.getElementById("pairs-hint");
  const pairList = document.getElementById("pair-list");
  const pairsMore = document.getElementById("pairs-more");
  const resetButton = document.getElementById("reset-history-button");
  const dialogBody = document.getElementById("reset-dialog-body");
  const dialogError = document.getElementById("reset-dialog-error");
  const cancelButton = document.getElementById("reset-cancel");
  const confirmButton = document.getElementById("reset-confirm");
  const confirmLabel = document.getElementById("reset-confirm-label");

  /* Última resposta de /history. */
  let history = null;
  /* Cada carga ganha um número, para descartar respostas que chegam atrasadas. */
  let loadNumber = 0;
  let resetting = false;

  /* Textos */

  function plural(count, one, many) {
    return `${count} ${count === 1 ? one : many}`;
  }

  const DAY = 24 * 60 * 60 * 1000;
  const shortDate = new Intl.DateTimeFormat("pt-BR", { day: "numeric", month: "short" });

  function startOfDay(date) {
    return new Date(date.getFullYear(), date.getMonth(), date.getDate());
  }

  /* "agora", "há 5 min", "há 3 h", "ontem", "há 4 dias" ou "em 29 de nov." */
  function relativeTime(isoDate, now = new Date()) {
    const date = new Date(isoDate);
    if (Number.isNaN(date.getTime())) return "";

    const minutes = Math.floor((now - date) / 60000);
    if (minutes < 1) return "agora";
    if (minutes < 60) return `há ${minutes} min`;

    const today = startOfDay(now);
    if (date >= today) return `há ${Math.floor(minutes / 60)} h`;

    const days = Math.round((today - startOfDay(date)) / DAY);
    if (days === 1) return "ontem";
    if (days < 7) return `há ${days} dias`;
    return `em ${shortDate.format(date)}`;
  }

  function resetDescription(total) {
    const parts = [
      total.total_questions === 1 ? "a única pergunta" : `as ${total.total_questions} perguntas`,
    ];
    if (total.total_pairs === 1) parts.push("o único par de palavras");
    else if (total.total_pairs > 1) parts.push(`os ${total.total_pairs} pares de palavras`);
    return (
      `Isso apaga ${parts.join(" e ")}. O modelo deixa de prever até você enviar ` +
      "novas perguntas ou carregar os exemplos."
    );
  }

  /* Elementos */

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

  function useIcon() {
    const namespace = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(namespace, "svg");
    const attributes = {
      class: "question-icon",
      viewBox: "0 0 16 16",
      fill: "none",
      stroke: "currentColor",
      "stroke-width": "1.5",
      "stroke-linecap": "round",
      "stroke-linejoin": "round",
      "aria-hidden": "true",
    };
    for (const [name, value] of Object.entries(attributes)) svg.setAttribute(name, value);
    for (const d of ["M4.67 11.33 11.33 4.67", "M4.67 4.67h6.66v6.66"]) {
      const path = document.createElementNS(namespace, "path");
      path.setAttribute("d", d);
      svg.append(path);
    }
    return svg;
  }

  function bar(value) {
    const fill = h("span", { class: "bar-fill" });
    fill.style.setProperty("--value", String(Math.min(1, Math.max(0, Number(value) || 0))));
    return h("span", { class: "bar", "aria-hidden": "true" }, fill);
  }

  function message(text) {
    return h("li", { class: "history-message" }, text);
  }

  function showMore(element, shown, total, what) {
    element.hidden = shown >= total;
    element.textContent = `Mostrando ${shown} de ${total} ${what}`;
  }

  /* Contador do botão "Histórico" */

  function setCount(totalQuestions) {
    if (!historyCount || typeof totalQuestions !== "number") return;
    historyCount.textContent = plural(totalQuestions, "pergunta", "perguntas");
  }

  /* Conteúdo do painel */

  function questionItem(question) {
    const meta = [plural(question.count, "vez", "vezes"), relativeTime(question.last_sent_at)]
      .filter(Boolean)
      .join(" · ");
    const item = h("button", { class: "question-item", type: "button" }, [
      h("span", { class: "question-text" }, [
        h("span", { class: "question-value" }, question.text),
        h("span", { class: "question-meta caption" }, meta),
      ]),
      useIcon(),
    ]);
    item.addEventListener("click", () => selectQuestion(question.text));
    return h("li", null, item);
  }

  function pairRow(pair, largestCount) {
    return h("li", { class: "pair-row" }, [
      h("span", { class: "pair-words mono" }, `${pair.from_word} → ${pair.to_word}`),
      bar(pair.count / largestCount),
      h("span", { class: "pair-count mono" }, plural(pair.count, "vez", "vezes")),
    ]);
  }

  function renderQuestions(questions) {
    questionsHint.hidden = questions.length === 0;
    if (questions.length === 0) {
      questionList.replaceChildren(
        message("Ainda não há perguntas no histórico. As perguntas enviadas aparecem aqui."),
      );
      questionsMore.hidden = true;
      return;
    }
    const shown = questions.slice(0, MAX_QUESTIONS);
    questionList.replaceChildren(...shown.map(questionItem));
    showMore(questionsMore, shown.length, questions.length, "perguntas diferentes");
  }

  function renderPairs(pairs) {
    pairsHint.hidden = pairs.length === 0;
    if (pairs.length === 0) {
      pairList.replaceChildren(
        message("Ainda não há pares de palavras. Eles aparecem quando houver perguntas no histórico."),
      );
      pairsMore.hidden = true;
      return;
    }
    const shown = pairs.slice(0, MAX_PAIRS);
    const largestCount = Math.max(1, ...pairs.map((pair) => pair.count));
    pairList.replaceChildren(...shown.map((pair) => pairRow(pair, largestCount)));
    showMore(pairsMore, shown.length, pairs.length, "pares diferentes");
  }

  function render() {
    summary.textContent =
      `${plural(history.total_questions, "pergunta", "perguntas")} · ` +
      plural(history.total_pairs, "par de palavras", "pares de palavras");
    renderQuestions(history.questions || []);
    renderPairs(history.pairs || []);
    resetButton.disabled = !(history.total_questions > 0);
  }

  function renderStatus(text, withRetry) {
    summary.textContent = "";
    questionsHint.hidden = true;
    pairsHint.hidden = true;
    questionsMore.hidden = true;
    pairsMore.hidden = true;
    resetButton.disabled = true;

    for (const list of [questionList, pairList]) {
      const item = message(text);
      if (withRetry) {
        const retry = h("button", { class: "button button-secondary history-retry", type: "button" }, "Tentar novamente");
        retry.addEventListener("click", load);
        item.append(h("br"), retry);
      }
      list.replaceChildren(item);
    }
  }

  async function load() {
    const number = ++loadNumber;
    // Enquanto a resposta não chega, o painel mostra o histórico anterior, se houver.
    if (history) resetButton.disabled = true;
    else renderStatus("Carregando o histórico…", false);

    try {
      const data = await api.history();
      if (number !== loadNumber) return;
      history = data;
      setCount(history.total_questions);
      render();
    } catch (error) {
      if (number !== loadNumber) return;
      history = null;
      renderStatus("Não foi possível carregar o histórico.", true);
    }
  }

  /* Abrir e fechar */

  function closeOnBackdropClick(element, close) {
    element.addEventListener("click", (event) => {
      if (event.target !== element) return;
      const box = element.getBoundingClientRect();
      const inside =
        event.clientX >= box.left &&
        event.clientX <= box.right &&
        event.clientY >= box.top &&
        event.clientY <= box.bottom;
      if (!inside) close();
    });
  }

  function openPanel() {
    if (panel.open) return;
    panel.showModal();
    historyButton.setAttribute("aria-expanded", "true");
    load();
  }

  function selectQuestion(text) {
    panel.close();
    emit(events.HISTORY_QUESTION_SELECTED, { text });
  }

  historyButton.addEventListener("click", openPanel);
  closeButton.addEventListener("click", () => panel.close());
  closeOnBackdropClick(panel, () => panel.close());
  panel.addEventListener("close", () => {
    historyButton.setAttribute("aria-expanded", "false");
  });

  /* Abas, com as setas, Home e End para trocar */

  function selectTab(tab, moveFocus) {
    for (const other of tabs) {
      const selected = other === tab;
      other.setAttribute("aria-selected", String(selected));
      other.tabIndex = selected ? 0 : -1;
      document.getElementById(other.getAttribute("aria-controls")).hidden = !selected;
    }
    if (moveFocus) tab.focus();
  }

  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => selectTab(tab, false));
    tab.addEventListener("keydown", (event) => {
      const last = tabs.length - 1;
      const target = {
        ArrowRight: tabs[index === last ? 0 : index + 1],
        ArrowLeft: tabs[index === 0 ? last : index - 1],
        Home: tabs[0],
        End: tabs[last],
      }[event.key];
      if (!target) return;
      event.preventDefault();
      selectTab(target, true);
    });
  });

  /* Confirmação de "Zerar histórico" */

  function setResetting(value) {
    resetting = value;
    confirmButton.disabled = value;
    cancelButton.disabled = value;
    confirmLabel.textContent = value ? "Zerando…" : "Zerar histórico";
    dialog.setAttribute("aria-busy", String(value));
  }

  function openResetDialog() {
    if (!history || !(history.total_questions > 0)) return;
    dialogBody.textContent = resetDescription(history);
    dialogError.hidden = true;
    setResetting(false);
    dialog.showModal();
  }

  function closeResetDialog() {
    if (!resetting) dialog.close();
  }

  async function confirmReset() {
    if (resetting) return;
    setResetting(true);
    dialogError.hidden = true;

    let response;
    try {
      response = await api.reset();
    } catch (error) {
      setResetting(false);
      dialogError.textContent = "Não foi possível zerar o histórico. Tente de novo.";
      dialogError.hidden = false;
      confirmButton.focus();
      return;
    }

    setResetting(false);
    history = { ...response, questions: [], pairs: [] };
    setCount(history.total_questions);
    render();
    dialog.close();
    panel.close();
    emit(events.HISTORY_RESET, response);
  }

  resetButton.addEventListener("click", openResetDialog);
  cancelButton.addEventListener("click", closeResetDialog);
  confirmButton.addEventListener("click", confirmReset);
  closeOnBackdropClick(dialog, closeResetDialog);
  dialog.addEventListener("cancel", (event) => {
    if (resetting) event.preventDefault();
  });

  /* O contador acompanha o que os outros scripts recebem do servidor. */

  document.addEventListener(events.QUESTION_SENT, (event) => {
    setCount(event.detail && event.detail.history && event.detail.history.total_questions);
  });
  document.addEventListener(events.EXAMPLES_LOADED, (event) => {
    setCount(event.detail && event.detail.total_questions);
  });
  document.addEventListener(events.PREDICTION_UPDATED, (event) => {
    setCount(event.detail && event.detail.history && event.detail.history.total_questions);
  });
})();
