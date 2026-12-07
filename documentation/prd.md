# Design: busca semântica com previsão de palavras no Shifu

Trabalho do grupo Control Alt Del para a disciplina de Processamento de
Linguagem Natural.

A aplicação é uma busca nos conteúdos de ajuda do Shifu. Ela tem dois modelos:

- **Busca semântica com word2vec:** encontra os conteúdos pelo sentido das
  palavras, mesmo quando a pergunta usa palavras diferentes das do conteúdo.
- **Previsão de palavras com Naive Bayes Multinomial:** prevê o que a pessoa
  vai perguntar enquanto ela digita.

Os dois aprendem com as perguntas enviadas. A busca começa sem histórico e
melhora a cada pergunta.

## Objetivo

O pedido do professor para o grupo é: "Criar uma interface de busca semântica
de conteúdo, usando word2vec, mas que faça uso de previsão de palavras usando
multinomial ou naive bayes. Alimentar a base conforme é utilizada pelos
usuários."

Na aula, ele explicou a previsão assim: a busca começa zerada e, conforme a
pessoa usa, diz "dado que você está escrevendo isso, provavelmente você vai
perguntar isso aqui".

Os pontos de partida são dois exemplos do repositório do professor:

- `applications/semantic_search.ipynb`, para a busca com word2vec;
- `applications/user_interaction_prediction.ipynb`, para a previsão com Naive
  Bayes.

O material de apoio é a seção 3 do texto TC.18, sobre Naive Bayes.

## Busca semântica com word2vec

O word2vec transforma cada palavra num vetor de números. Palavras que aparecem
em contextos parecidos ficam com vetores parecidos. Assim, "tarefa" pode ficar
perto de "atividade", e "programação" perto de "código".

A busca segue o exemplo do professor, com duas diferenças: compara a pergunta
inteira em vez de uma palavra só, e compara com cada conteúdo em vez de com o
nome de cada categoria.

1. O modelo `Word2Vec` do gensim é treinado com os textos dos conteúdos e com
   as perguntas do histórico. Cada frase é uma lista de palavras normalizadas.
   Uma pergunta enviada várias vezes entra no treino uma vez só, para que a
   repetição não mude o sentido das suas palavras.
2. A pergunta enviada perde as palavras comuns, como "como", "o" e "uma". Elas
   aparecem em tudo e deixariam todas as perguntas parecidas.
3. A pergunta vira a média dos vetores das palavras que sobraram e que o modelo
   conhece.
4. Cada conteúdo vira a média dos vetores das palavras do seu título e do seu
   texto, também sem as palavras comuns.
5. A semelhança entre a pergunta e cada conteúdo é o cosseno entre os dois
   vetores. Ela vai de −1 a 1, e quanto maior, mais parecido.
6. A busca mostra os três conteúdos mais parecidos que passam da semelhança
   mínima de 0,30.

Uma palavra que o word2vec nunca viu não tem vetor e fica fora da média. Se
nenhuma palavra da pergunta é conhecida, não há resultado.

### Aprender com o uso

Cada pergunta enviada entra no histórico. Depois disso, a aplicação treina de
novo os dois modelos:

- o word2vec aprende as palavras novas e os contextos em que elas aparecem;
- o Naive Bayes aprende os pares novos de palavras.

Assim, uma palavra que hoje é desconhecida passa a ter vetor depois de aparecer
em algumas perguntas.

## Previsão com Naive Bayes

A previsão segue o exemplo do professor.

1. Cada pergunta do histórico é dividida em palavras.
2. As palavras viram pares "palavra atual → palavra seguinte". Em "como iniciar
   uma atividade", os pares são "como → iniciar", "iniciar → uma" e
   "uma → atividade".
3. A palavra atual é codificada com `OneHotEncoder`, um vetor com uma posição
   por palavra conhecida.
4. A palavra seguinte é codificada com `LabelEncoder`, que transforma cada
   palavra num número de classe.
5. Um `MultinomialNB` aprende qual palavra costuma vir depois de cada uma.
6. `predict_proba` devolve a probabilidade de cada palavra candidata.

### Candidatas só entre pares vistos

O `MultinomialNB` usa suavização. Ela soma 1 a todas as contagens, então nenhuma
palavra fica com probabilidade zero. No exemplo do professor, depois de "pizza"
o modelo dá 0,07 para "josé", embora ninguém tenha digitado "pizza josé".

Por isso, as candidatas depois de uma palavra são só as palavras que já vieram
depois dela no histórico. O Naive Bayes dá a probabilidade de cada uma, e elas
aparecem da mais provável para a menos provável. Sem esse filtro, a terceira
sugestão de cada passo costuma ser um par inventado.

### Palavra sem continuação conhecida

O modelo só conhece como palavra atual as palavras que já vieram antes de
outra. Uma palavra que só aparece no fim das perguntas, como "habilidade" em
"como adicionar uma habilidade", não tem continuação conhecida, mesmo estando
no histórico.

Antes de prever, a aplicação confere se o modelo conhece a palavra. Se não
conhece, não há previsão. Ela não confia só no `handle_unknown="ignore"` do
codificador: com ele, uma palavra desconhecida vira um vetor zerado, e o modelo
devolve as palavras mais frequentes do histórico em vez de nenhuma.

O texto é normalizado antes do treino e da previsão: letras minúsculas, sem
pontuação e sem espaços repetidos. Os acentos ficam, porque "é" e "e" são
palavras diferentes.

O modelo é treinado de novo a cada pergunta enviada. Com um histórico pequeno,
isso é rápido o bastante.

## Interface

A interface imita a busca do Google. Há uma caixa de texto e, logo abaixo, uma
lista de perguntas completas sugeridas. Depois do envio, a lista dá lugar aos
conteúdos encontrados.

```
┌────────────────────────────────────────────────┐
│ 🔍 como iniciar ▌                               │
├────────────────────────────────────────────────┤
│ 🔍 como iniciar **uma atividade da habilidade** │
│ 🔍 como iniciar **uma atividade de código**     │
│ 🔍 como iniciar **o diagnóstico**               │
│ 🔍 como iniciar **a avaliação**                 │
└────────────────────────────────────────────────┘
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
- **Envio:** Enter ou o botão "Buscar" envia a pergunta. A página mostra os
  conteúdos encontrados, a pergunta entra no histórico e os dois modelos são
  treinados de novo.
- **Sem continuação conhecida:** se a última palavra nunca veio antes de outra
  no histórico, a página mostra "Sem continuação conhecida".
- **Já perguntada:** uma sugestão igual a uma pergunta do histórico ganha o
  rótulo "Já perguntada" e o ícone de relógio. A frase continua sendo a que o
  modelo montou.
- **Próxima palavra:** a palavra mais provável aparece em cinza logo depois do
  cursor. A tecla Tab aceita essa palavra.
- **Botão "Histórico":** fica no topo da página e mostra quantas perguntas o
  histórico tem. Ele abre o painel de histórico.

### Resultados da busca

Depois do envio, a lista de sugestões some, e no lugar dela aparecem os
conteúdos encontrados.

- **Contagem:** uma linha diz quantos conteúdos parecidos foram encontrados.
- **Cartão de cada conteúdo:** a categoria, a semelhança com a pergunta, o
  título e o começo do texto. Os cartões vêm do mais parecido para o menos
  parecido.
- **Aviso de aprendizado:** uma linha em jade diz que a pergunta foi salva e
  que os dois modelos foram treinados de novo.
- **Nenhum conteúdo parecido:** quando nenhum conteúdo passa da semelhança
  mínima, a página mostra "Nenhum conteúdo parecido" e sugere tentar outras
  palavras. A pergunta é salva mesmo assim, porque ela ensina palavras novas
  ao word2vec.

### Painel "por dentro do modelo"

O painel fica à direita da busca e explica a sugestão em destaque. Isso deixa
claro na apresentação que a lista vem do Naive Bayes, não de uma lista fixa.

- **Disputa do primeiro passo:** mostra as três palavras mais prováveis entre as
  que já vieram depois da última palavra digitada, com a probabilidade de cada
  uma. A vencedora fica destacada com o rótulo "mais provável". Uma linha diz
  quanto sobra para o resto do vocabulário, que é a parte espalhada pela
  suavização e pelas outras continuações. Assim fica visível que as
  probabilidades somam 1.
- **Como a frase foi montada:** mostra cada passo com o seu contexto, como
  "iniciar → uma 0,42" e "uma → atividade 0,38". Cada probabilidade depende só da
  palavra anterior, então os passos não são comparados entre si.
- **Nota da frase:** a média geométrica das probabilidades dos passos.

Depois do envio, o painel passa a explicar a busca semântica:

- **Palavras da busca no word2vec:** cada palavra da pergunta, sem as palavras
  comuns, com a palavra mais parecida que o modelo conhece e a semelhança entre
  as duas, como "tarefa ≈ atividade 0,71". Uma palavra que o modelo nunca viu
  aparece como "palavra desconhecida".
- **Pares aprendidos com a pergunta:** os pares que o Naive Bayes acabou de
  aprender.
- **Explicação:** uma frase diz que a pergunta vira a média dos vetores das suas
  palavras e que cada conteúdo é comparado com ela pelo cosseno.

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
apaga as perguntas e o modelo. A busca volta ao estado vazio, não às perguntas
de exemplo. Assim a demonstração pode ser repetida do zero quantas vezes for
preciso.

### Confirmação antes de zerar

O botão do rodapé não apaga nada sozinho. Ele abre um diálogo por cima do
painel, que escurece o resto da tela.

- **Título:** "Zerar o histórico?".
- **Texto:** diz quantas perguntas e quantos pares serão apagados e que o modelo
  deixa de prever até receber novas perguntas ou os exemplos. Uma linha menor
  avisa que a ação não pode ser desfeita.
- **Botões:** "Cancelar", com borda, e "Zerar histórico", preenchido com a cor
  `--danger` e com o ícone de lixeira. É a regra de ação destrutiva do design
  system: o botão que abre a confirmação nunca é preenchido, e só o botão final,
  dentro dela, usa `--danger`.
- **Desktop:** os botões ficam lado a lado, à direita.
- **Celular:** o diálogo ocupa a largura da tela com margens de 20 px, e os
  botões ficam um embaixo do outro, com "Zerar histórico" primeiro.
- **Fechar sem zerar:** "Cancelar", a tecla Esc ou um clique fora do diálogo.

### Celular

No celular, a tela tem 390 px de largura e os blocos ficam um embaixo do outro.

- **Próxima palavra:** como não há tecla Tab, a palavra mais provável aparece num
  botão logo abaixo do campo, com a sua probabilidade. Tocar nele acrescenta a
  palavra à busca.
- **Sugestões:** a lista não mostra o rótulo "Já perguntada" nem as dicas de
  teclado. O ícone de relógio continua marcando as frases já perguntadas.
- **Painel "por dentro do modelo":** fica abaixo da lista, e a página rola.
- **Histórico:** abre como uma folha de tela cheia, com as mesmas abas e o mesmo
  rodapé do desktop.

### Telas no Penpot

As telas estão na página "🔍 Word Prediction" do arquivo "Shifu (copiar)". O
grupo "Busca / Previsão de palavras" tem as telas desktop, e o grupo "Busca /
Previsão de palavras / Mobile", logo abaixo, tem as telas de celular. Os dois
grupos têm os mesmos oito estados:

- Sugestões;
- Sem histórico;
- Sem continuação;
- Resultados;
- Nenhum conteúdo parecido;
- Histórico, aba Perguntas;
- Histórico, aba Pares;
- Histórico, confirmar zerar.

## Geração das sugestões

### Várias perguntas completas

O modelo prevê uma palavra por vez. Para montar uma lista de perguntas
completas, a aplicação usa busca em feixe. O nome vem de guardar só um "feixe"
com os melhores caminhos, em vez de testar todas as combinações.

1. Pegar as três candidatas mais prováveis depois da última palavra digitada.
   Candidatas são só palavras que já vieram depois dela no histórico.
2. Para cada uma, pegar de novo as três candidatas mais prováveis, e assim por
   diante.
3. Dar a cada frase uma nota: a média geométrica das probabilidades de cada
   passo. É a multiplicação das probabilidades, elevada a 1 dividido pelo
   número de passos. Só a multiplicação favoreceria frases curtas, porque cada
   palavra a mais multiplica por mais um número menor que 1.
4. Guardar só as quatro frases de nota mais alta a cada passo.
5. Mostrar as frases finais em ordem de nota.

### Regras de parada

O modelo olha só a última palavra, então os erros se acumulam a cada passo. Ele
também pode entrar em repetição, como "da habilidade da habilidade". Três regras
reduzem esse risco:

- A frase para ao chegar a oito palavras previstas.
- A frase para quando uma palavra se repetiria nela.
- A frase para quando a palavra atual não tem continuação conhecida no
  histórico. Essa regra só funciona porque as candidatas vêm dos pares vistos:
  pela probabilidade do modelo, nenhuma palavra chega a zero.

### Frases já perguntadas

Toda sugestão é a frase que o modelo montou. A aplicação nunca troca essa frase
por uma pergunta do histórico, para que tudo o que aparece na lista venha do
Naive Bayes.

Quando a frase montada é igual a uma pergunta do histórico, ela só ganha o
rótulo "Já perguntada". Na apresentação, a explicação é: o Naive Bayes prevê
uma palavra, e a busca em feixe só repete essa previsão até formar a frase.

### Palavra incompleta

Se o texto não termina com espaço, a última palavra está incompleta. Em "como
iniciar u", o modelo prevê a partir de "iniciar" e mantém só as palavras que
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
- `POST /search`: recebe a pergunta enviada. Devolve os conteúdos mais
  parecidos e as palavras da pergunta no word2vec, salva a pergunta no
  histórico e treina os dois modelos de novo.
- `GET /history`: devolve as perguntas do histórico, com quantas vezes e quando
  foram enviadas, e os pares de palavras com as suas contagens.
- `POST /examples`: carrega as perguntas de `data/seed_history.json` no
  histórico e treina o modelo de novo.
- `POST /reset`: apaga o histórico e o modelo.

### Dados

- **Histórico:** um arquivo JSON com as perguntas enviadas e o momento de cada
  envio.
- **Conteúdos:** um arquivo JSON com cerca de 20 textos de ajuda do Shifu, cada
  um com título, categoria e texto. Os temas são Objetivos, Habilidades,
  Atividades, diagnóstico, avaliação, progresso, XP e o Mentor. Os textos
  precisam ter algumas frases, e não só uma linha, porque o word2vec aprende
  pouco com textos curtos.

Não há banco de dados. Para um trabalho desse tamanho, arquivos bastam.

### Separação do código

A separação do código, os contratos entre as partes e o formato de cada
resposta estão em `architecture.md`.

## Roteiro de demonstração

1. Zerar o histórico e mostrar que não há sugestões.
2. Enviar duas ou três perguntas parecidas, como "como iniciar uma atividade
   da habilidade", e mostrar as primeiras sugestões aparecendo.
3. Carregar as perguntas de exemplo e mostrar as sugestões ficando melhores com
   mais histórico.
4. Digitar "como iniciar" e mostrar a lista de sugestões, com o painel de
   probabilidades.
5. Abrir o histórico e mostrar, na aba Pares, as contagens que geram as
   probabilidades.
6. Enviar "como começo uma tarefa de programação" e mostrar que a busca acha a
   atividade de código, embora a pergunta não use as palavras "atividade" nem
   "código". No painel, mostrar "programação ≈ código". As outras palavras da
   pergunta também mostram a palavra mais parecida, mas esses pares mudam com
   o histórico, como explicado em "Limites conhecidos".
7. Mostrar que a pergunta nova também mudou as probabilidades da previsão.
8. Enviar uma pergunta sobre um assunto que não está nos conteúdos e mostrar
   "Nenhum conteúdo parecido".
9. Digitar uma palavra que nunca veio antes de outra e mostrar a mensagem
   "Sem continuação conhecida".

## Limites conhecidos

- O modelo olha só a última palavra. Em "como iniciar uma", ele prevê a partir
  de "uma" sem saber que "iniciar" veio antes.
- Naive Bayes trata as palavras como independentes. Ele ignora contexto, ordem
  e sentido, como diz o texto TC.18.
- Com pouco histórico, o scikit-learn avisa que há classes demais para poucos
  exemplos. O aviso tende a sumir com um histórico maior.
- O word2vec é treinado só com os conteúdos e as perguntas do Shifu. Com tão
  poucos textos, os vetores são instáveis: as semelhanças mudam entre um treino
  e outro, e palavras raras ficam perto de palavras sem relação. Por isso o
  treino usa uma semente fixa e muitas passadas pelos textos. Mesmo assim, a
  palavra mais parecida muda quando o histórico muda. Com os conteúdos atuais,
  "programação ≈ código" se mantém, mas "tarefa" pode ficar perto de
  "atividade" ou de "resolve", conforme as perguntas enviadas antes.
- A média dos vetores ignora a ordem das palavras. "Criar um objetivo" e
  "objetivo criar" ficam iguais.
- A semelhança mínima de 0,30 foi escolhida para a base de exemplo. Ela pode
  precisar de ajuste depois que a base de conteúdos estiver pronta.
