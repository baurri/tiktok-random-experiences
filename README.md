# Tiktok Random Video

Gerador autônomo de vídeos verticais (1080×1920) com imagem e som procedurais, com postagem agendada no TikTok.

## Status

- [x] **Etapa 1**: motor generativo (mecânica `multiply` + estilos `cyberpunk`, `zen`, `clean`), som sintetizado e exportação MP4
- [ ] **Etapa 2**: ~20 estilos e novas mecânicas (10 regras: `multiply`, `pendulum`, `arcs`, `shatter`, `orbits`, `grow`, `escape`, `spiro`, `chain`, `drops`; 13 estilos)
- [x] **Etapa 3**: banco SQLite, planejador (6 posts/dia), workers de render e postagem, cliente da TikTok Content Posting API (pronto, aguardando o app de desenvolvedor)
- [x] **Etapa 4**: painel web com timeline passado/presente/futuro e player, desktop e celular (via Tailscale)

**Operação, TikTok e Tailscale:** veja [docs/operacao.md](docs/operacao.md). Para subir tudo: `.venv/Scripts/python run.py` e abrir **http://studio.localhost**.

## Rodando

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python scripts/render_sample.py --style zen --duration 60
.venv/Scripts/python scripts/render_sample.py --style cyberpunk --preview   # rascunho rápido 540x960
```

Os vídeos são gravados em `output/samples/`, junto com um `.json` de metadados. A *seed* reproduz o mesmo vídeo.

**Duração:** de 62 a 90s. O Creator Rewards do TikTok só paga vídeos com mais de 1 minuto, e o motor recusa durações fora dessa faixa (exceto com `--preview`).

## Arquitetura do motor

| Arquivo | Papel |
|---|---|
| `engine/styles.py` | Estilo = dados: paleta, formas, rastro, brilho, escala musical, instrumento, drone, reverb |
| `engine/mechanics/` | A "física". Simula o vídeo inteiro e devolve uma `Timeline` (estados por frame + eventos sonoros) |
| `engine/audio.py` | Cada evento vira uma nota na escala do estilo. Inclui drone, riser na implosão, reverb e master |
| `engine/render.py` | Desenha com Cairo, aplica brilho com OpenCV e envia os frames para o FFmpeg (H.264 + AAC) |
| `engine/hooks.py` | Textos de gancho dos primeiros segundos |
| `engine/generate.py` | Orquestra tudo: estilo + mecânica + seed → MP4 + JSON |
