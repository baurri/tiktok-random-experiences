# Panela do Quiabo: menos texto, mais visual

Pedido do criador: conteúdo feito por IA costuma **descrever demais**. Se a tela precisa explicar, algo
está errado. Intuitivo é sempre melhor. Esta nota tem as regras que guiaram a revisão de todos os textos
do jogo e, depois, a tabela de **antes → depois** de cada texto trocado ou removido.

Telas depois da revisão: `game-prototype/review/ux/` (360×740 e 412×915, mais os dois cartões em PNG).
Para gerar de novo: `game-prototype/review/ux/shoot.mjs`.

## O que os jogos de sucesso fazem (pesquisa rápida)

- **Suika Game**: não tem tutorial. A regra está na própria tela (a roda de evolução, a próxima fruta, a
  caixa). A interface fica nas bordas e o centro é só o jogo.
- **Threes / Candy Crush / Royal Match**: o tutorial é jogar. Um dedo animado mostra o gesto na peça de
  verdade e a frase tem duas ou três palavras. Royal Match usa animação para mostrar de onde vêm e para
  onde vão as coisas, no lugar de caixas de texto.
- **Block Blast / Suika no fim**: placar, recorde, jogar de novo. Quase nenhuma palavra.
- **Candy Crush**: os grandes momentos são uma palavra só ("Sweet!", "Divine!").
- **Wordle**: as regras cabem em poucas linhas e o compartilhamento é uma fileira de emojis sem spoiler.
- **UNO (e jogos de festa)**: a carta é o símbolo. Ninguém lê regra no meio da partida.
- Guias de onboarding (Apple, Roblox, Smashing Magazine, UX Planet): ensinar fazendo, frases curtas,
  dica no contexto quando a coisa aparece pela primeira vez, o resto depois. A maioria dos jogadores pula
  texto de tutorial (a estimativa citada é de 80 a 90%).
- Guias de rótulo de botão (Nielsen Norman, Splunk, KDE): um verbo ou um nome curto (1 a 3 palavras);
  ícone sozinho só quando ele é inconfundível (música, som, ajuda); senão, ícone com rótulo.

## As regras aplicadas

1. **A tela explica antes do texto.** Se uma frase é necessária para entender, o visual está fraco:
   melhore o visual (figura, seta, cor, animação) e corte a frase.
2. **Ensinar fazendo.** Tutorial = a mãozinha no gesto real + legenda de 1 a 3 palavras, uma ideia por
   vez ("Arraste", "Solte!", "Junte iguais", "Isso!").
3. **Dica só na hora em que a coisa aparece**, com a figura dela e no máximo 4 palavras (Maxixe, peça
   dourada, tampa, carta nova).
4. **Botão é verbo ou nome curto.** Nada de subtítulo explicando o botão; o subtítulo só vale se for
   número ou ícone (data, recorde, jogadores).
5. **Números e ícones no lugar de frases**: 63/80, 🔥🔥, 🏆 recorde, 🎯 meta, 👥 2–6, ♫ e 🔊.
6. **Uma palavra para os grandes momentos**: APITOU!, QUEIMOU!, COMPLETA!, PULA!, TROCA!
7. **Nada que não importa para quem joga**: robô, detalhes técnicos (formato de vídeo), slogan do tema,
   rodapé de protótipo, explicação de desempate.
8. **Nome só onde há pessoas.** Na Panela da Galera os nomes são o jogo; no solo o desafio não pede nome.
9. **Não repetir o que já se vê ou já se sabe**: "Tema de hoje" (o nome do tema já diz), "nova panela
   amanhã igual para todo mundo", "treinar esta panela" (a Panela livre está no menu), "Treino" em dois
   lugares.
10. **Jogo de festa não é RPG**: carta = símbolo grande + nome de uma palavra; dica de 2 a 4 palavras só
    nas Regras e no momento em que alguém ganha a carta; efeito = palavra grande + quem → quem.
11. **Compartilhar é curto e sem spoiler**: título, fileira de emojis, peça e pontos, link.
12. **Acessibilidade não perde nada**: onde o rótulo visível virou ícone, o `aria-label` continua
    descritivo (Música, Sons, Como jogar, "2 a 6 pessoas", "Trocar a cor", nome das peças).

## Antes → depois

### Menu

| Antes | Depois |
|---|---|
| "Tema de hoje" + "Restaurante Chique" + "Hoje a panela é de gala!" + "Roupa surpresa: faça um Mini Quiabo para ver!" | **RESTAURANTE CHIQUE** (só o nome; as silhuetas na escada já são a surpresa) |
| PANELA DO DIA #2 · "a mesma para todo mundo hoje · 2 dez" | PANELA DO DIA #2 · "2 de dez" |
| Panela do Dia #2 ✓ · "812 pontos · ver resultado" | Panela do Dia #2 ✓ · "812 pontos" |
| Panela livre · "recorde 1.234" / "sem fim" / "com Baba do quiabo" | Panela livre · "🏆 1.234" / nada / "🧪 Baba" |
| Panela da Galera · "2 a 6 num celular só" | Panela da Galera · "👥 2–6" |
| "Música", "Sons" (riscados quando desligados) | ícones ♫ e 🔊 (cortados por um traço vermelho quando desligados) |
| "Como jogar" | "?" |
| "Modo criança: ligado" | "Modo criança ✓" |
| "Protótipo 2 · sem anúncios, sem compras, nada sai do aparelho" | removido |

### Como jogar

| Antes | Depois |
|---|---|
| 10 parágrafos (cerca de 1.500 caracteres) | 6 linhas de 3 a 6 palavras + a figura "peça + peça = próxima" |
| "Segure o dedo em qualquer lugar da tela e arraste para os lados: a peça anda junto. Solte para jogar. Um toque rápido solta a peça onde ela está." | ☝ "Arraste e solte" |
| "A ampulheta ao lado da peça mostra o seu tempo: quando a areia acaba, a peça cai onde está. No começo sobra tempo; no fim da panela fica mais rápido." | ampulheta · "Acabou a areia, a peça cai" |
| "Duas peças iguais que se tocam viram a próxima da escada, até o Quiabo Lendário." | figura sem palavras: [peça] + [peça] = [próxima], e a escada logo abaixo |
| "Cada degrau vale o dobro de pontos: montar peças grandes é o que faz pontuação." | removido (a escada e o placar mostram) |
| "O Maxixe não se junta com ninguém: ele estoura quando uma fusão acontece encostada nele." | [Maxixe] "Não junta. Fusão ao lado estoura!" |
| "Panela de pressão: a tampa desce um pouco a cada peça, e as fusões empurram a tampa de volta (as grandes, bem mais). A peça cai de baixo da tampa. Se a pilha encostar na tampa e segurar, a panela apita! Na Panela da Galera vale a linha tracejada." | [desenho da tampa com seta] "A tampa desce. Fusões empurram!" |
| "Peça dourada: as fusões com ela valem o dobro, e o ouro passa para a peça nova." | [peça dourada] "Dourada: pontos ×2" |
| "Várias fusões seguidas depois de uma peça fazem combo." | removido (o "COMBO x2" na tela ensina) |
| "Panela do Dia: as mesmas 80 peças para todo mundo, uma tentativa valendo por dia." | "Panela do Dia: 1 tentativa" |
| "Panela da Galera: 2 a 6 pessoas passando um celular, uma panela só. Quem deixa a pilha passar da linha queima a panela; com 3 queimadas acaba. Fusões dão cartas estilo UNO." | removido (tem o botão "Regras da Galera") |
| botão "Panela da Galera" · "as regras e as 8 cartas" | "Regras da Galera" |
| "Laboratório: Baba do quiabo" + "Experimento, só na Panela livre: peças iguais grudam com fios de baba, e 3 ou mais grudadas se juntam de uma vez (5 ou mais sobem dois degraus: BABA COMBO!). Não vale na Panela do Dia." | "🧪 Baba do quiabo" + "Só na Panela livre" |
| "Ver o tutorial" · "com a mãozinha, num treino que não vale pontos" | "Ver tutorial" |

### Tutorial (a mãozinha)

| Antes | Depois |
|---|---|
| "Segure e arraste" | "Arraste" |
| "Solte para jogar" | "Solte!" |
| segunda linha "Treino: a Panela do Dia vem depois" / "Treino: não vale pontos" | removida (o topo da tela já diz TREINO) |
| "Iguais se juntam!" + "Solte em cima de uma peça igual" | "Junte iguais" (anéis nas peças iguais) |
| "Iguais se juntam!" + "e viram uma peça maior" (na primeira fusão) | "Isso!" |
| "A tampa desce!" + "Junte peças para empurrar" (as duas setas juntas) | primeiro "A tampa desce" (setas para baixo), depois "Fusões empurram" (setas para cima); o passo passou de 2,6 s para 3,4 s |
| "Não deixe passar da linha" + "nada pode ficar parado acima dela" | "Não passe da linha" |
| "A ampulheta mostra seu tempo" + "No fim fica mais rápido!" | "Seu tempo" (anel na ampulheta) |
| Pronto! + "Agora você sabe jogar. Este treino não contou: a sua tentativa de hoje está guardada." / "Pode continuar treinando nesta panela." | Pronto! + o Quiabo comemorando |
| PANELA DO DIA #2 · "agora vale: uma tentativa" | PANELA DO DIA #2 · "valendo!" |
| "Treinar mais um pouco" | "Treinar mais" (ou "Continuar" quando não há Panela do Dia esperando) |

### Dicas e textos dentro do jogo

| Antes | Depois |
|---|---|
| "Maxixe não se junta: estoure com uma fusão encostada nele!" | [Maxixe] "Fusão ao lado estoura!" |
| "Peça dourada: as fusões com ela valem o dobro!" | "Dourada: pontos ×2!" |
| "A tampa desce a cada peça: faça fusões para empurrar a tampa!" | "Fusões empurram a tampa!" |
| "Nada pode ficar parado acima da linha tracejada!" | "Não passe da linha!" |
| "meta: 812 de Lu" | "meta: 812" |
| "A PANELA APITOU!" | "APITOU!" |
| "PANELA COMPLETA!" | "COMPLETA!" |
| "QUIABO MOCASSIM DOURADO!" (fusão dourada de peça especial) | "DOURADO x2" (o nome da peça já sai em cima) |

### Pausa

| Antes | Depois |
|---|---|
| "Encerrar a tentativa" + "A Panela do Dia vale uma tentativa: encerrar guarda os pontos que você tem agora." | "Encerrar" · "guarda os pontos" |
| "Regras e cartas" / "Sair da partida" (Galera) | "Regras" / "Sair" |
| "Música", "Sons" | ícones ♫ e 🔊 |

### Resultado

| Antes | Depois |
|---|---|
| "A panela apitou!" / "Panela completa!" / "Tentativa encerrada" | "Apitou!" / "Completa!" / "Encerrada" |
| "A panela apitou na peça 63 de 80" | "63/80" |
| "O Robô fez 950 nesta panela. Você ganhou dele!" / "O Robô fez 950: faltaram 34 pontos." | removido (ninguém sabe que existe um robô) |
| "Você bateu Lu (812)!" / "Para bater Lu, faltaram 34 pontos." | "🎯 Meta batida!" / "🎯 faltaram 34 pontos" |
| "recorde!" | "🏆 recorde!" |
| "maior combo", "Maxixes estourados", "fusões douradas" | "combo", [figura do Maxixe], [figura da peça dourada] |
| "Clipe de 15 s" | "Vídeo" |
| "Seu nome no desafio (opcional)" + campo | removido: o link do desafio solo não leva nome |
| "Nova Panela do Dia amanhã, igual para todo mundo." | removido |
| "Treinar esta panela" / "Treinar de novo" | removido: na Panela do Dia sobra só "Menu" (a Panela livre está no menu) |
| "Lu fez a panela transbordar na peça 34." (a dois) | removido |

### Compartilhar e vídeo

| Antes | Depois |
|---|---|
| "O texto com o link do desafio foi copiado. Cole onde quiser." / "Copie o texto abaixo." | "Copiado! ✓" / nada |
| "Baixar a imagem do cartão" | "Baixar imagem" |
| "Gravando o melhor momento da sua panela…" | "Gravando…" |
| "Pronto! Vídeo vertical (MP4) para TikTok, Reels e Shorts." | "Pronto!" |
| "Compartilhar vídeo" / "Baixar vídeo" | "Compartilhar" / "Baixar" |
| "Não deu para gravar neste navegador." | "Não deu para gravar." |
| "Este navegador não consegue gravar vídeo. Tente no Chrome, no Edge ou no Safari." | "Este navegador não grava vídeo. Tente o Chrome ou o Safari." |
| texto: "👑 Quiabo Lendário · 812 pontos" + "💥 A panela apitou na peça 63 de 80" + "🤖 Robô: 950 · ganhei!" + "🏆 Bati Lu (812)" / "Faltou pouco para Lu (812)" | "👞 1.234 pontos" (a fileira de emojis já mostra o 💥) + "🎯 Bati 1.000!" só quando bateu |
| link `?d=2&p=812&t=7&n=Lu` | `?d=2&p=812&t=7` |
| cartão: "A panela apitou na peça 63 de 80" + "Robô: 950" + "Bati Lu!" / "Meta de Lu: 812" | "63/80" (ou "Completa!") + "Meta batida!" só quando bateu |

### Desafio recebido (o link)

| Antes | Depois |
|---|---|
| "**Lu** fez **812 pontos** na Panela do Dia #2 e chegou ao **Quiabo Mocassim**." | "Panela do Dia #2" + [peça] + "812 pontos" |
| "Vale como a sua Panela do Dia de hoje: uma tentativa só." / "Você já jogou a de hoje: esta é uma revanche, sem valer." / "São as mesmas peças, na mesma ordem." | "Bate?" · "valendo!" (só quando vale como a Panela do Dia) |

### Modo criança

| Antes | Depois |
|---|---|
| "Para a criança jogar com segurança: limite de tempo por dia e um portão de adulto antes de compartilhar, gravar vídeo ou abrir links. Este protótipo não tem anúncios, compras nem chat." | "⏱ Limite por dia" · "🔒 Adulto libera vídeo e links" · "Sem anúncios" |
| "Tempo por dia" · "sem limite" | ⏱ · "∞" |
| "Só para adultos" + "Peça para um adulto responder: quanto é 17 × 5?" | "🔒 Só adultos" + "17 × 5 = ?" (a trava continua igual) |
| "O tempo de jogo de hoje acabou. A panela espera você amanhã!" | removido ("Hora de descansar!" + o Quiabo) |
| "Um adulto libera mais 15 minutos" | "+15 min" · "🔒 adulto" |

### Panela da Galera

| Antes | Depois |
|---|---|
| explicação: "2 a 6 pessoas, um celular passando de mão em mão" + 3 parágrafos | 📱 "1 peça e passa" · 🔥 "Passou da linha: queimou!" · 🏆 "Quem queimar menos vence" · [carta] "Fusão dá carta" |
| "Quantas pessoas na roda?" | 👥 na frente dos números |
| "Toque na peça para trocar de cor." | selo ↻ no avatar (ele é um botão) |
| "Com cartas" / "Vale empilhar +2?" | "Cartas" / "Empilhar +2" |
| "Como jogar" (na configuração) | "Regras" |
| Regras: "Com "Vale empilhar", quem tem outro +2 passa tudo adiante, +2." | removido |
| Regras: "Com 2 jogadores o Inverte vale como Pula. Uma carta por vez. Mão aberta: no máximo 3 cartas. Quem está atrás tira ataques mais fortes; quem lidera tira mais defesas." | "1 carta por vez · até 3 na mão" |
| Pula!: "O próximo perde a vez." | "Próximo perde a vez" |
| Inverte: "A roda muda de sentido." | "Muda o sentido" |
| +2 Maxixes: "O próximo leva 2 Maxixes." | "Pro próximo" |
| +4 Maxixes: "4 Maxixes pra quem você escolher. Só joga quem não está na frente." | "Pra quem você quiser" |
| Coringa: "Você escolhe a sua peça." | "Escolha a peça" |
| Não!: "Cancela um ataque contra você. Aparece quando te atacarem." | "Cancela um ataque" |
| Troca: "Troca a sua mão com a de alguém." | "Troque as cartas" |
| Colher de pau: "Sua peça cai pesada e a colher mexe a panela: as iguais se juntam e a pilha assenta." | "Mexe a panela" |
| carta "+2" com o rótulo "+2 Maxixes", "NÃO!" com "Não!" | sem rótulo quando o símbolo já é o nome (+2, +4, NÃO!), símbolo maior |
| passagem: "A panela já vem com um refogado. Uma peça por vez!" | removido |
| "PULOU A SUA VEZ!" + "Alguém jogou Pula! em você." | [carta Pula!] "PULOU A VEZ!" |
| "Não!" · "e eu jogo" / "Passar a vez" | "Não!" / "Passar" |
| "+2 Maxixes vindo!" + "Solte a sua peça primeiro: cada fusão sua cancela 1. Os que sobrarem você solta depois, mirando." | "+2 Maxixes!" + as figuras + "Fusão cancela 1" |
| "Não!" · "cancela o ataque" | "Não!" |
| "Empilhar +2" · "passa +4 pro Caio" | "Empilhar +2" · "+4 pro Caio" |
| "Suas cartas" / "Sem cartas ainda" + "Faça fusões para ganhar cartas." | só as cartas (sem cartas, nada) |
| painel: "Solte os Maxixes: 3" | "Solte 3" + figuras |
| painel: "+2 Maxixes depois da sua peça" + "cada fusão cancela 1" | "+2 depois" + figuras + "fusão cancela 1" |
| bandeja: "Jogue uma carta antes de soltar a peça" | removido: as cartas entram balançando (são botões) e somem quando a peça cai |
| carta apagada: "guarde: aparece quando te atacarem" / "só quem não está na frente" / "uma carta por vez" / "antes de soltar a peça" | "na hora do ataque" / "líder não pode" / "1 por vez" / "antes de soltar" |
| "-1 MAXIXE! (faltam 2)" | "-1 MAXIXE!" (quantos faltam já está no painel) |
| efeitos das cartas: "Bia perde a vez", "com 2 jogadores, Bia perde a vez", "A roda virou ↻" + "agora vai pro Caio", "4 Maxixes de batata quente!", "cada fusão na vez dele cancela 1", "escolheu a vítima!", "não perde a vez!" / "cancelou 2 Maxixes!", "as mãos foram trocadas", "a peça cai pesada e a colher mexe a panela" | removidos: carta + palavra grande + "Lu → Bia" (Inverte: só a seta ↻ grande) |
| Coringa jogado: "Lu escolheu" + [peça] "Semente" | "Lu" + a peça grande |
| carta ganha: "Lu ganhou uma carta!" + o texto longo da carta | "Lu +1 carta!" + a dica de 2 a 4 palavras |

**3 de dezembro: menos cartas.** Com carta quase toda vez, a partida travava; a panela é o jogo e a carta é
tempero. Agora a carta vem do medidor (4 bolinhas no chip de cada um): cada fusão enche 1, um combo enche
tudo; medidor cheio no fim da vez e mão vazia = 1 carta, mais forte quanto maior a fusão ou o combo desde a
última. Só 1 carta na mão. Nos robôs: de ~25 para ~11 cartas por partida (tools/panela_party.ts).

| Antes | Depois |
|---|---|
| [carta] "Fusão dá carta" | [carta] "Combo ou 4 fusões: carta" |
| "1 carta por vez · até 3 na mão" | "1 carta na mão · use pra ganhar outra" |
| Troca: "Troque as cartas" · "Com quem?" · "TROCA!" Lu ⇆ Bia | Rouba!: "Pegue a carta de alguém" · "De quem?" (com a carta de cada um à mostra) · "ROUBOU!" Lu ← Bia |
| chip: um retângulo por carta na mão | a carta na mão (na cor dela) + o medidor de 4 bolinhas |
| carta ganha: "Lu +1 carta!" | combo: "COMBO!" em cima de "Lu +1 carta!" |
| alvo: "Trocar a sua mão com quem?" / "Mandar 4 Maxixes para quem?" | [carta] "Com quem?" / "Pra quem?" |
| alvo: "2 cartas" / "1 queimada · na frente" | cartinhas / 🔥 acesos e 👑 para quem lidera |
| Coringa: "Coringa" + "Escolha a sua peça:" + o nome de cada peça | [carta] "Escolha a peça" + só as figuras |
| "QUEIMOU A PANELA!" | "QUEIMOU!" |
| "Terceira queimada: fim de jogo!" / "2 de 3 · o vapor levou 2 Maxixes" / "1 de 3" | removido: três espaços redondos, e os 🔥 acendem um a um (os apagados agora aparecem, antes sumiam no fundo vermelho) |
| fim: "Duda queimou a panela pela 3ª vez · 12 min · 30 vezes" | removido |
| fim: "🔥 queimadas · pontos das fusões feitas na própria vez (desempate)" | removido: os pontos ("120 pts") só aparecem ao lado de quem empatou em queimadas |
| "maior fusão · Bia" / "mais Maxixes mandados · Lu" / "maior +2 empilhado · Bia" / "ninguém mandou Maxixes" / "ninguém empilhou +2" | [figura ou número] + nome + "maior fusão" / "mandou mais" / "maior pilha"; o que não aconteceu não aparece |
| compartilhar: "O texto foi copiado. Cole no grupo da galera." | "Copiado! ✓" |
| texto: "✨ sem queimar", "Maior fusão: …", "Mais Maxixes mandados: …", "Maior +2 empilhado: …", "· 4 na roda", "Joga com a galera num celular só:" | ranking com 🔥/✨, "⏱️ 12 min" e o link |
| cartão: as 3 linhas de estatística + "Joga com a galera?" | sem estatísticas + "Bora jogar?" |

## O que ficou de propósito

- **Nomes dos modos e botões-verbo**: Panela do Dia, Panela livre, Panela da Galera, Compartilhar,
  WhatsApp, Revanche, Bate?, Agora não, Tô pronto, Pular, Menu, Continuar.
- **"Passa pro Bia!" / "Lu começa!"**: na Galera o nome é a informação principal (para quem passar o celular).
- **"próxima"** em cima da próxima peça: sem a palavra, o círculo pode ser lido como "objetivo".
- **"faltam N peças"** e os banners de calor (ESQUENTANDO!, FERVENDO!, FOGO MÁXIMO!, ÚLTIMAS N PEÇAS!):
  já são curtos e são o ritmo da partida; as palavras de efeito (COMBO x2, POF!, UFA!, TEMPO!, CUIDADO!,
  BANQUETE!, ROUPA NOVA!, PIII!) são a voz do jogo, uma ou duas palavras.
- **Nome da melhor peça no resultado** (ex.: "Quiabo Mocassim"): é o troféu da partida e a identidade
  do jogo.
- **"Panela do Dia: 1 tentativa"**, **"valendo!"** e **"guarda os pontos"**: são a única informação que
  evita perder a tentativa do dia sem querer.
- **Os três fatos do modo criança**: quem lê essa tela é o adulto que decide ligar.
- **A trava de adulto** funciona igual (conta no teclado); só ficou sem a frase.
- **"Carregando…"** no primeiro instante.
- **Slogans dos temas**: continuam nos dados (`themes.ts` e `public/themes/*/theme.json`, pasta de arte
  de outro agente), mas não aparecem mais em lugar nenhum.
- **`aria-label`** descritivos onde o rótulo visível virou ícone ou sumiu.

## Um conserto que apareceu no caminho

As legendas de uma palavra do tutorial ("Arraste") expuseram um defeito do PixiJS 8.6 na fonte bitmap
dinâmica: um espaço novo que quebra para a linha seguinte no começo de uma chamada não desce a linha, e
as letras seguintes são pintadas por cima das antigas. O HUD mostrava "Tpçoxiл" no lugar de "TREINO".
O conserto (em `view/potView.ts`) põe o espaço no atlas antes de qualquer outro texto, então nenhuma
chamada posterior traz um espaço novo. Vale para todos os textos bitmap (HUD, efeitos, tutorial, clipe).

**3 de dezembro: compartilhar, desafio e gênero.**

- **Um desafio, uma tentativa valendo.** Antes, quem já tinha jogado a panela podia refazer o desafio
  (e até recomeçar no meio) até bater a meta, enquanto quem desafiou teve uma tentativa só. Agora vale a
  regra do Wordle para todo mundo: cada panela tem uma tentativa que conta por pessoa (a do Dia, ou a
  primeira tentativa no desafio). Quem já jogou vê os dois resultados lado a lado e só pode treinar; o
  treino aparece como "treino" e não desafia ninguém (o link vai só para o jogo).
- **Gênero neutro na Galera:** ninguém é chamado de "o" ou "a"; fala-se da vez, não da pessoa.

| Antes | Depois |
|---|---|
| "Bate a minha?" (cartão, texto, vídeo) | "Consegue me superar?" (treino: "Bora jogar?") |
| "🎯 Bati 12.345!" | "🎯 Superei 12.345!" |
| botão do desafio "Bate?" | "Aceito!" · valendo! |
| desafio já jogado: "Bate?" de novo | a peça e os pontos de quem desafiou × os seus + "Meta batida!" / "faltou…" · "Treinar" |
| "Tentar de novo" depois do desafio | "Treinar" |
| "BATER O DESAFIO" / "Bater o desafio" (depois do tutorial) | "DESAFIO" / "Desafio" |
| subtítulo do cartão: "Panela do Dia #3 · 3 de dez" (normal) / "Panela do Dia #3 · desafio" (desafio) | "3 de dez · Piquenique no Parque" nos dois (livre: "Panela livre · tema"; treino: "· treino") |
| subtítulo do resultado: "Panela do Dia #3" / "Desafio · Panela do Dia #3" | o mesmo do cartão |
| fileira de 10 bolinhas (a maior peça de cada décimo da panela) + "Completa!" ou "34/80" | a escada das peças (Semente → Lendário): as alcançadas acesas, a maior em destaque, as outras escuras; embaixo "Completa!" ou "Apitou! 34/80" |
| texto: 10 bolinhas coloridas + "👞 12.345 pontos" | a escada em emojis (⚫ no que falta) + "12.345 pontos ✅" ou "💥 34/80" |
| Galera: "Passa pro Caio!" | "Vez de Caio!" |
| Galera: "Empilhar +2 · +4 pro Caio" | "Empilhar +2 · +4 → Caio" |
| Galera: nomes padrão "Jogador 1"… | vazio, com o nome da cor de exemplo; vazio = a cor ("Verde", "Roxo"…) |
| Pula!: "Próximo perde a vez" · +2: "Pro próximo" | "Pula a próxima vez" · "Na próxima vez" |

**3 de dezembro (tarde): menos repetição, tampa de verdade, sem Baba.**

- **Tampa de pressão com efeito no jogo.** Medido com robôs: a tampa ficava ~15 px abaixo do começo a
  partida inteira (numa panela de 578 px) e até deixava o jogo mais fácil que a linha antiga. Agora ela
  desce sempre até perto da comida (fecha em poucos degraus no começo), cada peça desce um degrau, cada
  fusão empurra para cima (combo empurra mais). Fica ~100 px abaixo do começo e a folga sobre a comida
  aperta de ~255 para ~105 px até o fim. Transbordos no Dia: casual 40% (era 20%), bom 25% (era 33%),
  robô 2%: a habilidade pesa mais.
- **Baba do quiabo removido.** Com o baba, os robôs fazem menos da metade das fusões e quase nunca passam
  da Vagem: as peças especiais com a roupa do tema (a recompensa e o que rende vídeo) quase não aparecem,
  e a regra de 3 iguais é mais difícil de entender em 3 segundos de vídeo do que "duas iguais viram uma".

| Antes | Depois |
|---|---|
| botão do desafio "Aceito!" + "valendo!" | "Aceito!" |
| WhatsApp: título + data + tema + escada de emojis + pontos + "Consegue me superar? link" | "🍲 Panela do Quiabo #3 · 12.345 pontos" / "Consegue me superar?" / link sozinho na linha |
| WhatsApp da Galera: ranking com bolinhas, 🔥, ⏱️ minutos, link | "🍲 Panela da Galera · Ana venceu!" / "Bora jogar?" / link |
| Modo criança: "⏱ Limite por dia" · "🔒 Adulto libera vídeo e links" · "Sem anúncios" · Ligado/Desligado · "15 min… 60 min" · Salvar/Cancelar | um interruptor · ⏱ 15 30 45 60 ∞ · "🔒 vídeo e links" · "Pronto" |
| fim do tempo: "+15 min" + "🔒 adulto" | "🔒 +15 min" |
| "Como jogar": "🧪 Baba do quiabo" + "Só na Panela livre" | removido (o modo saiu) |

