# Shifu · Busca semântica com previsão de palavras

Trabalho de Processamento de Linguagem Natural do grupo Control Alt Del. A
busca encontra os conteúdos de ajuda do Shifu pelo sentido das palavras, com
word2vec. Enquanto a pessoa digita, um modelo Naive Bayes Multinomial sugere a
pergunta completa. Os dois modelos aprendem com as perguntas enviadas.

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

As rotas ainda são falsas. Elas devolvem os exemplos de `tests/fixtures/`,
para que a página possa ser feita antes do modelo existir.

- `/predict` devolve as sugestões de exemplo para qualquer texto que termine
  com uma palavra conhecida, como "como iniciar ".
- Uma palavra que não está nos exemplos, como "como dançar ", devolve o estado
  "Sem continuação conhecida".
- `/search` devolve os resultados de exemplo. Uma pergunta sem nenhuma palavra
  dos exemplos, como "qual o preço da assinatura", devolve o estado "Nenhum
  conteúdo parecido".
- "Zerar histórico" deixa o histórico vazio, e "Carregar perguntas de exemplo"
  traz os exemplos de volta. Assim dá para ver o estado "Sem histórico".
- O servidor ignora a palavra incompleta e não muda as sugestões conforme o
  texto. Isso só acontece com o modelo real.

A pessoa 1 troca as rotas falsas pelas reais sem mudar o formato das
respostas. Os testes de `tests/test_contracts.py` conferem esse formato.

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
