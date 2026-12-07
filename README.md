# Shifu · Busca semântica com previsão de palavras

Trabalho de Processamento de Linguagem Natural do grupo Control Alt Del. A
busca encontra os conteúdos de ajuda do Shifu pelo sentido das palavras, com
word2vec. Enquanto a pessoa digita, um modelo Naive Bayes Multinomial sugere a
pergunta completa. Os dois modelos aprendem com as perguntas enviadas.

## Integrantes

- João Gabriel Garcia
- Gabriel Oliveira
- João Pedro Carvalho
- Kauan Fonseca
- Thiago Martins

## Arquitetura

![Diagrama da arquitetura: os scripts do navegador chamam o servidor Flask por api.js, o app.py manda /predict para as sugestões com Naive Bayes e /search para o word2vec, e o storage.py lê e grava os arquivos de dados](documentation/assets/arquitetura.svg)

Os detalhes de cada parte estão em
[documentation/architecture.md](documentation/architecture.md).

## Documentos

- [documentation/prd.md](documentation/prd.md): comportamento e telas.
- [documentation/architecture.md](documentation/architecture.md): pastas,
  contratos e rotas.
- [documentation/plan.md](documentation/plan.md): divisão do trabalho entre as
  cinco pessoas.
- [documentation/design.md](documentation/design.md): design system do Shifu.

As telas estão no Penpot, na página "🔍 Word Prediction" do arquivo
"Shifu (copiar)".

## Como rodar

É preciso ter o Python 3.10 a 3.13. O `gensim` 4.4 não fornece wheel para
Python 3.14, e a instalação tenta compilar extensões nativas.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Para abrir a página em http://127.0.0.1:5000:

```bash
flask --app app run --debug
```

Para rodar os testes:

```bash
pytest
```

## Estado atual

As rotas usam os modelos reais. O servidor treina o Naive Bayes e o word2vec
ao iniciar e de novo a cada pergunta enviada, a cada "Carregar perguntas de
exemplo" e a cada "Zerar histórico".

- O histórico fica em `instance/history.json`, que não vai para o Git. Cada
  pessoa tem o seu.
- Na primeira vez, o histórico está vazio e a página mostra "Ainda não há
  histórico". "Carregar perguntas de exemplo" acrescenta as perguntas de
  `data/seed_history.json`.
- Para recomeçar a demonstração, use "Zerar histórico" no painel ou apague
  `instance/history.json` com o servidor parado.

### Como os modelos decidem

- **Palavra seguinte:** o Naive Bayes só sugere palavras que já vieram depois
  da palavra atual no histórico. No empate de probabilidade, vem antes a
  palavra mais frequente no histórico e, depois, a primeira em ordem
  alfabética.
- **Frase sugerida:** a busca em feixe dá a cada frase uma nota, que é a média
  geométrica das probabilidades dos passos. Assim, uma frase curta não vence
  só por multiplicar menos números.
- **Busca:** o word2vec treina com os conteúdos e com cada pergunta do
  histórico uma vez só, mesmo que ela tenha sido enviada várias vezes. A
  busca usa o modelo de antes da pergunta e mostra os conteúdos com
  semelhança de pelo menos 0,30.

### Mudar os conteúdos

Os conteúdos de ajuda ficam em `data/content.json`. O servidor só lê esse
arquivo ao iniciar, então é preciso reiniciá-lo depois de uma mudança. Para o
servidor reiniciar sozinho quando o arquivo mudar, rode:

```bash
flask --app app run --debug --extra-files data/content.json
```

### Exemplos de resposta

Os exemplos de `tests/fixtures/` não são mais usados pelas rotas. Eles mostram
o formato de cada resposta, e `tests/test_contracts.py` confere que as rotas
reais seguem esse formato.

Os exemplos são gerados por `tests/fixtures/generate.py`. Para mudar um
exemplo, mude esse arquivo e rode:

```bash
python -m tests.fixtures.generate
```

## Contratos

Os contratos permitem que cada pessoa trabalhe ao mesmo tempo sem esperar as
outras. Quem precisar mudar um deles fala antes com a pessoa 1, que avisa o
grupo.

- **Tipos:** `prediction/contracts.py`.
- **Funções:** as assinaturas de `prediction/model.py`,
  `prediction/suggestions.py` e `prediction/semantic.py`.
- **Respostas da API:** os exemplos de `tests/fixtures/`.
- **Visual:** as variáveis de `static/tokens.css`.
- **Chamadas e eventos da página:** `static/api.js`.
