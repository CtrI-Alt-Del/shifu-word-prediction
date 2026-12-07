# Arquitetura

Este documento descreve como a busca semântica com previsão de palavras é
construída: as
partes do sistema, onde fica cada arquivo, os contratos entre as partes e o
caminho de cada requisição.

O comportamento e as telas estão em `prd.md`. As cores, fontes e espaçamentos
estão em `design.md`. A divisão do trabalho entre as cinco pessoas está em
`plan.md`.

## Visão geral

A aplicação tem três camadas.

![Diagrama da arquitetura: os scripts do navegador chamam o servidor Flask por api.js, o app.py manda /predict para as sugestões com Naive Bayes e /search para o word2vec, e o storage.py lê e grava os arquivos de dados](assets/arquitetura.svg)

- **Modelos:** a busca semântica com word2vec, o modelo Naive Bayes e a
  geração das sugestões. É Python puro, sem Flask, para poder ser testado
  sozinho. Fica na pasta `prediction/`.
- **Servidor:** uma aplicação Flask que guarda o histórico, chama os modelos e
  devolve JSON.
- **Página:** HTML, CSS e JavaScript sem framework e sem etapa de build. O
  navegador chama o servidor a cada letra digitada.

```
Navegador                     Servidor Flask                 Modelos
─────────                     ──────────────                 ───────
search.js     ── /predict ──▶ app.py ──────────────────────▶ suggestions.py
inspector.js                    │                               │
history.js    ── /history ──▶   │                               ▼
              ── /search ───▶   │ ────────────────────────────▶ model.py
              ── /examples ─▶   │ ────────────────────────────▶ semantic.py
              ── /reset ────▶   │
                                └── storage.py ── history.json
                                                  content.json
                                                  seed_history.json
```

O servidor mantém os dois modelos na memória. Eles são treinados ao iniciar,
com os conteúdos e o histórico salvo, e treinados de novo a cada mudança no
histórico.

## Tecnologias

- Python 3.10 a 3.13.
- Flask para o servidor.
- scikit-learn e NumPy para o Naive Bayes, como no exemplo do professor.
- gensim para o word2vec, também como no exemplo do professor.
- pytest para os testes.
- HTML, CSS e JavaScript do navegador, sem bibliotecas.

## Estrutura de pastas

```
shifu-word-prediction/
├── app.py                    rotas Flask
├── storage.py                leitura e gravação do histórico e dos conteúdos
├── prediction/
│   ├── __init__.py
│   ├── contracts.py          tipos compartilhados entre as partes
│   ├── text.py               normalização e divisão do texto
│   ├── model.py              modelo Naive Bayes
│   ├── suggestions.py        busca em feixe e montagem das sugestões
│   └── semantic.py           busca semântica com word2vec
├── data/
│   ├── content.json          textos de ajuda do Shifu
│   └── seed_history.json     perguntas de exemplo
├── instance/
│   └── history.json          histórico salvo, criado ao rodar
├── templates/
│   ├── base.html             estrutura da página e cabeçalho
│   └── index.html            busca e painéis
├── static/
│   ├── tokens.css            variáveis do design system
│   ├── base.css              fundo, cabeçalho e colunas da página
│   ├── search.css            campo e lista de sugestões
│   ├── panels.css            painel do modelo, histórico e diálogo
│   ├── api.js                chamadas ao servidor
│   ├── search.js             campo, sugestões e teclado
│   ├── inspector.js          painel "Por dentro do modelo"
│   └── history.js            painel de histórico e "Zerar histórico"
├── tests/                    (com __init__.py, para o gerador de exemplos)
│   ├── fixtures/
│   │   ├── generate.py       gera os três exemplos abaixo
│   │   ├── predict.json      exemplo de resposta de /predict
│   │   ├── search.json       exemplo de resposta de /search
│   │   └── history.json      exemplo de resposta de /history
│   ├── test_contracts.py     forma dos exemplos e das respostas
│   ├── test_text.py
│   ├── test_model.py
│   ├── test_suggestions.py
│   ├── test_semantic.py
│   └── test_app.py
├── requirements.txt
├── pytest.ini
├── README.md
└── documentation/
    ├── prd.md            comportamento e telas
    ├── architecture.md   este documento
    ├── plan.md           divisão do trabalho
    └── design.md         design system do Shifu
```

A pasta `instance/` não vai para o Git. Cada pessoa tem o seu próprio histórico
local.

## Modelos

### Texto

`prediction/text.py` define como o texto é lido, para que os dois modelos
tratem as palavras do mesmo jeito.

- `normalize(text)` deixa o texto em minúsculas, remove a pontuação e junta os
  espaços repetidos. Os acentos ficam, porque "é" e "e" são palavras diferentes.
- `tokenize(text)` normaliza e divide o texto em palavras.
- `split_input(text)` separa o que a pessoa digitou em palavras completas e
  palavra incompleta. Se o texto termina com espaço, não há palavra incompleta.
  Em "como iniciar u", as completas são "como" e "iniciar", e a incompleta é "u".
- `content_words(words)` tira as palavras comuns, como "como", "o" e "uma".
  Só a busca semântica usa essa função. A previsão precisa das palavras comuns,
  porque elas fazem parte das perguntas.

### Naive Bayes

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
- A nota da frase é a média geométrica das probabilidades dos passos. A
  multiplicação pura favoreceria as frases curtas.
- No empate de nota, vem antes a frase com as palavras mais frequentes no
  histórico, da primeira para a última. Se ainda houver empate, vale a ordem
  alfabética.
- A sugestão é sempre a frase montada pelo modelo. Se ela é igual a uma
  pergunta do histórico, só recebe a marca `already_asked`.

### Busca semântica

`prediction/semantic.py` segue o exemplo `semantic_search.ipynb` do professor.

1. Junta as frases de treino: o título e cada frase do texto de cada conteúdo,
   mais as perguntas do histórico. Cada frase vira uma lista de palavras com
   `tokenize`. Cada pergunta entra uma vez só, mesmo que tenha sido enviada
   várias vezes. Sem isso, repetir uma pergunta puxaria as suas palavras umas
   para as outras e as afastaria dos conteúdos, até a busca não achar mais
   nada. O Naive Bayes continua contando as repetições.
2. Treina um `Word2Vec` do gensim com `vector_size=50`, `window=3`,
   `min_count=1`, `sg=1`, `epochs=100`, `seed=42` e `workers=1`. O `sg=1`
   escolhe o modo skip-gram, que se sai melhor com poucos textos. A semente
   fixa e um único processo fazem o treino dar sempre o mesmo resultado.
3. Calcula o vetor de cada conteúdo: a média dos vetores das palavras do título
   e do texto, depois de `content_words`. Antes da média, tira de cada vetor o
   vetor médio do vocabulário. Com poucos textos, todos os vetores têm uma
   parte em comum, e sem esse passo todas as semelhanças ficariam perto de
   0,95.
4. Na busca, calcula o vetor da pergunta do mesmo jeito, só com as palavras que
   o modelo conhece.
5. Compara a pergunta com cada conteúdo pelo cosseno e devolve os `k` mais
   parecidos com semelhança de pelo menos `min_similarity`.

Para cada palavra da pergunta, a busca também devolve a palavra mais parecida
do vocabulário, sem contar ela mesma e as palavras comuns, comparando os
vetores sem o vetor médio, como na busca. É isso que o painel
"Por dentro do modelo" mostra depois do envio.

Os conteúdos estão sempre no treino. Por isso a busca funciona mesmo com o
histórico vazio. Zerar o histórico só tira as perguntas do treino.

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


@dataclass(frozen=True)
class Content:
    id: str
    title: str
    category: str
    text: str


@dataclass(frozen=True)
class SearchResult:
    content_id: str
    title: str
    category: str
    text: str
    similarity: float


@dataclass(frozen=True)
class QueryWord:
    word: str
    known: bool
    nearest: str | None
    similarity: float | None


@dataclass(frozen=True)
class SearchOutcome:
    query_words: list[QueryWord]
    results: list[SearchResult]
```

O texto completo é a concatenação literal de `typed + completion`. `completion`
começa com espaço quando prevê uma palavra nova e sem espaço quando termina uma
palavra incompleta.

### Funções

```python
class NextWordModel:
    def fit(self, questions: list[str]) -> None: ...
    def predict(self, word: str, k: int = 3, prefix: str = "") -> list[Candidate]: ...
    def knows(self, word: str) -> bool: ...
    def frequency(self, word: str) -> int: ...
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


class SemanticSearch:
    def fit(self, contents: list[Content], questions: list[str]) -> None: ...
    def search(self, query: str, k: int = 3, min_similarity: float = MIN_SIMILARITY) -> SearchOutcome: ...
    def knows(self, word: str) -> bool: ...
    @property
    def is_trained(self) -> bool: ...
```

- `predict` devolve só palavras que já vieram depois de `word` no histórico,
  em ordem de probabilidade, da maior para a menor. Com `prefix`, devolve só as
  que começam com ele.
- No empate de probabilidade, `predict` põe antes a palavra mais frequente no
  histórico. Se ainda houver empate, vale a ordem alfabética.
- `frequency` conta quantas vezes a palavra aparece nas perguntas do histórico,
  em qualquer posição.
- `knows` é verdadeiro só para palavras que já vieram antes de outra no
  histórico.
- `predict` devolve uma lista vazia se `knows(word)` é falso ou se o modelo não
  foi treinado. Ele nunca lança erro por causa disso.
- `unknown_word` em `Prediction` é verdadeiro quando a palavra de contexto não
  tem continuação conhecida.
- `pair_counts` devolve os pares em ordem de contagem, da maior para a menor.
- `suggest` com texto vazio devolve uma `Prediction` sem sugestões.
- `search` devolve em `query_words` só as palavras que sobram depois de
  `content_words`, na ordem da pergunta.
- Em `QueryWord`, `nearest` e `similarity` são `null` quando `known` é falso.
- `search` devolve os resultados do mais parecido para o menos parecido. A
  lista fica vazia quando nenhuma palavra da pergunta é conhecida ou quando
  nenhum conteúdo chega a `min_similarity`.
- `MIN_SIMILARITY`, em `prediction/semantic.py`, é o único lugar do valor
  mínimo, hoje 0,30. O servidor passa esse valor para a página, que o mostra
  na mensagem sem resultados.
- As semelhanças de `SearchResult` e de `QueryWord` saem arredondadas para duas
  casas decimais. O filtro de `min_similarity` e a ordem usam o valor antes de
  arredondar.
- `knows` é verdadeiro para as palavras que o word2vec viu no treino.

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
      "completion": " uma atividade da habilidade",
      "score": 0.54,
      "already_asked": true,
      "steps": [
        { "from_word": "iniciar", "word": "uma", "probability": 0.42 },
        { "from_word": "uma", "word": "atividade", "probability": 0.38 },
        { "from_word": "atividade", "word": "da", "probability": 0.61 },
        { "from_word": "da", "word": "habilidade", "probability": 0.87 }
      ]
    }
  ],
  "history": { "total_questions": 18, "total_pairs": 29 }
}
```

`next_word` é `null` quando não há previsão: texto vazio, histórico vazio ou
palavra sem continuação conhecida.

**`POST /search`** recebe a pergunta enviada:

```json
{ "question": "como começo uma tarefa de programação" }
```

busca os conteúdos com o modelo atual, depois salva a pergunta, treina os dois
modelos de novo e devolve:

```json
{
  "results": [
    {
      "content_id": "atividade-de-codigo",
      "title": "Atividade de código",
      "category": "Atividades",
      "text": "Na atividade de código você resolve uma tarefa de programação...",
      "similarity": 0.81
    }
  ],
  "query_words": [
    { "word": "começo", "known": true, "nearest": "iniciar", "similarity": 0.58 },
    { "word": "tarefa", "known": true, "nearest": "atividade", "similarity": 0.71 },
    { "word": "programação", "known": true, "nearest": "código", "similarity": 0.76 }
  ],
  "learned_pairs": [
    { "from_word": "como", "to_word": "começo" },
    { "from_word": "começo", "to_word": "uma" }
  ],
  "history": { "total_questions": 19, "total_pairs": 34 }
}
```

A busca usa o modelo de antes da pergunta. Assim, o resultado mostra o que o
modelo já sabia, e a pergunta só ensina o modelo para as próximas buscas.

`results` fica vazio quando nenhum conteúdo é parecido o bastante. A pergunta é
salva mesmo assim. `learned_pairs` tem todos os pares da pergunta, inclusive os
que já existiam.

**`GET /history`** devolve o histórico:

```json
{
  "total_questions": 19,
  "total_pairs": 29,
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

`total_questions` conta todos os envios, inclusive as repetições, e é a soma
dos `count` das perguntas. `total_pairs` conta os pares diferentes, e é o
tamanho da lista `pairs`.

**`POST /examples`** não recebe nada. Acrescenta as perguntas de
`data/seed_history.json` ao histórico, treina os dois modelos e devolve o mesmo
`history` resumido de `/predict`.

**`POST /reset`** não recebe nada. Apaga o histórico e o Naive Bayes, treina
o word2vec só com os conteúdos e devolve o `history` resumido com zero
perguntas e zero pares.

### Erros

- Corpo inválido ou campo faltando: código 400 com
  `{ "error": "mensagem" }`.
- Pergunta vazia em `/search`: código 400. Ela não é salva.
- Erro inesperado: código 500 com a mesma forma.

### Exemplos para desenvolvimento

`tests/fixtures/predict.json`, `tests/fixtures/search.json` e
`tests/fixtures/history.json` guardam respostas de exemplo no formato acima.
Os três descrevem o mesmo histórico de exemplo e são gerados por
`tests/fixtures/generate.py`, para que os totais batam entre si. Eles serviram
para três coisas:

- as rotas falsas do primeiro dia devolviam esses arquivos;
- a página pôde ser feita antes de o modelo existir;
- os testes do servidor comparam a forma das respostas reais com a dos
  exemplos, e isso continua valendo.

## Servidor

`app.py` só recebe a requisição, chama `storage.py` e os modelos, e devolve
JSON. Nenhuma regra dos modelos fica nas rotas.

Ao iniciar, o servidor lê `data/content.json` e `instance/history.json` e
treina os dois modelos. A cada `/search`, `/examples` ou `/reset`, ele grava o
histórico e treina os dois de novo. Com a base pequena, o Naive Bayes treina em
milissegundos e o word2vec em menos de um segundo.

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

Os modelos são treinados com todos os envios. Uma pergunta enviada três vezes
conta três vezes nos pares. As contagens de `/history` são calculadas a partir deste
arquivo.

**`data/content.json`** é uma lista com cerca de 20 conteúdos de ajuda:

```json
[
  {
    "id": "atividade-de-codigo",
    "title": "Atividade de código",
    "category": "Atividades",
    "text": "Na atividade de código você resolve uma tarefa de programação..."
  }
]
```

O `id` é único e usa letras minúsculas, números e hífens. Cada texto tem de
três a seis frases. Conteúdos sobre o mesmo assunto devem repetir as palavras
do assunto em frases diferentes, porque é assim que o word2vec aprende quais
palavras são parecidas.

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
- `static/base.css` cuida do fundo, do cabeçalho e das duas colunas da
  página.
- `static/api.js` é o único arquivo que chama o servidor. Ele cria
  `window.shifuApi`, com uma função para cada rota, e `window.shifuEvents`,
  com os nomes dos eventos abaixo. Os outros scripts usam esses dois objetos.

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
- `search.js` dispara `examples:loaded` com a resposta de `/examples`.
  `history.js` escuta esse evento para atualizar o contador.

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

- **Texto, Naive Bayes, sugestões e busca semântica:** testes de unidade em
  Python puro. Os testes da busca usam conteúdos pequenos escritos no próprio
  teste e conferem a ordem dos resultados, não os números exatos.
- **Contratos:** `tests/test_contracts.py` confere se os exemplos de
  `tests/fixtures/` seguem os tipos de `prediction/contracts.py` e se as rotas
  devolvem respostas nesse formato.
- **Servidor:** `tests/test_app.py` testa o comportamento das rotas reais com
  o cliente de testes do Flask. Os testes de rota passam em `HISTORY_PATH` um
  arquivo numa pasta temporária, no lugar de `instance/history.json`.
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

Nenhuma no momento.
