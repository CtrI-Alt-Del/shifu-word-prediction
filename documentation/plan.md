# Plano de trabalho

O trabalho é dividido entre cinco pessoas. Cada pessoa é dona dos seus
arquivos, para que ninguém edite o arquivo de outra pessoa ao mesmo tempo.

A pessoa 1 entrega no primeiro dia o que os outros precisam para começar: a
estrutura de arquivos e os contratos. Depois disso, as cinco trabalham em
paralelo, e a pessoa 1 faz a busca semântica com word2vec.

O comportamento e as telas estão em `prd.md`. Os contratos, as pastas e as rotas
estão em `architecture.md`. As cores, fontes e espaçamentos estão em
`design.md`.

## Pessoas

Preencham o nome de cada pessoa ao lado do número.

- Pessoa 1: estrutura, contratos e busca semântica —
- Pessoa 2: Naive Bayes, dados e servidor —
- Pessoa 3: geração das sugestões —
- Pessoa 4: página de busca —
- Pessoa 5: painéis —

## Pessoa 1: estrutura, contratos e busca semântica

No primeiro dia, entrega o que as outras pessoas precisam para começar.

- Cria a estrutura de pastas de `architecture.md` com todos os arquivos, mesmo
  que vazios, para cada pessoa saber onde escrever.
- Escreve `requirements.txt`, a configuração do pytest e o `README.md` com os
  comandos para instalar, rodar e testar.
- **Contratos de código:** escreve os tipos de `prediction/contracts.py` e as
  assinaturas de `NextWordModel`, `suggest` e `SemanticSearch`, sem
  implementação.
- **Texto:** implementa `prediction/text.py`, com `normalize`, `tokenize`,
  `split_input` e `content_words`. Os dois modelos usam essas funções, então
  elas precisam existir antes do trabalho das outras pessoas.
- **Contratos de dados:** escreve `tests/fixtures/predict.json`,
  `tests/fixtures/search.json` e `tests/fixtures/history.json` no formato de
  `architecture.md`, e `tests/test_contracts.py`, que confere esse formato.
- **Rotas falsas:** escreve as seis rotas em `app.py` devolvendo os exemplos de
  `tests/fixtures/`. Isso libera as pessoas 4 e 5 no primeiro dia.
- **Contrato visual:** escreve `static/tokens.css`, com as variáveis do
  `design.md`, `static/base.css`, com o fundo, o cabeçalho e as colunas, e
  `templates/base.html`, com o cabeçalho, o logotipo e o botão "Histórico".
- **Chamadas ao servidor:** escreve `static/api.js`, com uma função para cada
  rota. As pessoas 4 e 5 usam essas funções e nunca chamam o servidor direto.
- **Página:** cria `templates/index.html` com uma área marcada para a busca e
  outra para os painéis e o diálogo. A pessoa 4 preenche a primeira e a pessoa
  5 a segunda.

Arquivos: a estrutura do projeto, `prediction/contracts.py`,
`prediction/text.py`, `tests/test_text.py`, `tests/test_contracts.py`,
`tests/fixtures/*.json`, `app.py` com as rotas falsas, `static/tokens.css`,
`static/base.css`, `static/api.js`,
`templates/base.html`, o esqueleto de `templates/index.html`,
`requirements.txt` e `README.md`.

Depois do primeiro dia, a pessoa 1 faz a busca semântica:

- Implementa `SemanticSearch` em `prediction/semantic.py`, seguindo o exemplo
  `semantic_search.ipynb` do professor: treina o `Word2Vec` do gensim com os
  conteúdos e as perguntas, transforma a pergunta e cada conteúdo na média dos
  vetores das suas palavras e compara os dois pelo cosseno.
- Devolve, para cada palavra da pergunta, a palavra mais parecida do
  vocabulário, que o painel mostra depois do envio.
- Ajusta a semelhança mínima com os conteúdos reais da pessoa 2.

Arquivos: `prediction/semantic.py` e `tests/test_semantic.py`.

A pessoa 1 também é a dona dos contratos. Quem precisar mudar um contrato fala
com ela, e ela avisa o grupo. No fim, ela cuida da integração e roda o roteiro
de demonstração de ponta a ponta.

## Pessoa 2: Naive Bayes, dados e servidor

- Implementa `NextWordModel` em `prediction/model.py`, seguindo o exemplo do
  professor: pares "palavra atual → palavra seguinte", `OneHotEncoder`,
  `LabelEncoder` e `MultinomialNB`.
- Guarda a contagem de cada par. As candidatas são só as palavras que já vieram
  depois da palavra atual, e a probabilidade de cada uma vem do modelo.
- Faz `knows` e `is_trained` funcionarem, para que uma palavra sem continuação
  ou um histórico vazio devolvam uma lista vazia em vez de um erro.
- Escreve cerca de 20 conteúdos de ajuda do Shifu em `data/content.json`, com
  título, categoria e um texto de três a seis frases. É deles que o word2vec
  aprende, então conteúdos do mesmo assunto devem repetir as palavras do
  assunto. Essa é a primeira entrega da pessoa 2, porque a pessoa 1 precisa
  dos conteúdos para ajustar a busca semântica.
- Escreve as cerca de 15 perguntas de exemplo em `data/seed_history.json`. As
  perguntas usam o vocabulário do Shifu, como "como iniciar uma atividade da
  habilidade" e "como criar um objetivo".
- Implementa `storage.py`: lê os conteúdos e grava cada envio em
  `instance/history.json` com o horário.
- Troca as rotas falsas de `app.py` por rotas que chamam os dois modelos, as
  sugestões e o armazenamento.

Arquivos: `prediction/model.py`, `storage.py`, `data/content.json`,
`data/seed_history.json`, as rotas reais em `app.py`, `tests/test_model.py` e
`tests/test_app.py`.

## Pessoa 3: geração das sugestões

É a frente de maior risco, porque a busca em feixe é a parte menos óbvia. Por
isso fica sozinha.

- Implementa `suggest` em `prediction/suggestions.py` com busca em feixe:
  largura 4, três candidatas por passo e no máximo oito palavras previstas.
- Para a frase quando uma palavra se repetiria ou quando a palavra atual não
  tem continuação conhecida.
- Usa a palavra incompleta só para filtrar o primeiro passo.
- Marca com `already_asked` a frase igual a uma pergunta do histórico, sem
  trocá-la pela pergunta.
- Devolve os passos de cada frase com o contexto, como "iniciar → uma 0,42", e
  as três candidatas do primeiro passo com quanto sobra para as outras.

Arquivos: `prediction/suggestions.py` e `tests/test_suggestions.py`.

Enquanto o modelo da pessoa 2 não fica pronto, os testes podem usar um modelo
falso com probabilidades fixas, desde que siga o contrato de `NextWordModel`.

## Pessoa 4: página de busca

- Faz o campo e a lista de sugestões no estilo do Google, com a parte prevista
  em negrito.
- Mostra a próxima palavra em cinza depois do cursor, aceita com a tecla Tab.
  No celular, ela vira um botão abaixo do campo.
- Faz a navegação por teclado: setas, Enter e Esc.
- Chama `/predict` 150 milissegundos depois da última letra e descarta
  respostas antigas que chegam atrasadas.
- Faz os estados "Sem histórico", com o botão "Carregar perguntas de exemplo",
  e "Sem continuação conhecida".
- Depois do envio, mostra os conteúdos encontrados, com a categoria, a
  semelhança, o título e o começo do texto, e o estado "Nenhum conteúdo
  parecido".
- Dispara os eventos `prediction:updated`, `question:sent` e
  `examples:loaded`, e escuta `history:reset` e `history:question-selected`.
- Usa só as variáveis de `tokens.css` e o cabeçalho de `base.html`.

Arquivos: a área da busca em `templates/index.html`, `static/search.js` e
`static/search.css`.

Telas no Penpot: Sugestões, Sem histórico, Sem continuação, Resultados e
Nenhum conteúdo parecido, no desktop e no celular.

## Pessoa 5: painéis

- Faz o painel "Por dentro do modelo". Durante a digitação, ele mostra as três
  candidatas do primeiro passo, os passos da frase e a nota. Depois do envio,
  mostra as palavras da pergunta no word2vec, com a mais parecida de cada uma,
  e os pares aprendidos. Ele escuta `prediction:updated` e `question:sent`.
- Faz o painel de histórico, com as abas Perguntas e Pares. Clicar numa
  pergunta dispara `history:question-selected`.
- Atualiza o contador do botão "Histórico" quando recebe `question:sent` ou
  `examples:loaded`.
- Faz o botão "Zerar histórico" e o diálogo de confirmação. Depois de zerar,
  dispara `history:reset`.
- No desktop, o histórico é um painel lateral. No celular, abre em tela cheia.
- Usa só as variáveis de `tokens.css`.

Arquivos: a área dos painéis em `templates/index.html`, `static/inspector.js`,
`static/history.js` e `static/panels.css`.

Telas no Penpot: Histórico com a aba Perguntas, Histórico com a aba Pares e
Histórico com a confirmação de zerar, no desktop e no celular. O painel "Por
dentro do modelo" aparece nas telas Sugestões, Resultados e Nenhum conteúdo
parecido.

## Todos: apresentação

Cada pessoa prepara os slides da sua parte. O professor escolhe na hora quem
apresenta, então todas as pessoas precisam saber explicar os dois modelos, não
só quem fez cada um.

## Ordem

1. **Primeiro dia, pessoa 1:** sobe a estrutura, os contratos, `text.py`, as
   rotas falsas, `tokens.css` e `api.js`. O grupo revisa os contratos junto,
   porque mudar depois afeta todo mundo.
2. **Em paralelo:** a pessoa 2 escreve primeiro os conteúdos e depois o Naive
   Bayes. A pessoa 1 faz a busca semântica e a pessoa 3 as sugestões. As
   pessoas 4 e 5 fazem as telas sobre as rotas falsas.
3. **Integração:** a pessoa 2 liga as rotas reais. A pessoa 1 roda o roteiro de
   demonstração de `prd.md` no desktop e no celular.
4. **Ensaio:** todos ensaiam a explicação dos dois modelos.

## Como conferir cada parte

- **Pessoas 1, 2 e 3:** `pytest` passa sem erros.
- **Pessoas 4 e 5:** a tela no navegador fica igual às telas do Penpot na
  página "🔍 Word Prediction" do arquivo "Shifu (copiar)", no desktop e no
  celular.
- **Todos:** o roteiro de demonstração funciona do começo ao fim.

## Pendências

Nenhuma no momento.
