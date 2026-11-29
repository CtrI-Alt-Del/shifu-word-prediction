# Arquitetura

Este documento descreve como a busca com previsão de palavras é construída: as
partes do sistema, onde fica cada arquivo, os contratos entre as partes e o
caminho de cada requisição.

O comportamento e as telas estão em `prd.md`. As cores, fontes e espaçamentos
estão em `design.md`. A divisão do trabalho entre as cinco pessoas está em
`plan.md`.

## Visão geral

A aplicação tem três camadas.

- **Previsão:** o modelo Naive Bayes e a geração das sugestões. É Python puro,
  sem Flask, para poder ser testado sozinho.
- **Servidor:** uma aplicação Flask que guarda o histórico, chama a previsão e
  devolve JSON.
- **Página:** HTML, CSS e JavaScript sem framework e sem etapa de build. O
  navegador chama o servidor a cada letra digitada.

```
Navegador                     Servidor Flask                 Previsão
─────────                     ──────────────                 ────────
search.js     ── /predict ──▶ app.py ──────────────────────▶ suggestions.py
inspector.js                    │                               │
history.js    ── /history ──▶   │                               ▼
              ── /search ───▶   ├── storage.py ── history.json  model.py
              ── /examples ─▶   │                  faq.json
              ── /reset ────▶   │                  seed_history.json
```

O servidor mantém um único modelo na memória. Ele é treinado ao iniciar, com o
histórico salvo, e treinado de novo a cada mudança no histórico.

## Tecnologias

- Python 3.10 ou mais recente.
- Flask para o servidor.
- scikit-learn e NumPy para o modelo, como no exemplo do professor.
- pytest para os testes.
- HTML, CSS e JavaScript do navegador, sem bibliotecas.

## Estrutura de pastas

```
shifu-word-prediction/
├── app.py                    rotas Flask
├── storage.py                leitura e gravação do histórico e do FAQ
├── prediction/
│   ├── __init__.py
│   ├── contracts.py          tipos compartilhados entre as partes
│   ├── text.py               normalização e divisão do texto
│   ├── model.py              modelo Naive Bayes
│   └── suggestions.py        busca em feixe e montagem das sugestões
├── data/
│   ├── faq.json              perguntas e respostas sobre o Shifu
│   └── seed_history.json     perguntas de exemplo
├── instance/
│   └── history.json          histórico salvo, criado ao rodar
├── templates/
│   ├── base.html             estrutura da página e cabeçalho
│   └── index.html            busca e painéis
├── static/
│   ├── tokens.css            variáveis do design system
│   ├── search.css            campo e lista de sugestões
│   ├── panels.css            painel do modelo, histórico e diálogo
│   ├── api.js                chamadas ao servidor
│   ├── search.js             campo, sugestões e teclado
│   ├── inspector.js          painel "Por dentro do modelo"
│   └── history.js            painel de histórico e "Zerar histórico"
├── tests/
│   ├── fixtures/
│   │   ├── predict.json      exemplo de resposta de /predict
│   │   └── history.json      exemplo de resposta de /history
│   ├── test_text.py
│   ├── test_model.py
│   ├── test_suggestions.py
│   └── test_app.py
├── requirements.txt
├── README.md
├── architecture.md
├── prd.md
├── plan.md
└── design.md
```

A pasta `instance/` não vai para o Git. Cada pessoa tem o seu próprio histórico
local.

## Previsão

### Texto

`prediction/text.py` define como o texto é lido, para que o modelo e as
sugestões tratem as palavras do mesmo jeito.

- `normalize(text)` deixa o texto em minúsculas, remove a pontuação e junta os
  espaços repetidos. Os acentos ficam, porque "é" e "e" são palavras diferentes.
- `tokenize(text)` normaliza e divide o texto em palavras.
- `split_input(text)` separa o que a pessoa digitou em palavras completas e
  palavra incompleta. Se o texto termina com espaço, não há palavra incompleta.
  Em "como iniciar u", as completas são "como" e "iniciar", e a incompleta é "u".

### Modelo

`prediction/model.py` segue o exemplo `user_interaction_prediction.ipynb` do
professor.

1. Cada pergunta do histórico vira pares "palavra atual → palavra seguinte".
2. A palavra atual é codificada com `OneHotEncoder(handle_unknown="ignore")`.
3. A palavra seguinte é codificada com `LabelEncoder`.
4. Um `MultinomialNB` aprende a palavra seguinte a partir da palavra atual.
5. `predict_proba` dá a probabilidade de cada palavra candidata.

O modelo também guarda a contagem de cada par. Ela tem dois usos:

- **Filtrar as candidatas.** A suavização do `MultinomialNB` dá probabilidade a
  todas as palavras, inclusive a pares que ninguém digitou. Por isso, as
  candidatas depois de uma palavra são só as que já vieram depois dela, ou
  seja, as de contagem maior que zero. A probabilidade de cada uma continua
  vindo do `predict_proba`.
- **Mostrar a aba Pares do histórico.** As contagens e as probabilidades não
  batem diretamente, por causa da suavização.

O modelo só conhece como palavra atual as palavras que já vieram antes de
outra. `knows` confere isso antes de prever. O `handle_unknown="ignore"` evita
o erro do codificador, mas sozinho faria o modelo devolver as palavras mais
frequentes do histórico para uma palavra desconhecida.

Com o histórico vazio, ou com uma única pergunta de uma palavra, não há pares.
Nesse caso o modelo fica sem treino e toda previsão devolve uma lista vazia.

### Sugestões

`prediction/suggestions.py` monta as perguntas completas com busca em feixe,
como descrito em `prd.md`.

- Largura do feixe: 4 frases.
- Candidatas por passo: 3 palavras.
- No máximo 8 palavras previstas por frase.
- A frase para quando uma palavra se repetiria ou quando a palavra atual não
  tem continuação conhecida.
- A palavra incompleta filtra só o primeiro passo.
- A sugestão é sempre a frase montada pelo modelo. Se ela é igual a uma
  pergunta do histórico, só recebe a marca `already_asked`.

## Contratos

Os contratos são as regras que permitem que cada parte seja feita por uma
pessoa diferente ao mesmo tempo. Mudar um contrato afeta todo mundo, então
qualquer mudança precisa ser combinada com o grupo.

### Tipos

`prediction/contracts.py` define os tipos que passam entre o modelo, as
sugestões e o servidor.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Candidate:
    word: str
    probability: float


@dataclass(frozen=True)
class Step:
    from_word: str
    word: str
    probability: float


@dataclass(frozen=True)
class Suggestion:
    typed: str
    completion: str
    score: float
    already_asked: bool
    steps: list[Step]


@dataclass(frozen=True)
class NextWord:
    candidates: list[Candidate]
    others: float


@dataclass(frozen=True)
class Prediction:
    context_word: str | None
    unknown_word: bool
    next_word: NextWord | None
    suggestions: list[Suggestion]


@dataclass(frozen=True)
class PairCount:
    from_word: str
    to_word: str
    count: int
```

### Funções

```python
class NextWordModel:
    def fit(self, questions: list[str]) -> None: ...
    def predict(self, word: str, k: int = 3, prefix: str = "") -> list[Candidate]: ...
    def knows(self, word: str) -> bool: ...
    def pair_counts(self) -> list[PairCount]: ...
    @property
    def is_trained(self) -> bool: ...


def suggest(
    model: NextWordModel,
    text: str,
    history: list[str],
    beam_width: int = 4,
    candidates_per_step: int = 3,
    max_words: int = 8,
) -> Prediction: ...
```

- `predict` devolve só palavras que já vieram depois de `word` no histórico,
  em ordem de probabilidade, da maior para a menor. Com `prefix`, devolve só as
  que começam com ele.
- `knows` é verdadeiro só para palavras que já vieram antes de outra no
  histórico.
- `predict` devolve uma lista vazia se `knows(word)` é falso ou se o modelo não
  foi treinado. Ele nunca lança erro por causa disso.
- `unknown_word` em `Prediction` é verdadeiro quando a palavra de contexto não
  tem continuação conhecida.
- `pair_counts` devolve os pares em ordem de contagem, da maior para a menor.
- `suggest` com texto vazio devolve uma `Prediction` sem sugestões.

### API

Todas as rotas recebem e devolvem JSON, exceto `GET /`, que devolve a página.
Os nomes dos campos em JSON usam `snake_case`, iguais aos dos tipos.

**`POST /predict`** recebe o texto digitado:

```json
{ "text": "como iniciar" }
```

e devolve a previsão:

```json
{
  "context_word": "iniciar",
  "unknown_word": false,
  "next_word": {
    "candidates": [
      { "word": "uma", "probability": 0.42 },
      { "word": "o", "probability": 0.15 },
      { "word": "a", "probability": 0.10 }
    ],
    "others": 0.33
  },
  "suggestions": [
    {
      "typed": "como iniciar",
      "completion": "uma atividade da habilidade",
      "score": 0.085,
      "already_asked": true,
      "steps": [
        { "from_word": "iniciar", "word": "uma", "probability": 0.42 },
        { "from_word": "uma", "word": "atividade", "probability": 0.38 },
        { "from_word": "atividade", "word": "da", "probability": 0.61 },
        { "from_word": "da", "word": "habilidade", "probability": 0.87 }
      ]
    }
  ],
  "history": { "total_questions": 18, "total_pairs": 74 }
}
```

`next_word` é `null` quando não há previsão: texto vazio, histórico vazio ou
palavra sem continuação conhecida.

**`POST /search`** recebe a pergunta enviada:

```json
{ "question": "como iniciar uma atividade da habilidade" }
```

salva a pergunta, treina o modelo de novo e devolve:

```json
{
  "answer": {
    "question": "Como iniciar uma atividade da habilidade?",
    "text": "Abra o Objetivo, escolha a Habilidade e toque em Continuar..."
  },
  "learned_pairs": [
    { "from_word": "como", "to_word": "iniciar" },
    { "from_word": "iniciar", "to_word": "uma" }
  ],
  "history": { "total_questions": 19, "total_pairs": 79 }
}
```

`answer` é `null` quando a pergunta não está no FAQ. A pergunta é salva mesmo
assim.

**`GET /history`** devolve o histórico:

```json
{
  "total_questions": 19,
  "total_pairs": 79,
  "questions": [
    {
      "text": "como iniciar uma atividade da habilidade",
      "count": 3,
      "last_sent_at": "2026-11-29T19:42:00-03:00"
    }
  ],
  "pairs": [
    { "from_word": "como", "to_word": "iniciar", "count": 9 }
  ]
}
```

As perguntas vêm da mais recente para a mais antiga. Os pares vêm do mais
frequente para o menos frequente.

**`POST /examples`** não recebe nada. Acrescenta as perguntas de
`data/seed_history.json` ao histórico, treina o modelo e devolve o mesmo
`history` resumido de `/predict`.

**`POST /reset`** não recebe nada. Apaga o histórico e o modelo e devolve o
`history` resumido com zero perguntas e zero pares.

### Erros

- Corpo inválido ou campo faltando: código 400 com
  `{ "error": "mensagem" }`.
- Pergunta vazia em `/search`: código 400. Ela não é salva.
- Erro inesperado: código 500 com a mesma forma.

### Exemplos para desenvolvimento

`tests/fixtures/predict.json` e `tests/fixtures/history.json` guardam respostas
de exemplo no formato acima. Eles servem para três coisas:

- as rotas falsas do primeiro dia devolvem esses arquivos;
- a página pode ser feita antes de o modelo existir;
- os testes do servidor comparam a forma das respostas reais com a dos
  exemplos.

## Servidor

`app.py` só recebe a requisição, chama `storage.py` e a previsão, e devolve
JSON. Nenhuma regra do modelo fica nas rotas.

Ao iniciar, o servidor lê `instance/history.json` e treina o modelo. A cada
`/search`, `/examples` ou `/reset`, ele grava o histórico e treina de novo. Com
um histórico pequeno, o treino leva milissegundos.

O servidor atende uma pessoa por vez na demonstração. Por isso não há controle
de acesso simultâneo ao arquivo de histórico.

### Armazenamento

`storage.py` é o único lugar que lê e grava arquivos.

**`instance/history.json`** guarda cada envio, inclusive as repetições:

```json
{
  "questions": [
    { "text": "como iniciar uma atividade da habilidade", "sent_at": "2026-11-29T19:42:00-03:00" }
  ]
}
```

O modelo é treinado com todos os envios. Uma pergunta enviada três vezes conta
três vezes nos pares. As contagens de `/history` são calculadas a partir deste
arquivo.

**`data/faq.json`** é uma lista de perguntas e respostas:

```json
[
  {
    "question": "Como iniciar uma atividade da habilidade?",
    "answer": "Abra o Objetivo, escolha a Habilidade e toque em Continuar..."
  }
]
```

A resposta é encontrada quando a pergunta enviada, normalizada, é igual à
pergunta do FAQ normalizada.

**`data/seed_history.json`** é uma lista com cerca de 15 perguntas:

```json
["como iniciar uma atividade da habilidade", "como ver meu progresso"]
```

## Página

A página segue as telas da página "🔍 Word Prediction" do arquivo
"Shifu (copiar)" no Penpot, no desktop e no celular.

- `templates/base.html` tem a estrutura comum e o cabeçalho com o logotipo e o
  botão "Histórico".
- `templates/index.html` tem a busca, o painel "Por dentro do modelo", o painel
  de histórico e o diálogo de confirmação.
- `static/tokens.css` define as variáveis do design system: cores, fontes,
  espaçamentos, raios e bordas. Os outros arquivos CSS usam só essas
  variáveis, nunca valores soltos.
- `static/api.js` é o único arquivo que chama o servidor. Os outros scripts
  usam as funções dele.

### Comunicação entre os scripts

Os scripts conversam por eventos do navegador, para que cada um possa ser
feito por uma pessoa diferente.

- `search.js` dispara `prediction:updated` com a resposta de `/predict` e
  `question:sent` com a resposta de `/search`.
- `inspector.js` escuta esses dois eventos e redesenha o painel.
- `history.js` escuta `question:sent` para atualizar o contador e dispara
  `history:reset` depois de zerar o histórico.
- `search.js` escuta `history:reset` para limpar a busca e mostrar o estado
  "Sem histórico".
- Clicar numa pergunta do histórico dispara `history:question-selected` com o
  texto. `search.js` coloca esse texto no campo.

### Chamadas ao servidor

`search.js` chama `/predict` 150 milissegundos depois da última letra
digitada. Se uma resposta antiga chegar depois de uma nova, ela é descartada.

### Celular

A mesma página serve o desktop e o celular. Abaixo de 640 px de largura, que é
o limite do design system:

- os blocos ficam um embaixo do outro;
- a próxima palavra vira um botão abaixo do campo, no lugar do texto em cinza e
  da tecla Tab;
- o painel de histórico abre em tela cheia.

## Testes

- **Texto, modelo e sugestões:** testes de unidade em Python puro.
- **Servidor:** testes com o cliente de testes do Flask, usando uma pasta
  temporária no lugar de `instance/`. Eles conferem os códigos de resposta e a
  forma do JSON contra os exemplos de `tests/fixtures/`.
- **Página:** conferida à mão contra as telas do Penpot, seguindo o roteiro de
  demonstração no desktop e no celular.

## Comandos

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
flask --app app run --debug
pytest
```

## Pendências

- Não há tela para uma pergunta enviada que não está no FAQ. A pergunta é
  salva, mas a página ainda não tem um estado desenhado para "sem resposta".
