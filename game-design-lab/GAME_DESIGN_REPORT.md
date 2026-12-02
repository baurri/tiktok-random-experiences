# QuiaboMocassim — Game Design Lab: relatório

Data: 30/11/2026. Seis protótipos de jogabilidade em vídeo, gerados por código e simulação procedural a
partir dos sprites e do motor que já alimentam o TikTok. Nada do produto final foi desenvolvido: esta etapa
serve para decidir **qual jogo vale a pena fazer**.

> **As notas deste relatório são hipóteses de design**, baseadas nos vídeos, nas referências de mercado e na
> experiência com o gênero. Não são resultados de testes com jogadores reais.

## 1. Resumo e recomendação

| | Conceito | Vídeo | Em uma frase | Nota média |
|---|---|---|---|---|
| A | Survivors | `01_quiabo_survivors.mp4` (54 s) | Ande; os ataques são automáticos; escolha 1 de 3 melhorias; enfrente o Jiló Rei. | 7,4 |
| B | Tower | `02_quiabo_tower.mp4` (60 s) | Trace com o dedo a rota por um andar de salas; a ordem decide tudo. | 6,4 |
| C | Army | `03_quiabo_army.mp4` (47 s) | Arraste para os lados; portões multiplicam o exército até a batalha final. | 6,5 |
| D | Arena | `04_quiabo_arena.mp4` (41 s) | Monte um time de fatias; a luta é física; você intervém com um estilingue. | 7,2 |
| E | Merge | `05_quiabo_merge.mp4` (57 s) | Solte peças num pote; iguais se fundem até virar o Quiabo Mocassim. | 7,3 |
| F | Chaos | `06_quiabo_chaos.mp4` (54 s) | Guie o Quiabo; a galera de Mini Quiabos que te segue é a sua arma e a sua vida. | **8,3** |

Vídeo comparativo: `00_comparativo_conceitos.mp4` (~76 s, melhores momentos com o nome de cada conceito).

**Recomendação:**

1. **Desenvolver o F (Chaos) como jogo principal.** É o único com uma fórmula própria e reconhecível
   ("guiar a galera"), o mais forte em momentos compartilháveis (1 → 600 quiabos, tornado de quiabos,
   o chefão coberto pela galera e sacudindo todo mundo, reações em cadeia de 100+ explosões) e o que melhor
   usa o universo: o herói e os Mini Quiabos juntos contra Maxixes e o Jiló Rei.
2. **Usar o A (Survivors) como base técnica e de metagame do F.** Os dois compartilham câmera, hordas,
   cartas de melhoria, evolução e chefão; quase todo o código de A vira código de F. Se for preciso lançar
   rápido, A é o caminho de menor risco de design (o gênero já provou retenção), mas é o menos original.
3. **E (Merge) como "segundo jogo" barato.** Simples, viável em poucas semanas, ótimo para casual e para
   colecionar personagens. Bom candidato a minijogo dentro de F ou a lançamento-teste para medir o público.
4. **D (Arena) como motor do Creator Mode.** É a continuação natural das batalhas de fatias do TikTok
   (times, física, resultado imprevisível). Como jogo, exige muito equilíbrio; como gerador de conteúdo,
   é perfeito ("o time X contra o chefão", "nível 1 vs nível 100").
5. B e C: arquivar ou reaproveitar partes. A **rota traçada** de B pode virar um modo de desafio diário;
   os **portões multiplicadores** de C já foram absorvidos pelo F.

Próximo passo sugerido, se aprovado: um protótipo **jogável** do F no navegador (TypeScript + PixiJS),
com toque real, 1 arena, 6 cartas, 1 chefão, para medir sessão média e vontade de jogar de novo
(ver seção 9).

## 2. Análise do projeto existente

### Arquitetura e tecnologias

- **Estúdio autônomo de vídeos verticais** em Python 3.13 (`.venv`), rodando no Windows como tarefa agendada.
- `engine/`: o motor de vídeo. Cada **mecânica** (`engine/mechanics/`) simula o vídeo inteiro antes e devolve
  uma `Timeline` (estado por quadro + eventos sonoros); `render.py` desenha com **Cairo**, aplica brilho com
  **OpenCV** e envia os quadros para o **FFmpeg** (H.264 + AAC). `audio.py` sintetiza música e efeitos com
  numpy/scipy a partir dos eventos. `styles.py` define 13 estilos (paleta + modo musical).
- `engine/mechanics/arcade.py` e `arcade2.py`: dez formatos "o que acontece depois?" inspirados em anúncios de
  jogos mobile: **horde, crowd, pixels, merge, bricks, tower, ballrun, elim, sort, guess**. `battles.py` e
  `battle.py`: batalhas de times de fatias com física (território, royale, corrida, zona, ondas).
- `engine/sprites.py`: biblioteca de sprites com recoloração por time (fatias e minis), cópias pré-reduzidas e
  silhueta branca para o flash de impacto. `engine/gametext.py`: a fonte **Lilita One** desenhada como caminhos
  vetoriais (sem instalar nada no sistema).
- `app/`: planejador (posts por dia), workers de render e postagem, API do TikTok (rascunhos), Telegram,
  painel web FastAPI. **Não foi tocado.**
- Regras de produção já estabelecidas: seed reproduz o vídeo; simulação em passo fixo; regra prometida é
  cumprida à risca; o resultado é decidido pela simulação (moeda de 50%), não por animação falsa.

### Personagens e assets (o "universo")

| Personagem | Papel estabelecido | Sprites |
|---|---|---|
| **Quiabo Mocassim** | Herói: boné roxo, óculos, camiseta anos 90, mocassins; atira com blaster de brinquedo; anda de skate (logo) | 12 poses: paz, vitória, susto, golpe, tristeza, corrida, tiro, pensando, apontando, skate, bravo, pulo |
| **Fatias de quiabo** | As "bolinhas" de todos os vídeos, com rosto; recoloridas por time | 6 expressões (neutra, feliz, assustada, brava, nocauteada, confiante) |
| **Mini Quiabos** | Multidão / exército / esquadrão | correndo de costas (2), de frente (2), comemorando, caindo |
| **Maxixes** | Vilões pequenos: hordas, exército inimigo | andando (2), raiva, golpe, nocaute, risada |
| **Jiló Rei** | Chefão com coroa e capa | parado, rugindo, levando dano (coroa voando), derrotado |
| Objetos | Caixa de power-up, moeda, coroa, impacto HQ, "puf", tontura, troféu, coração | 8 |

- **Cenários:** 5 fundos Memphis anos 90 (roxo, azul-noite, verde, vinho, grafite), com o centro escuro.
- **Paleta:** roxo do logo, amarelo, rosa, turquesa, verde-quiabo; contorno escuro grosso; HUD com rótulos
  brancos de contorno tinta e brilho.
- **Tipografia:** Lilita One (licença OFL).
- **Efeitos já usados:** confete, "puf", estrela de impacto, tremor de tela, flash branco no golpe,
  números que pulam, faixa de resultado com mola.
- **Som:** tudo sintetizado (sem arquivos de áudio): instrumentos (chip, marimba, kalimba...), groove
  synthwave, pad, efeitos "pop/rise/thud".
- **Física:** colisão de círculos e paredes, "bites" de royale, pegs de corrida, fusão do merge, ricochetes dos
  bricks, multidão em filotaxia (crowd).
- **Documentos do universo:** `docs/sprites_chatgpt.md` (ficha do personagem e de cada vilão),
  `docs/catalogo.md`, `docs/HANDOFF.md`.

### O que os vídeos atuais ensinam (e virou mecânica)

| Elemento dos vídeos | Onde virou jogo |
|---|---|
| Esquadrão atirando em hordas + chefão com barra (horde) | A Survivors, F Chaos |
| Portões + / × / − / ÷ e choque de exércitos (crowd) | C Army, portais do F |
| Herói que absorve inimigos mais fracos, número vermelho no mais forte (tower) | B Tower |
| Pote com fusões dobrando o número (merge) | E Merge |
| Times de fatias colidindo com física (battle, royale, elim) | D Arena |
| "Revés no meio, final apertado" (regra de drama de 26/11) | Sustos e viradas em todos os protótipos |

## 3. Inventário de assets reaproveitados

Todos os protótipos usam **somente** os assets existentes (`engine/assets/`), mais desenho vetorial
procedural para elementos de interface:

- Sprites: os 42 recortes (herói, fatias, minis, Maxixes, Jiló Rei, 8 objetos).
- Fundos: `bg_roxo`, `bg_noite`, `bg_vinho` (Arena, Tower, Merge); piso Memphis infinito desenhado por código
  com a mesma linguagem de formas e cores (Survivors, Army, Chaos).
- Fonte Lilita One; o visual de painéis/portões do formato arcade; a música do estúdio (estilos `arcade`
  e, nas lutas contra o chefão, `cyberpunk` em tom menor).
- **Novos elementos procedurais, marcados como experimentais:** cartas de melhoria, botões, barras,
  aviso de chefão, rolo de espinhos, portais no chão, castelo, torre de salas, gosma ("Baba de Quiabo"),
  óculos (relíquia), pote de vidro, joystick/dedo.

Nenhum personagem foi alterado: as "evoluções" do Merge são as mesmas fatias recoloridas (como nos vídeos)
e personagens existentes dentro de bolhas.

## 4. Tecnologias e arquitetura do laboratório

Escolha: **reaproveitar o motor Python do repositório** (Cairo + OpenCV + numpy/scipy + FFmpeg) em vez de
Phaser/Pixi + Playwright. Motivos: os sprites, a fonte, a recoloração por time, o flash de impacto e a música
já estão prontos e testados aqui; renderizar quadro a quadro em passo fixo garante vídeos idênticos a cada
execução e 60 fps exatos sem depender de captura de tela; zero dependência nova e zero custo.

`game-design-lab/` (isolado; só importa `engine/`):

- `lab/director.py`: roda o jogo em **passo fixo de 1/60 s**, grava cada quadro no FFmpeg, registra eventos de
  som com o tempo do vídeo e faz os **cortes de tempo**: a simulação continua jogando sozinha (mesma IA,
  mesmas regras, escolhas de melhoria) sem desenhar, e o vídeo mostra um cartão "+1:40".
- `lab/gfx.py`, `lab/fx.py`, `lab/hud.py`: canvas em pixels de design 1080×1920 (a prévia 540×960 usa o mesmo
  código), efeitos (partículas, dano, anéis, impacto, puf, tremor por "trauma", flash, hit-stop) e HUD (cartas,
  aviso de chefão, resultado, botões, **dedo simulado**: joystick flutuante, toque, arrasto, rota).
- `lab/sfx.py`: banco de efeitos sintetizados (tiro, acerto, pop, gema com tom subindo em sequência, moeda,
  nível, alarme, rugido, explosão, gosma, estilingue...) + música do estúdio por seções, abafada nos menus.
- `lab/concepts/<conceito>.py`: `PARAMS` (todos os números ajustáveis, documentados), `Game` (regras em
  `update`, desenho em `render`) e `script` (a sessão gravada).
- `lab/compare.py`: monta o comparativo a partir dos momentos marcados nos `.json`.

**Compatível com um futuro Creator Mode:** a lógica de cada jogo não sabe que está sendo gravada; o roteiro
apenas chama ações do próprio jogo (`horde()`, `add_portal()`, `start_boss()`, `open_upgrade()`), com seed,
parâmetros e velocidade de simulação controláveis. Um Creator Mode seria uma interface para montar esse
roteiro (personagens, quantidades, eventos, câmera) e exportar o vídeo, usando o mesmo motor do jogo.

**Regras de honestidade da simulação** (para tudo ser reproduzível num jogo real):

- 1 segundo de vídeo = 1 segundo de jogo; nada acelerado. Pausas existem só onde o jogo pausaria (menu de
  cartas, mira do estilingue) e no hit-stop de impactos fortes (frações de segundo).
- O jogador é uma IA com **velocidade e aceleração de polegar**: o joystick gira no máximo ~7 rad/s, o dedo
  desliza a ~1.700 px/s até uma carta, a rota é traçada célula a célula.
- Resultados vêm da simulação (colisões, dano, física). Ajustes de roteiro estão listados na seção 8.

## 5. Os conceitos

### A — Quiabo Survivors

- **Mecânica central:** mover para sobreviver; ataques automáticos; crescimento exponencial por cartas.
- **Controles:** um dedo, joystick flutuante na metade de baixo da tela.
- **Ciclo:** andar → derrotar Maxixes (ataques automáticos) → coletar fatias de XP → subir de nível → 1 de 3
  cartas → hordas maiores → chefão aos ~4 min → resultado.
- **No vídeo:** começo com 7 Maxixes, Blaster de Brinquedo, nível 2 em 4 s (+1 fatia), nível 3 (Órbita de
  Fatias), corte +1:40, evolução **BLASTER TURBO** (Blaster Nv5 + Mocassim Veloz) aos 22 s, muro de Maxixes,
  ~300 inimigos na tela, aviso "CHEFÃO!", Jiló Rei com investida telegrafada e invocação em anel, vitória
  com explosão em cadeia de todos os Maxixes, tela de resultado (2.622 Maxixes, nível 24) e personagem
  desbloqueado.
- **Progressão na partida:** 8 melhorias (Blaster, Órbita de Fatias, Onda Anos 90, Mini Quiabos, Mocassim
  Veloz, Boné da Sorte, Coração de Quiabo, Ímã de Moedas) + evolução. **Permanente:** moedas, personagens
  jogáveis (Mini Quiabo), novas armas, fases.
- **Diferenciais:** o herói e seus objetos (blaster de brinquedo, mocassins, boné) viram armas com sentido.
- **Viralização:** "nível 1 vs nível 30", "4 minutos em 40 segundos", chefão derrotado com horda inteira
  explodindo. Bom, mas o formato é muito visto.
- **Monetização:** reviver por anúncio, x2 moedas no fim (mostrado como botão opcional), personagens e skins.
- **Complexidade (dev independente):** 3–4 meses até um soft launch.
- **Riscos:** gênero saturado (Survivor.io, Vampire Survivors); originalidade baixa; equilíbrio de 8+ armas.
- **Limitações do protótipo:** 1 personagem jogável, sem metajogo real, IA de movimento simples.
- **Melhorias:** armas temáticas mais malucas (skate que atravessa a horda, chuva de mocassins), biomas.

### B — Quiabo Tower: trace a rota

- **Mecânica central:** planejamento espacial curto: desenhar uma rota em um andar 3×4 sem repetir salas.
- **Controles:** um dedo arrasta a rota da entrada até a saída; um toque ativa a habilidade.
- **Ciclo:** ler o andar → traçar a rota → o herói executa (luta e absorve, multiplica, cai em armadilha) →
  baú de relíquia → próximo andar → chefão no andar 10.
- **No vídeo:** andar 1 resolvido pela rota ótima (+5 → 9 → +6 → 16 → x2 → 34 → 52: força 10 → 178);
  andar 2 com Maxixão que ri porque é mais forte; relíquia **Óculos Escuros** revela salas "?"; andar 8 com
  uma armadilha aceita de propósito para alcançar um x3 escondido e a **Baba de Quiabo** grudando o guardião
  (força cortada pela metade); andar 10: duelo com o Jiló Rei, golpes trocados, vitória com 1,58 milhão.
- **Progressão:** relíquias por andar, carga da habilidade guardada entre andares; permanente: torres novas,
  heróis com habilidades diferentes, estrelas por "rota perfeita".
- **Diferenciais:** a ordem importa (bônus antes, multiplicador por último, armadilha como investimento);
  ver o número vermelho virar branco é satisfatório.
- **Viralização:** média; puzzles de "qual é a melhor rota?" funcionam como comentário ("Acertou? Comenta!").
- **Monetização:** dicas, desfazer jogada, relíquias cosméticas, torres extras.
- **Complexidade:** 1,5–2,5 meses (o mais simples tecnicamente junto com o Merge).
- **Riscos:** ainda pode parecer conta; pouca ação; retenção depende de geração de andares muito boa.
- **Limitações:** andares 1, 2, 8 e 10 desenhados à mão; os andares 3–7 e 9 são gerados e resolvidos pela
  mesma IA (planejador exaustivo das 29 rotas possíveis).
- **Melhorias:** inimigos que se movem entre turnos, salas com efeitos de personagem (Maxixe espinhento
  fere quem passa ao lado), desafio diário com seed compartilhada e ranking de força final.

### C — Exército de Quiabos

- **Mecânica central:** multiplicação numérica; escolher o portão certo.
- **Controles:** arrastar para os lados; um toque na habilidade coletiva.
- **Ciclo:** correr → portões/gaiolas/obstáculos → choques com esquadrões → batalha final → chefão → fase.
- **No vídeo:** de 4 para 14 (+10), gaiola "SOCORRO!" (+8), x3, choque 1 a 1, portão de **Fatias Roladoras**
  (segundo tipo de unidade que derruba inimigos como boliche), rolo de espinhos (perdas), ÷2 evitado, corte
  +0:30, ~415 unidades, **Chuva de Fatias** sobre o exército inimigo de 300, batalha em contato, ~200 Mini
  Quiabos escalando o Jiló Rei, vitória com 138 restantes, portão do castelo abrindo.
- **Progressão:** tipos de unidade, habilidades coletivas, castelos; permanente: Mini Quiabo Dourado e outras
  unidades, níveis de unidade.
- **Diferenciais:** pouco além do tema. Os momentos de multidão escalando o chefão são os mais fortes.
- **Viralização:** alta no curtíssimo prazo (é o formato dos anúncios), mas é exatamente por isso que é
  pouco distintivo.
- **Monetização:** anúncios entre fases, skins de exército, unidades.
- **Complexidade:** 2–3 meses.
- **Riscos:** profundidade estratégica baixa; retenção fraca conhecida do gênero (jogo "de anúncio").
- **Limitações:** pista com conteúdo desenhado à mão; lutas por atrito simples (1 por 1).
- **Melhorias:** formações escolhidas pelo jogador, unidades com contra-ataques (pedra-papel-tesoura).

### D — Arena Quiabo

- **Mecânica central:** batalha física automática com **intervenção por estilingue** (arrastar para trás e
  soltar, com o tempo parado durante a mira).
- **Controles:** toque para montar o time; arrastar e soltar uma fatia durante a luta (3 cargas que recarregam).
- **Ciclo:** montar time (3 de 5 fatias com papéis) → rodada → melhoria → rodada do chefão → troféus/liga.
- **No vídeo:** escolha de Fatia Parruda, Saltitante e Explosiva; "LUTEM!"; mira com prévia de trajetória
  e ricochete; **BUM!** da Fatia Explosiva lançando Maxixes nas caixas-bumper; combos de ricochete (até x8);
  melhoria "Explosão Gigante"; Jiló Rei pesado com pisões que empurram todo mundo e invoca Maxixes; nocaute
  com o time quase sem vida; MVP, troféus e barra de liga.
- **Progressão:** papéis, melhorias por rodada; permanente: coleção de fatias, ligas, temporadas.
- **Diferenciais:** transforma diretamente as batalhas de fatias do TikTok em jogo, com decisão real
  (quem lançar, para onde, quando).
- **Viralização:** alta: imprevisibilidade da física, "trick shots", reações em cadeia; perfeito para o
  Creator Mode.
- **Monetização:** fatias e skins colecionáveis, passe de temporada, PvP assíncrono.
- **Complexidade:** 3–4 meses (equilíbrio de física e IA de times é trabalhoso).
- **Riscos:** física pode parecer aleatória demais; partidas exigem atenção constante.
- **Limitações:** 2 rodadas, 5 papéis (só 3 usados), IA de mira com plano de lançamentos predefinido
  (o alvo é calculado na hora).
- **Melhorias:** PvP assíncrono contra times de outros jogadores, arenas com obstáculos diferentes.

### E — Quiabo Merge

- **Mecânica central:** fusão com física (estilo Suika) + **Maxixe invasor** (experimental: não funde e só
  sai quando uma fusão acontece encostada nele).
- **Controles:** um dedo desliza a peça no topo e solta.
- **Ciclo:** soltar → fundir → combos → peças maiores → pote enche → perigo → transborda → recorde/coleção.
- **Escada:** Fatia verde → amarela → laranja → rosa → roxa → turquesa → **Mini Quiabo** → **Quiabo Mocassim**
  → Quiabo Lendário (de skate, pose do logo). Ninguém é descaracterizado.
- **No vídeo:** fusões básicas, "NOVO NA COLEÇÃO", Maxixe invasor, corte +1:20, combo x7 que cria o Quiabo
  Mocassim, "PERIGO!" com a linha piscando, "UFA!", Maxixe estourando por fusão encostada, transbordamento,
  novo recorde, coleção 8/9 e evento semanal.
- **Progressão:** coleção permanente, eventos (Fatia Dourada), recordes, skins de pote.
- **Diferenciais:** a escada usa o próprio universo; o invasor cria decisões de posicionamento.
- **Viralização:** boa ("quase perdi", "criei o lendário"); é um formato que já funciona nos vídeos atuais.
- **Monetização:** reviver (limpar o topo), skins, eventos.
- **Complexidade:** 1–2 meses (o mais barato).
- **Riscos:** gênero com clones; teto de profundidade.
- **Limitações:** IA heurística de posicionamento com imprecisão proposital.
- **Melhorias:** modos de desafio (pote estreito, gravidade baixa), coleção com fichas de personagem.

### F — Quiabo Chaos (híbrido) — "a galera é a sua arma"

- **Mecânica central (uma só):** **guiar uma multidão física.** Você move o Quiabo; os Mini Quiabos o seguem
  como um enxame com massa e empurrão e esmagam os Maxixes no contato. Não existe arma: a galera é o dano
  e também a vida (perder unidades é perder força).
- **Sistemas complementares (escolhidos, não somados):**
  - **portais no chão** (de C) multiplicam **unidade por unidade** quem atravessa: posicionar o enxame inteiro
    dentro do anel é a habilidade;
  - **cartas de nível** (de A) mudam o **comportamento** da galera, não um número de arma: Mini Quiabo
    Explosivo → Reação em Cadeia (Maxixes atingidos também explodem) → evolução **Tornado de Quiabos**
    (a galera gira em volta do herói e tritura tudo);
  - **física** (de D): empurrões, arremessos, cascatas de explosão;
  - **perigos** que custam unidades e o **chefão escalável**: a galera sobe no Jiló Rei Gigante e ele a
    sacode para longe ("SACUDIU A GALERA!").
- **Controles:** um dedo, joystick flutuante.
- **Ciclo:** juntar galera (portais, recrutador) → esmagar hordas → cartas que mudam o enxame → arriscar
  portais perto de perigos → chefão → replay.
- **No vídeo:** 3 Mini Quiabos, portal +12, portal x2 (cópia por unidade), carta Mini Quiabo Explosivo, x3,
  muro de Maxixes explodindo em cadeia, corte +1:30, ~450 na galera, evolução **TORNADO DE QUIABOS**,
  **REAÇÃO EM CADEIA x112**, rolo de espinhos, portal x2 levando a ~630, chefão gigante coberto de quiabos,
  três sacudidas, vitória e explosão em cadeia final, tela "CAOS TOTAL!" com **replay salvo para o TikTok**.
- **Progressão na partida:** tamanho da galera, cartas de comportamento, evolução. **Permanente:** novos
  tipos de mini (Dourado, de Boné), novos líderes, arenas, conquistas ("galera de 1.000").
- **Por que é diferente dos outros cinco:** em A você é um herói que atira; em C você corre numa pista; aqui
  o seu "personagem" é a multidão inteira, numa arena aberta, e a física dela é o jogo. O número da galera é
  ao mesmo tempo pontuação, vida e espetáculo.
- **Viralização:** a mais alta: "de 3 para 1.000", "o tornado de quiabos", "o chefão sacudindo 400 quiabos",
  "reação em cadeia de 200". O botão de replay já pensa no TikTok.
- **Monetização:** reviver mantendo metade da galera, skins de galera, líderes, passe de temporada com
  arenas; nada de pay-to-win (cartas são da partida).
- **Complexidade:** 4–5 meses. O ponto crítico é **desempenho**: 600–1.000 unidades em Android intermediário
  exigem renderização em lote (WebGL/instancing) e física simplificada (campo de densidade, como no protótipo).
- **Riscos:** legibilidade com muita coisa na tela (o protótipo já usa anel no herói e contador da galera);
  equilíbrio entre "galera grande demais" e desafio; desempenho em celular.
- **Limitações do protótipo:** um líder, uma arena infinita, 6 cartas, perigos e portais posicionados pelo
  roteiro (as regras de passagem, cópia e perda são reais).

## 6. Notas (0 a 10) — hipóteses de design, não testes com jogadores

| Critério | A Survivors | B Tower | C Army | D Arena | E Merge | F Chaos |
|---|---|---|---|---|---|---|
| 1. Diversão potencial | 8 | 6 | 7 | 7 | 7 | **9** |
| 2. Facilidade de aprendizado | 9 | 7 | **10** | 7 | **10** | 8 |
| 3. Rejogabilidade | 8 | 6 | 5 | 7 | 8 | **9** |
| 4. Profundidade estratégica | 7 | 7 | 4 | **8** | 6 | **8** |
| 5. Satisfação visual | 8 | 5 | 8 | 7 | 7 | **9** |
| 6. Originalidade | 4 | 6 | 3 | 7 | 5 | **8** |
| 7. Fidelidade ao universo | 7 | 7 | 7 | 8 | 8 | **9** |
| 8. Potencial de viralização | 7 | 5 | 8 | 8 | 7 | **9** |
| 9. Potencial de retenção | 8 | 6 | 5 | 7 | 7 | **8** |
| 10. Potencial de monetização | 8 | 6 | 7 | 7 | 6 | **8** |
| 11. Viabilidade técnica (dev independente) | 7 | **9** | 8 | 6 | **9** | 6 |
| **Média** | 7,4 | 6,4 | 6,5 | 7,2 | 7,3 | **8,3** |

## 7. Limitações dos protótipos

- São **vídeos**, não jogos: não há toque real; o jogador é uma IA com limites de velocidade humanos.
- Renderização em CPU (Cairo): ótima para vídeo reproduzível, **não** é a tecnologia do produto final.
- A prévia (540×960, 30 fps) e o final (1080×1920, 60 fps) divergem levemente porque as decisões do roteiro
  são checadas por quadro; cada modo é 100% reproduzível com a mesma seed.
- Os números de equilíbrio foram ajustados para o vídeo ter começo, meio e fim em ~50 s, não para uma
  partida real de 5 minutos.

## 8. Ajustes de roteiro (transparência)

Tudo que aparece segue as regras simuladas; estes são os pontos em que o roteiro ajudou o vídeo a ser
legível:

- **Cortes de tempo:** a simulação continua sem desenhar; o vídeo mostra "+1:40" etc. Nos cortes do A e do F,
  a barra de XP é completada até 60–90% para a carta seguinte cair na tela.
- **Cartas planejadas:** as escolhas visíveis seguem um plano (ex.: a evolução aparece no meio do vídeo); as
  cartas ocultas seguem uma ordem de build fixa. Nas cenas finais, os níveis são aplicados sem menu para não
  interromper o chefão (num jogo real o menu apareceria ou haveria a opção "auto").
- **Tower:** os andares 8 e 10 são escalados para a força real do herói naquele momento, e o guardião da saída
  fica de propósito fora de alcance sem a Baba de Quiabo (é a decisão que o andar quer mostrar).
- **Arena:** as fatias do jogador recebem metade do dano dos Maxixes (afinação para o time aguentar o chefão)
  e a ordem de lançamentos é planejada (o alvo e o ângulo são calculados na hora).
- **Survivors:** a vida do herói não deixa a partida terminar no meio do vídeo (na versão final ele nunca
  chegou perto disso).
- **Army/Chaos:** portões, gaiolas, portais e perigos são posicionados pelo roteiro; quantos entram, se
  multiplicam ou morrem é simulado.

## 9. Próximos passos sugeridos

1. Escolher (ou combinar) o conceito. Recomendado: **F com o metagame de A**.
2. Protótipo **jogável** do F em navegador/PWA: TypeScript + **PixiJS** (lotes de sprites para 1.000 unidades),
   física própria de círculos e campo de densidade, toque real; 1 arena, 6 cartas, 1 chefão; medir duração
   média das partidas e "jogar de novo" com 10–20 pessoas.
3. Só depois: Capacitor para Android, persistência local, desafios diários por seed, rankings (Cloudflare
   Workers + D1), anúncios recompensados opcionais.
4. Creator Mode interno sobre o mesmo motor (roteiro + parâmetros + seed + câmera → vídeo).

## 10. Como reproduzir

```powershell
.venv\Scripts\python game-design-lab\render.py all
.venv\Scripts\python game-design-lab\render.py compare
```

| Conceito | Seed | Parâmetros principais (`lab/concepts/<nome>.py`, `PARAMS`) | Render final* |
|---|---|---|---|
| survivors | 11 | velocidade 330, spawn 1,5/s + 0,085/s por segundo, HP inimigo x2 a cada 66 s, chefão 2.050 | ~7 min |
| tower | 5 | carga da Baba 6 lutas, armadilha −30%, andares 1/2/8/10 desenhados | ~3 min |
| army | 21 | 400 px/s, atrito 0,42/s, chefão 2.600 | ~2,5 min |
| arena | 3 | estilingue 2.000 px/s, lançado x3, chefão 1.400 | ~2 min |
| merge | 8 | gravidade 2.600, 4 subpassos, invasor a cada 11 peças | ~3 min |
| chaos | 13 | 340 px/s, limite 950 minis, dano 9/s por mini, chefão 7.800 | ~6 min |

\* Num i7-8565U (4 núcleos). Prévia `--preview` em 1–3 min. Cada render grava `<vídeo>.json` com a seed,
os parâmetros, os cortes e os momentos marcados.
