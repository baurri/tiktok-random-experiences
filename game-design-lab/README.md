# QuiaboMocassim — Game Design Lab

Ambiente isolado de protótipos de jogabilidade. Ele **não altera** o estúdio de vídeos do TikTok:
`engine/` e `app/` só são importados (sprites, fonte Lilita One, síntese de música), nunca modificados.

Avaliação completa, notas e recomendação: [GAME_DESIGN_REPORT.md](GAME_DESIGN_REPORT.md).

## Vídeos

Ficam em `videos/` (ignorados pelo git: são grandes e reproduzíveis pela seed).

| Arquivo | Conceito |
|---|---|
| `01_quiabo_survivors.mp4` | A — Survivors (hordas, cartas, evolução, chefão) |
| `02_quiabo_tower.mp4` | B — Tower (traçar a rota pelos andares) |
| `03_quiabo_army.mp4` | C — Army (multiplicação de exército) |
| `04_quiabo_arena.mp4` | D — Arena (física + estilingue) |
| `05_quiabo_merge.mp4` | E — Merge (fusões estilo Suika) |
| `06_quiabo_chaos.mp4` | F — Chaos (híbrido: a galera é a sua arma) |
| `00_comparativo_conceitos.mp4` | Melhores momentos dos seis |

Cada vídeo tem um `.json` ao lado com seed, parâmetros, cortes de tempo e os momentos marcados.

## Reproduzir

```powershell
.venv\Scripts\python game-design-lab\render.py survivors             # 1080x1920, 60 fps
.venv\Scripts\python game-design-lab\render.py survivors --preview   # rascunho 540x960, 30 fps (rápido)
.venv\Scripts\python game-design-lab\render.py all                   # os seis
.venv\Scripts\python game-design-lab\render.py compare               # vídeo comparativo (depois dos seis)
```

Opções: `--seed N`, `--seconds N` (para antes), `--stills 5,12.5,30` (salva quadros PNG em `videos/stills/`).

## Estrutura

| Arquivo | Papel |
|---|---|
| `render.py` | CLI: escolhe o conceito, cria o diretor, grava o MP4 e o JSON |
| `lab/director.py` | Passo fixo de 60 Hz, gravação no FFmpeg, cortes de tempo (a simulação continua sem desenhar), log de sons |
| `lab/gfx.py` | Canvas em "pixels de design" 1080×1920, painéis/barras no estilo do estúdio, piso Memphis infinito |
| `lab/fx.py` | Partículas, números de dano, anéis de choque, impacto HQ, "puf", tremor de tela, flash, hit-stop |
| `lab/hud.py` | Dedo simulado (joystick, toque, arrasto), cartas de melhoria, aviso de chefão, tela de resultado |
| `lab/sfx.py` | Efeitos sintetizados + música do estúdio (`engine/audio.py`), seção de chefão, música abafada nos menus |
| `lab/concepts/*.py` | Um arquivo por conceito: `PARAMS` (ajustes), `Game` (regras + desenho), `script` (a sessão gravada) |
| `lab/compare.py` | Monta o comparativo a partir dos momentos marcados |

Cada conceito separa **regras** (`update`), **desenho** (`render`) e **roteiro** (`script`): os mesmos sistemas
podem virar um protótipo jogável ou um futuro Creator Mode sem reescrever a lógica.
