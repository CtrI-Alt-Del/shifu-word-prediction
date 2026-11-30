/*
 * Chamadas ao servidor e nomes dos eventos da página.
 *
 * Responsável: pessoa 1. É o único arquivo que chama o servidor. Os outros
 * scripts usam window.shifuApi e nunca chamam fetch direto. O formato de cada
 * resposta está em documentation/architecture.md, seção API, e há exemplos em
 * tests/fixtures/.
 */
(function () {
  "use strict";

  class ApiError extends Error {
    constructor(message, status) {
      super(message);
      this.name = "ApiError";
      this.status = status;
    }
  }

  async function request(method, path, body, options = {}) {
    const init = { method, headers: {}, signal: options.signal };
    if (body !== undefined) {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(body);
    }

    let response;
    try {
      response = await fetch(path, init);
    } catch (error) {
      if (error.name === "AbortError") throw error;
      throw new ApiError("Não foi possível falar com o servidor.", 0);
    }

    const data = await response.json().catch(() => null);
    if (!response.ok) {
      const message = data && data.error ? data.error : "Erro no servidor.";
      throw new ApiError(message, response.status);
    }
    return data;
  }

  window.shifuApi = {
    ApiError,

    /*
     * Previsão para o texto digitado.
     * Aceita { signal } de um AbortController para cancelar um pedido antigo.
     */
    predict(text, options) {
      return request("POST", "/predict", { text }, options);
    },

    /* Envia a pergunta. Ela entra no histórico e o modelo é treinado de novo. */
    search(question) {
      return request("POST", "/search", { question });
    },

    /* Perguntas e pares do histórico. */
    history() {
      return request("GET", "/history");
    },

    /* Acrescenta as perguntas de exemplo ao histórico. */
    loadExamples() {
      return request("POST", "/examples");
    },

    /* Apaga o histórico e o modelo. */
    reset() {
      return request("POST", "/reset");
    },
  };

  /*
   * Eventos que os scripts disparam em document. O conteúdo vai em
   * event.detail. Ver documentation/architecture.md, seção Comunicação entre
   * os scripts.
   */
  window.shifuEvents = Object.freeze({
    /* search.js, com a resposta de /predict. */
    PREDICTION_UPDATED: "prediction:updated",
    /* search.js, com a resposta de /search. */
    QUESTION_SENT: "question:sent",
    /* history.js, com a resposta de /reset, depois de zerar o histórico. */
    HISTORY_RESET: "history:reset",
    /* history.js, com { text } da pergunta clicada no histórico. */
    HISTORY_QUESTION_SELECTED: "history:question-selected",
    /* search.js, com a resposta de /examples, depois de carregar os exemplos. */
    EXAMPLES_LOADED: "examples:loaded",
  });

  window.shifuEmit = function (name, detail) {
    document.dispatchEvent(new CustomEvent(name, { detail }));
  };
})();
