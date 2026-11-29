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

- **Sem histórico:** a lista não aparece. A página mostra "Ainda não há
  histórico".
- **Durante a digitação:** a lista é atualizada a cada letra.
- **Destaque:** o que a pessoa digitou aparece normal. O trecho previsto aparece
  em negrito.
- **Teclado:** as setas navegam pela lista, Enter escolhe a sugestão e Esc fecha
  a lista.
- **Envio:** a página mostra a resposta do FAQ, se houver uma. A pergunta entra
  no histórico e o modelo é treinado de novo.
- **Palavra desconhecida:** se a última palavra nunca apareceu, a página mostra
  "palavra nova, sem previsão".
- **Contador:** a página mostra quantas perguntas e quantos pares de palavras
  formam o histórico.

### Painel "por dentro do modelo"

Ao passar o mouse sobre uma sugestão, um painel mostra a probabilidade de cada
palavra prevista e a nota final da frase. Isso deixa claro na apresentação que a
lista vem do Naive Bayes, não de uma lista fixa.

### Botão "zerar histórico"

O botão apaga o histórico e o modelo. Ele serve para mostrar ao vivo a busca
começando do zero.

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
- `POST /reset`: apaga o histórico e o modelo.

### Dados

- **Histórico:** um arquivo JSON com as perguntas enviadas.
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
2. Enviar quatro ou cinco perguntas parecidas, como "como gerar uma trilha de
   estudos".
3. Digitar "como gerar" e mostrar a lista de sugestões, com o painel de
   probabilidades.
4. Enviar uma pergunta nova e mostrar as probabilidades mudando.
5. Digitar uma palavra que nunca apareceu e mostrar a mensagem de palavra nova.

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
