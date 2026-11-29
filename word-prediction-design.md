# Design: previsão de palavras na busca do Shifu

Trabalho do grupo Control Alt Del para a disciplina de Processamento de
Linguagem Natural.

A aplicação é uma busca no FAQ do Shifu que prevê o que a pessoa vai perguntar
enquanto ela digita. A previsão usa um modelo Naive Bayes Multinomial treinado
com o histórico de perguntas. A busca começa sem histórico e melhora a cada
pergunta enviada.

## Objetivo

O professor pediu uma busca que começa zerada e, conforme a pessoa usa, prevê o
que ela vai digitar. A ideia é dizer: "dado que você está escrevendo isso,
provavelmente você vai perguntar isso aqui".

O ponto de partida é o exemplo `applications/user_interaction_prediction.ipynb`
do repositório do professor. O material de apoio é a seção 3 do texto TC.18,
sobre Naive Bayes.

## Modelo

O modelo segue o exemplo do professor.

1. Cada pergunta do histórico é dividida em palavras.
2. As palavras viram pares "palavra atual → palavra seguinte". Em "como gerar
   uma trilha", os pares são "como → gerar", "gerar → uma" e "uma → trilha".
3. A palavra atual é codificada com `OneHotEncoder`, um vetor com uma posição
   por palavra conhecida.
4. A palavra seguinte é codificada com `LabelEncoder`, que transforma cada
   palavra num número de classe.
5. Um `MultinomialNB` aprende qual palavra costuma vir depois de cada uma.
6. `predict_proba` devolve a probabilidade de cada palavra candidata.

O codificador usa `handle_unknown="ignore"`. Assim, uma palavra que nunca
apareceu no histórico não quebra a previsão.

O texto é normalizado antes do treino e da previsão: letras minúsculas e espaços
extras removidos. A pontuação no fim da pergunta também é removida.

O modelo é treinado de novo a cada pergunta enviada. Com um histórico pequeno,
isso é rápido o bastante.

## Interface

A interface imita a busca do Google. Há uma caixa de texto e, logo abaixo, uma
lista de perguntas completas sugeridas.

```
┌────────────────────────────────────────────┐
│ 🔍 como gerar ▌                            │
├────────────────────────────────────────────┤
│ 🔍 como gerar **uma trilha de estudos**    │
│ 🔍 como gerar **uma revisão**              │
│ 🔍 como gerar **uma dica de estudo**       │
│ 🔍 como gerar **meu certificado**          │
└────────────────────────────────────────────┘
```

### Comportamento

- **Sem histórico:** a aplicação sempre começa vazia, como o professor pediu. A
  lista não aparece e a página mostra "Ainda não há histórico", com o botão
  "Carregar perguntas de exemplo".
- **Perguntas de exemplo:** o botão lê umas 15 perguntas de
  `data/seed_history.json`, salva-as no histórico e treina o modelo. Elas servem
  para a demonstração não depender de digitar muitas perguntas à mão.
- **Durante a digitação:** a lista é atualizada a cada letra.
- **Destaque:** o que a pessoa digitou aparece normal. O trecho previsto aparece
  em negrito.
- **Teclado:** as setas navegam pela lista, Enter escolhe a sugestão e Esc fecha
  a lista.
- **Envio:** a página mostra a resposta do FAQ, se houver uma. A pergunta entra
  no histórico e o modelo é treinado de novo.
- **Palavra desconhecida:** se a última palavra nunca apareceu, a página mostra
  "palavra nova, sem previsão".
- **Próxima palavra:** a palavra mais provável aparece em cinza logo depois do
  cursor. A tecla Tab aceita essa palavra.
- **Botão "Histórico":** fica no topo da página e mostra quantas perguntas o
  histórico tem. Ele abre o painel de histórico.

### Painel "por dentro do modelo"

O painel fica à direita da busca e explica a sugestão em destaque. Isso deixa
claro na apresentação que a lista vem do Naive Bayes, não de uma lista fixa.

- **Disputa do primeiro passo:** mostra as três palavras mais prováveis depois
  da última palavra digitada, com a probabilidade de cada uma. A vencedora fica
  destacada com o rótulo "mais provável". Uma linha diz quanto somam as outras
  palavras, para mostrar que as probabilidades somam 1.
- **Como a frase foi montada:** mostra cada passo com o seu contexto, como
  "gerar → uma 0,42" e "uma → trilha 0,38". Cada probabilidade depende só da
  palavra anterior, então os passos não são comparados entre si.
- **Nota da frase:** a multiplicação das probabilidades dos passos.

### Painel de histórico

O botão "Histórico" abre um painel lateral à direita, por cima da busca. O
painel tem duas abas.

- **Perguntas:** as perguntas enviadas, da mais recente para a mais antiga, com
  quantas vezes cada uma foi enviada e quando. Clicar numa pergunta coloca-a na
  busca.
- **Pares:** os pares de palavras aprendidos, do mais frequente para o menos
  frequente, com quantas vezes cada par apareceu. Essa aba mostra de onde saem
  as probabilidades. O modelo transforma as contagens em probabilidades com
  suavização, então os números não são uma divisão direta.

O botão "Zerar histórico" fica no rodapé do painel, perto do que ele apaga. Ele
apaga as perguntas e o modelo e pede confirmação antes. A busca volta ao estado
vazio, não às perguntas de exemplo. Assim a demonstração pode ser repetida do
zero quantas vezes for preciso.

### Celular

No celular, a tela tem 390 px de largura e os blocos ficam um embaixo do outro.

- **Próxima palavra:** como não há tecla Tab, a palavra mais provável aparece num
  botão logo abaixo do campo, com a sua probabilidade. Tocar nele acrescenta a
  palavra à busca.
- **Sugestões:** a lista não mostra o rótulo "Do histórico" nem as dicas de
  teclado. O ícone de relógio continua marcando as perguntas do histórico.
- **Painel "por dentro do modelo":** fica abaixo da lista, e a página rola.
- **Histórico:** abre como uma folha de tela cheia, com as mesmas abas e o mesmo
  rodapé do desktop.

### Telas no Penpot

As telas estão na página "🔍 Word Prediction" do arquivo "Shifu (copiar)". O
grupo "Busca / Previsão de palavras" tem as telas desktop, e o grupo "Busca /
Previsão de palavras / Mobile", logo abaixo, tem as telas de celular. Os dois
grupos têm os mesmos seis estados:

- Sugestões;
- Sem histórico;
- Palavra nova;
- Resposta enviada;
- Histórico, aba Perguntas;
- Histórico, aba Pares.

## Geração das sugestões

### Várias perguntas completas

O modelo prevê uma palavra por vez. Para montar uma lista de perguntas
completas, a aplicação usa busca em feixe. O nome vem de guardar só um "feixe"
com os melhores caminhos, em vez de testar todas as combinações.

1. Pegar as três palavras mais prováveis depois da última palavra digitada.
2. Para cada uma, pegar de novo as três mais prováveis, e assim por diante.
3. Dar a cada frase uma nota: a multiplicação das probabilidades de cada passo.
4. Guardar só as quatro frases de nota mais alta a cada passo.
5. Mostrar as frases finais em ordem de nota.

### Regras de parada

O modelo olha só a última palavra, então os erros se acumulam a cada passo. Ele
também pode entrar em repetição, como "de comida de comida". Três regras
reduzem esse risco:

- A frase para ao chegar a oito palavras previstas.
- A frase para quando uma palavra se repetiria nela.
- A frase para quando a palavra atual não tem nenhuma palavra seguinte no
  histórico.

### Preferência pelo histórico

Se uma frase montada coincidir com o começo de uma pergunta real do histórico, a
aplicação mostra a pergunta real. Isso evita frases que ninguém digitou.

### Palavra incompleta

Se o texto não termina com espaço, a última palavra está incompleta. Em "como
gerar u", o modelo prevê a partir de "gerar" e mantém só as palavras que
começam com "u".

Se o texto termina com espaço, a última palavra está completa e o modelo prevê
a partir dela.

## Arquitetura

A aplicação usa Flask com uma página HTML simples. É o mesmo formato do chatbot
do professor, em `applications/chatbot`.

### Rotas

- `GET /`: devolve a página da busca.
- `POST /predict`: recebe o texto digitado. Devolve a lista de sugestões, com as
  probabilidades de cada palavra e a nota de cada frase.
- `POST /search`: recebe a pergunta enviada. Devolve a resposta do FAQ, salva a
  pergunta no histórico e treina o modelo de novo.
- `GET /history`: devolve as perguntas do histórico, com quantas vezes e quando
  foram enviadas, e os pares de palavras com as suas contagens.
- `POST /examples`: carrega as perguntas de `data/seed_history.json` no
  histórico e treina o modelo de novo.
- `POST /reset`: apaga o histórico e o modelo.

### Dados

- **Histórico:** um arquivo JSON com as perguntas enviadas e o momento de cada
  envio.
- **FAQ:** um arquivo JSON com perguntas e respostas sobre o Shifu, como trilhas,
  exercícios, revisões e conteúdos.

Não há banco de dados. Para um trabalho desse tamanho, arquivos bastam.

### Separação do código

- **Modelo:** treino, previsão da próxima palavra e busca em feixe. Não depende
  do Flask, para poder ser testado sozinho.
- **Serviço:** lê e grava o histórico e o FAQ e chama o modelo.
- **Rotas:** recebem as requisições e devolvem JSON.
- **Página:** HTML, CSS e JavaScript da caixa de busca e da lista de sugestões.

## Roteiro de demonstração

1. Zerar o histórico e mostrar que não há sugestões.
2. Enviar duas ou três perguntas parecidas, como "como gerar uma trilha de
   estudos", e mostrar as primeiras sugestões aparecendo.
3. Carregar as perguntas de exemplo e mostrar as sugestões ficando melhores com
   mais histórico.
4. Digitar "como gerar" e mostrar a lista de sugestões, com o painel de
   probabilidades.
5. Abrir o histórico e mostrar, na aba Pares, as contagens que geram as
   probabilidades.
6. Enviar uma pergunta nova e mostrar as probabilidades mudando.
7. Digitar uma palavra que nunca apareceu e mostrar a mensagem de palavra nova.

## Limites conhecidos

- O modelo olha só a última palavra. Em "pizza são josé", ele não sabe que
  "pizza" veio antes.
- Naive Bayes trata as palavras como independentes. Ele ignora contexto, ordem
  e sentido, como diz o texto TC.18.
- Com pouco histórico, o scikit-learn avisa que há classes demais para poucos
  exemplos. O aviso tende a sumir com um histórico maior.
- A resposta do FAQ depende de a pergunta enviada coincidir com uma pergunta
  cadastrada. A previsão ajuda a pessoa a chegar a uma pergunta conhecida, mas
  não entende o sentido da pergunta.
