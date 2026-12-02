# Panela do Quiabo — protótipo 2

Jogo principal desde 02/12/2026, a partir do teste do protótipo 1 e da pesquisa "40 jogos mobile e o nosso jogo
perfeito" (`game-design-lab/reports/Jogos mobile virais e lucrativos.md`). Você solta peças numa panela; duas
iguais que se tocam viram a próxima da escada (6 fatias, Mini Quiabo, Quiabo Mocassim, Quiabo Lendário). O Maxixe
infiltrado não se junta e só estoura com uma fusão encostada nele. Se algo ficar parado acima da linha tracejada, a
panela transborda. Roda no navegador do celular, sem instalar, sem cadastro, sem anúncios e sem compras, e nada
sai do aparelho.

`index.html` é a Panela. A corrida com a galera (protótipo 1) continua guardada em `game.html`, e `lab.html` lista
as páginas de teste antigas. O código novo fica todo em `src/panela/`; `src/game/` não foi alterado.

## Modos

| Modo | Regras |
|---|---|
| Panela do Dia | As mesmas 80 peças para todo mundo no dia (#1 = 01/12/2026, pelo calendário do aparelho). Vale **uma** tentativa; sair no meio guarda os pontos da hora. Depois dela dá para treinar a mesma panela, sem valer. No último terço a panela "ferve": peças maiores e um Maxixe a cada 3 peças. |
| Panela livre | Sem fim, até transbordar. Os Maxixes vêm cada vez mais seguidos. Guarda o recorde. |
| Panela a dois | Um celular, duas pessoas, uma peça por vez. Quem fizer a panela transbordar perde. |

Pontos: cada degrau da escada vale o dobro (1, 2, 4… 128), então o que pontua é montar peças grandes. Somam-se
combo (+50% por fusão seguida depois de uma peça), peça dourada (×2, e o ouro passa para a peça nova), Maxixe
estourado (+10), dois Lendários juntos (banquete, +300) e panela completa (+100).

## Controles

- **Segure e arraste:** tocar na tela, em qualquer lugar, não mexe na peça. Com o dedo na tela, a peça anda junto com
  o movimento do dedo para os lados (1 para 1 na tela), a partir de onde ela estava, sempre dentro da panela. Na
  parede ela para e volta assim que o dedo vira.
- **Solte para jogar:** a peça cai onde está, e a linha guia e o círculo de onde ela vai cair seguem a peça. Com o
  dedo na tela, a guia fica mais forte e a peça para de balançar.
- **Toque rápido:** menos de 0,25 s, sem passar de 10 px do ponto onde começou, solta a peça onde ela já está.
- **Na espera entre duas peças (0,45 s):** soltar guarda a jogada, e a peça cai assim que a espera acaba. Tocar de
  novo antes disso cancela a jogada guardada, porque você voltou a mirar. Um segundo dedo é ignorado.
- **Panela a dois:** os mesmos controles. A peça do próximo jogador começa onde a última caiu.
- **Computador:** o mouse funciona igual (segurar o botão e arrastar). Pelo teclado, setas ou A/D movem e espaço ou
  Enter joga. Os números ficam no começo de `src/panela/main.ts` (`DRAG_GAIN`, `TAP_SLOP`, `TAP_MS`).

## Para espalhar

- **Cartão sem spoiler**: texto no estilo do Wordle (linha de cores com a melhor peça de cada décimo da panela,
  💥 onde transbordou) e imagem 1080×1350. Usa o compartilhamento do celular; no computador, copia o texto e
  oferece a imagem.
- **"Bate a minha?"**: o link leva o dia (ou a semente da panela livre), os pontos e, se quiser, um apelido:
  `?d=2&p=812&t=7&n=Lu`. Quem abre joga as mesmas peças, com a meta na tela. Se for a Panela do Dia de hoje e a
  pessoa ainda não jogou, vale como a tentativa dela.
- **Clipe de 15 s**: o jogo é determinístico, então guarda só as jogadas (passo e mira) e refaz o melhor momento
  num segundo canvas vertical 720×1280, gravado com o som do jogo, mais 2 s de cartela "Bate a minha?". Sai em MP4
  no Chrome, Edge e Safari, e em WebM no Firefox.
- **Robô**: o cartão compara com o Robô (um jogador bom e vencível) daquela Panela do Dia.

## Modo criança

Liga em "Modo criança" no menu. Um adulto escolhe o limite de tempo por dia (15 a 60 min ou sem limite). Antes de
compartilhar, gravar vídeo, abrir o WhatsApp, liberar mais tempo ou mexer nesse ajuste, aparece um portão de adulto
(uma multiplicação digitada no teclado). No modo criança não há campo de apelido, e a Panela a dois usa Amarelo e
Rosa. O limite não interrompe uma panela no meio: vale para a próxima.

## Temas do dia

Cada dia a Panela ganha um tema, igual para todo mundo e em todos os modos (do Dia, livre e a dois). O tema troca o
cenário atrás da panela (no lugar da cozinha) e a roupa das peças especiais (Mini Quiabo, Quiabo Mocassim e Quiabo
Lendário) em todo lugar: na panela, na escada do placar, no resultado, na imagem do cartão e no clipe de 15 s. A
panela pode ganhar um tom suave, e a cor de destaque do tema aparece em poucos detalhes (o anel da "próxima", o
anúncio do menu). Não mudam: as peças 0 a 5, o Maxixe, o Quiabo e o Jiló Rei na borda, as regras e os emojis do
texto do cartão.

- **No menu:** o anúncio "Tema de hoje", com o nome e uma frase, entra com uma animação na primeira vez de cada dia.
- **Surpresa:** as especiais do tema aparecem como silhueta na escada (menu e placar) até o jogador fazer cada uma
  naquele dia. Na primeira vez, aparece "ROUPA NOVA!". O tema `cozinha` não tem silhueta, porque as peças são as de
  sempre.
- **Os 11 temas:** `cozinha`, `restaurante`, `piquenique`, `praia`, `arraia`, `carnaval`, `roca`, `espaco`,
  `pirata`, `fliperama`, `natal`. As ideias de cada um estão em `game-design-lab/art-review/3-skins/temas.md`.

**Qual tema cai em cada dia** (`src/panela/themes.ts`, determinístico a partir do número do dia):

- **Rodízio:** a cada 11 dias comuns, todos os temas aparecem uma vez, numa ordem sorteada com semente fixa.
- **Sem repetir:** dois dias seguidos nunca têm o mesmo tema, e o mesmo tema evita voltar em menos de 6 dias.
- **Começo:** o dia #1 foi a cozinha. O tema dos próximos dias:

  | Dia | 02/12 | 03/12 | 04/12 | 05/12 | 06/12 | 07/12 | 08/12 | 09/12 |
  |---|---|---|---|---|---|---|---|---|
  | Tema | restaurante | piquenique | fliperama | praia | roca | natal | carnaval | espaco |

- **Datas especiais:** passam na frente do rodízio e não contam nele:
  - `natal` em 24 e 25/12;
  - `carnaval` de sábado a terça de Carnaval, calculado pela Páscoa (6 a 9/02/2027);
  - `arraia` em 13, 24 e 29/06.

**Arte:** cada tema fica em `public/themes/<id>/`:

| Arquivo | O que é |
|---|---|
| `bg.jpg` | o cenário, 720×1280 |
| `p6.png`, `p7.png`, `p8.png` | as especiais, 256×256, com o mesmo enquadramento de `merge/piece_06..08.png` |
| `theme.json` | `{"id", "name", "tagline", "accent": "#RRGGBB", "potTint": "#RRGGBB" ou null}` |

- **Download:** só o tema do dia é baixado.
- **Arquivo faltando:** cada arquivo volta sozinho para o da `cozinha` (cujas especiais têm a segunda perninha) e
  depois para a arte original: `scene/kitchen.jpg`, `merge/piece_06..08.png` e os nomes embutidos em `themes.ts`.
- **Tema sem nenhuma imagem própria:** o dia fica com a cara da cozinha, sem anúncio no menu.
- **Tom da panela:** é multiplicado só no corpo da panela; o fogão a gás desenhado embaixo dela mantém as cores.
- **Chamas animadas:** ficam sobre esse fogão desenhado em `merge/pot.png`, que aparece em todos os cenários. Cada
  tema pode deslocar, mudar o tamanho ou esconder as chamas em `themes.ts` (por enquanto, nenhum precisou).

**Testar:**

- **Forçar um tema:** `?theme=praia` força um tema e não salva nada sobre ele (sem silhuetas, para ver a arte).
- **Conferir a arte:** `node game-prototype/review/themes/shoot.mjs` lista os arquivos de cada tema e fotografa o
  menu e uma panela com as especiais de cada tema que já tem arte. Usa o Edge sem janela e o servidor de
  desenvolvimento aberto, e salva em `review/themes/`, pasta fora do git.

**Atenção:** `tools/site.ts` só copia as pastas da sua lista `FOLDERS`, e `themes` ainda não está nela. Sem isso, o
site publicado fica sempre com a cozinha.

## Baba e sementinhas

Detalhe de desenho (`src/panela/view/goo.ts`). A fusão continua instantânea na física, com as mesmas regras e o mesmo
tempo; a tela só reconta o momento, em cerca de 0,35 s.

| Tempo | Fusão de dois quiabinhos (peças 0 a 5) |
|---|---|
| 0 a 0,09 s | A bolha de cada um estoura como baba da própria cor: a casca se rasga, gotas gosmentas voam para longe da fusão (a maior puxa um fio que estica e arrebenta) e um ou dois pingos caem e somem. |
| 0,04 a 0,17 s | Os dois quiabos sem bolha deslizam um para o outro e se juntam. |
| 0,17 a 0,27 s | Nasce uma bolha de baba da cor nova em volta do quiabo, crescendo com um pouco de elástico. |
| 0,27 a 0,46 s | A bolha vira a peça de verdade, que balança como gelatina (achata e estica) até parar. |

- **Especiais (6 a 8):** já são quiabos, então dois deles se espremem um contra o outro e espirram baba verde. A
  especial nova "choca": a bolha estoura numa coroa de gotas. Nos temas do dia, usa a arte do tema e solta também
  gotas na cor de destaque.
- **Peça dourada:** a baba puxa para o dourado.
- **Sementinhas:** ovais creme ou verde-claro que giram, caem e somem. Voam no Maxixe estourado (junto com baba verde),
  no banquete dos Lendários (com baba dourada), ao transbordar (saem da peça acima da linha), ao nascer um Lendário e
  na panela completa.
- **Leve no celular:** gotas, sementes, quiabos e bolhas são reaproveitados, sem criar objetos depois do aquecimento.
  As texturas são desenhadas uma vez em canvas 2D (o quiabo sem bolha é desenhado no código, sem imagem gerada).
- **Menos movimento:** com `prefers-reduced-motion`, as duas peças só se desfazem na nova, sem gotas voando nem
  gelatina, com poucas sementes lentas e a tela tremendo menos.
- **Conferir:** `node game-prototype/review/fx/shoot.mjs` testa os controles (toque, mouse, teclado, espera, Panela a
  dois) e fotografa quadro a quadro uma fusão, um Maxixe estourando, uma especial chocando, uma fusão dourada, o
  banquete, o transbordo, a versão com menos movimento e um tema. Salva em `review/fx/` e monta a folha
  `review/fx/sheet.jpg`. Usa o Edge sem janela e o servidor de desenvolvimento aberto.

## Equilíbrio sem navegador (Panela)

```powershell
node game-prototype/tools/panela_sim.ts daily --n 40 --bot center,casual,good   # Panela do Dia
node game-prototype/tools/panela_sim.ts free --n 25 --bot robot                 # modo livre com o robô forte
node game-prototype/tools/panela_sim.ts duo --n 30                              # dois jogadores
node game-prototype/tools/panela_check.ts                                      # replays idênticos (base do clipe) e quique
node game-prototype/tools/panela_daily.ts 1 60                                 # robô testa os dias #1..#60
```

Jogadores automáticos: `center` solta tudo no meio sem pensar; `casual` mira com erro e às vezes solta à toa;
`good` procura a peça igual e a fusão ao lado do Maxixe; `robot` testa cada posição numa cópia da panela. Na última
calibragem (02/12/2026, depois de tirar o quique exagerado; 40 panelas de cada): na Panela do Dia, `center`
transborda em 62% e faz mediana de 679 pontos, `casual` em 32% (966), `good` em 18% (1.129) e `robot` em 0%
(1.257); com 200 panelas, `center` fica em 62%, `casual` em 43% e `good` em 24%. No modo livre o robô dura mediana
de 151 peças contra 97 do `center`, com 3,5 vezes os pontos. Na Panela a dois (dois `casual`), a partida vai até a
peça 75 (mediana). A física quica pouco: a peça que cai sobe uns 2 a 5 px e para, e afastar peças sobrepostas nunca
vira velocidade (antes, uma fusão chegava a jogar peças para fora da tela). `panela_daily.ts` escreve
`public/panela/daily.json`: a semente de cada dia (o robô forte precisa conseguir completar; se não, troca a
sequência) e o resultado do rival `good`, que aparece no cartão. `--rules '{…}'`, `--R '{…}'` e `--line 90` testam
outras regras sem editar o código; todos os números ficam em `src/panela/sim/rules.ts`.

### Atalhos de teste (Panela)

| Parâmetro | Efeito |
|---|---|
| `?bot=1` | o robô joga uma panela livre (`&mode=daily` ou `&mode=duo` para os outros modos); nada é salvo |
| `?speed=4` | acelera o tempo |
| `?tutorial=1` | mostra as dicas da primeira partida de novo |
| `?theme=praia` | força um tema do dia (veja "Temas do dia"); nada é salvo |

### Estrutura (Panela)

| Arquivo | Papel |
|---|---|
| `index.html`, `src/panela/panela.css` | Página e telas em HTML por cima do jogo |
| `src/panela/main.ts` | Menu (com o robô jogando atrás), partidas, pausa, resultado, desafio, Panela a dois, clipe |
| `src/panela/sim/rules.ts` | Todos os números: tamanhos, pontos, física, regras de cada modo |
| `src/panela/sim/pot.ts` | Física, fusões, Maxixe, linha de perigo, pontos, registro das jogadas |
| `src/panela/sim/seq.ts`, `daily.ts` | Ordem das peças por semente; numeração e semente da Panela do Dia |
| `src/panela/sim/bot.ts` | Jogadores automáticos e o Robô |
| `src/panela/themes.ts` | Temas do dia: lista, nomes embutidos, ajuste das chamas, sorteio do dia, datas especiais, carregamento com reservas |
| `src/panela/view/potView.ts` | Desenho com PixiJS (o mesmo para o jogo e para o clipe) |
| `src/panela/view/goo.ts` | Baba de quiabo nas fusões e sementinhas nas explosões (só desenho) |
| `src/panela/view/heat.ts` | Calor da partida em 4 estágios: chamas sobre o fogão desenhado na panela, brilho, vapor, bolhas |
| `src/panela/view/cast.ts` | O Quiabo e o Jiló Rei na borda da panela: reações, rugido, o Jiló jogando os Maxixes |
| `src/panela/view/assets.ts` | Carrega peças, panela, folhas dos personagens e a arte do tema do dia |
| `src/panela/clip.ts`, `share.ts` | Clipe de 15 s; texto, imagem e link do desafio |
| `src/panela/kids.ts`, `store.ts`, `audio.ts` | Modo criança; o que fica salvo no aparelho; som com saída para o clipe |
| `public/themes/<id>/` | Arte de cada tema do dia (cenário, especiais, `theme.json`) |

Sons e música são os do protótipo 1. As peças 0 a 5 (opção A da revisão de arte) e os temas do dia são arte nova.

---

# Protótipo 1 (guardado): Quiabo: A Galera

Protótipo do conceito F (a galera é a sua arma) com a Panela da Galera (merge) como bônus de fim de mapa.
É isolado: só **lê** as folhas de sprites originais em `assets/sprites/` e não mexe em `engine/`, `app/`
nem no estúdio de vídeos do TikTok.

Estado: **marco 2, jogável, guardado** (no teste, segurar o Quiabo para cima vencia tudo). `game.html` tem um mapa
completo: 3 fases (A Horta, Rua dos Maxixes, Feira do Jiló), o chefão Jiló Rei e a Panela da Galera. A maior peça
feita na Panela vira bônus de Mini Quiabos no começo da partida seguinte.

## Rodar

```powershell
npm --prefix game-prototype install
npm --prefix game-prototype run dev          # http://localhost:5173/ (Panela) e /game.html (galera)
npm --prefix game-prototype run dev:phone    # abre na rede local: use o endereço "Network" no celular
```

No app do Claude, a configuração `game-prototype` em `.claude/launch.json` abre o mesmo servidor no painel do navegador.

## Como se joga

- **Arrastar o dedo** (em qualquer lugar da tela) guia o Quiabo Mocassim; no computador, setas ou WASD.
- A **galera** de Mini Quiabos segue o Quiabo e briga sozinha com os Maxixes que chegam perto. Ela é a arma e a
  vida: cada mordida de Maxixe derruba um mini; sem galera, o Quiabo fica exposto.
- **Portais**: passe pelo lado que quiser (+N, ×N, "?" sorteado, ou perda em %). **Gaiolas** soltam minis.
  **Rolos de espinho** atravessam o corredor: espere ele passar.
- **LANÇAR** (botão ou espaço) arremessa parte da galera no maior grupo de Maxixes, ou em cima do Jiló Rei.
- **Cartas**: a cada nível, escolha 1 de 3 poderes (dano, reforço, velocidade, ímã de galera…).
- **Jiló Rei**: pisa (aviso vermelho no chão), ruge chamando Maxixes e sacode os minis que escalam nele.
- **Panela**: arraste para mirar e solte para jogar a peça. Peças iguais se fundem; o Maxixe infiltrado estoura
  quando há uma fusão do lado dele.

### Atalhos de teste (na URL)

| Parâmetro | Efeito |
|---|---|
| `?bot=1` | o jogo se joga sozinho (o mesmo bot das simulações) |
| `?speed=3` | acelera o tempo |
| `?seed=42` | mesma partida sempre |
| `?fase=4&minis=400` | pula direto para o chefão com 400 minis (`fase=2`, `fase=3` também) |
| `?panela=1&minis=240` | vai direto para a Panela |

### Primeira partida

Na primeira partida aparecem dicas curtas (arrastar, gaiola, portal, LANÇAR, rolo, pisão do Jiló, Panela) que somem
quando o jogador faz a ação. Para rever: botão "Rever as dicas" no menu, ou `?tutorial=1` na URL.

### Equilíbrio sem navegador

As regras do jogo (`src/game/sim/`) não dependem de gráficos, então o Node roda partidas inteiras com o bot:

```powershell
node game-prototype/tools/sim.ts            # 5 partidas: duração de cada fase, galera, chefão, Panela
node game-prototype/tools/sim.ts 7 --trace  # uma partida, linha a linha
```

`--casual` troca o bot bom por um "jogador mediano" (escolhe o portal errado às vezes, cruza o rolo sem esperar,
foge de só metade dos pisões, reage devagar ao LANÇAR, pega cartas ao acaso). Na última calibragem: bot bom vence
10 de 10 (chefão em 14–44 s) e o casual vence 27 de 30, perdendo quando chega ao chefão com a galera pequena.
Todos os números ficam em `src/game/sim/config.ts`.

## Gerar e recortar a arte

1. `tools/gen_sheets.py <folha>` chama o Nano Banana 2 (`tools/nano.py`) com as referências originais de
   `assets/sprites/` e salva a tentativa em `art-gen/` (fora do git). A chave fica em `.env.local`
   (`GEMINI_API_KEY=...`, fora do git). Cada chamada fica registrada com o custo estimado em
   `art-gen/ledger.jsonl`, e o script para sozinho no teto aprovado (`BUDGET_USD` em `tools/nano.py`).
   ```powershell
   .venv\Scripts\python game-prototype\tools\gen_sheets.py --list
   .venv\Scripts\python game-prototype\tools\gen_sheets.py mini_run
   .venv\Scripts\python game-prototype\tools\nano.py spent
   ```
2. A tentativa escolhida é copiada para `art-src/` com o nome final.
3. `tools/cut_all.py` recorta todas as folhas em `public/frames/` (remove o fundo branco, alinha os pés no
   chão e a cabeça no lugar, iguala a escala) e `tools/cut_merge.py` recorta as peças e a panela em `public/merge/`.
   ```powershell
   .venv\Scripts\python game-prototype\tools\cut_all.py
   .venv\Scripts\python game-prototype\tools\cut_merge.py
   ```

## Estrutura do jogo

| Arquivo | Papel |
|---|---|
| `game.html`, `src/game/game.css` | Página e interface (placar, cartas, telas) em HTML por cima do jogo |
| `src/game/main.ts` | Fluxo de telas, controles (toque/teclado), laço de tempo fixo de 60 Hz |
| `src/game/sim/config.ts` | Todos os números: herói, minis, Maxixes, portais, chefão, Panela, mapa das 3 fases |
| `src/game/sim/world.ts` | Regras das fases e do chefão (galera, combate, portais, gaiolas, rolos, cartas) |
| `src/game/sim/panela.ts` | Física e fusões da Panela |
| `src/game/sim/cards.ts`, `bot.ts`, `rng.ts` | Cartas de nível, jogador automático, sorteio com semente |
| `src/game/view/*.ts` | Desenho com PixiJS: mundo, Panela, efeitos; `assets.ts` carrega as folhas de animação |
| `src/game/audio.ts` | Sons e música sintetizados no navegador (sem arquivos de áudio) |
| `tools/sim.ts`, `tools/trace1.ts` | Partidas automáticas no terminal (equilíbrio e depuração) |

## Som

`tools/render_audio.py` gera os sons com o motor do próprio estúdio (só importa, não altera): os efeitos do banco
dos vídeos de conceito (`game-design-lab/lab/sfx.py`) e loops de música de 16 compassos do sintetizador do estúdio
(`engine/audio.py`), um estilo por fase (arcade, synthwave, floresta), cyberpunk no chefão e lofi na Panela. Cada fase
tem uma versão calma e uma agitada com a mesma harmonia; o jogo mistura as duas conforme a briga.

```powershell
.venv\Scripts\python game-prototype\tools\render_audio.py
```

## Cenário

Portais, gaiola, rolo, chão e muros das fases, muralha do Jiló e cozinha da Panela foram gerados no Nano Banana 2
(`gen_sheets.py scene_props portals floor_roxo … kitchen`) e recortados por `tools/cut_scene.py` em `public/scene/`.

## Publicado

Dois endereços, cada um numa versão:

| Endereço | O que está lá |
|---|---|
| **https://quiabo-mocassim.pages.dev/** (Cloudflare Pages, projeto `quiabo-mocassim`, sem ligação com git) | **Protótipo 2** desde 02/12/2026: a Panela na raiz e a galera em `/galera` |
| **https://baurri.github.io/quiabo-mocassim/jogo/** (GitHub Pages, repositório `baurri/quiabo-mocassim`) | Ainda o **protótipo 1** (a galera) |

`npm run site` faz o build e monta `dist-site/` (ignorada pelo git): a Panela como `index.html`, a galera como
`galera.html`, só as pastas públicas que os dois jogos carregam (as páginas de teste e `public/art/` ficam de fora) e
uma tag `<base href="./">` nas duas páginas. Sem ela, o Cloudflare serve `galera.html` como `/galera` e o PixiJS
procura as imagens em `/galera/frames/…`. O script também procura no resultado cada valor dos arquivos `.env` e
apaga a pasta se achar algum.

Para atualizar o Cloudflare, na raiz do repositório:

```powershell
npm --prefix game-prototype run site
```

```powershell
npx wrangler pages deploy game-prototype/dist-site --project-name quiabo-mocassim --branch main
```

Para levar o protótipo 2 ao GitHub Pages: copie o conteúdo de `dist-site/` para `site/jogo/`, faça o commit e
publique a pasta `site/` como descrito em `docs/HANDOFF.md` (`git subtree split --prefix site main` e push do hash
para `site:main`, sempre com a confirmação do destino antes do push). As páginas do site e os arquivos de
verificação do TikTok não são tocados.

## Primeiro teste (descartado): esqueleto vetorial


1. `tools/build_art.py` recorta cada personagem das folhas originais e **remove braços e pernas**. Um polígono
   segue o contorno do corpo, e um contorno preto novo só é desenhado onde o corte passou pelo verde.
   Saída: `public/art/*.png` + `public/art/rig.json` (ombros, quadris, cores).
   ```powershell
   .venv\Scripts\python game-prototype\tools\build_art.py
   ```
2. `src/rig.ts`: o corpo é a arte original; braços e pernas são tubos vetoriais no mesmo traço grosso
   (estilo *rubber hose*), com punhos, mocassins, meias listradas e botas. A pose só diz onde ficam mãos e pés:
   os tubos curvam para manter o comprimento, então dá para gerar qualquer número de quadros.
3. `src/clips.ts`: cada animação é uma função da fase do ciclo (andar e correr de frente, de costas e de lado,
   parado, comemorar, escalar, voar, atacar, levar dano, rugido, pisão). `travel` diz quanto o chão anda por
   ciclo, para o pé não escorregar.
4. `src/bake.ts`: para a multidão, todos os quadros viram um único atlas de textura (um desenho de GPU para
   centenas de minis). O herói e o chefão são desenhados ao vivo, a 60 quadros por segundo.

## Telas de depuração

- `frames.html?g=Maxixe`: abre direto num personagem.
- `anim.html?c=hero&clip=run&speed=0.25`: teste antigo, direto num personagem/animação.
- `anim.html?strip=mini&clips=walk,run&cols=6`: todos os quadros de cada animação lado a lado.
- `anim.html?atlas=0.22`: quadros pré-desenhados ao lado do esqueleto ao vivo (devem ser idênticos).

## Estrutura

| Arquivo | Papel |
|---|---|
| `tools/build_art.py` | Recorte dos corpos e exportação da arte (Python do estúdio, só leitura das folhas) |
| `src/art.ts` | Carrega `rig.json` e as texturas |
| `src/rig.ts` | Esqueleto: corpo + tubos vetoriais, pés e mãos |
| `src/defs.ts` | Medidas e cores de cada personagem (Quiabo, Mini Quiabo, Maxixe, Jiló Rei) |
| `src/clips.ts` | Animações procedurais |
| `src/bake.ts` | Atlas de quadros para multidões |
| `src/pages/anim.ts`, `src/pages/crowd.ts` | Página antes × depois e teste da galera |
