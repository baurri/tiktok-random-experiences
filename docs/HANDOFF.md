# Handoff: estado do projeto (Quiabo Mocassim)

## O que é
Estúdio autônomo no PC do usuário (Windows, Python 3.13, `.venv`). Ele gera vídeos verticais 1080×1920 de arte algorítmica com som procedural e posta no TikTok (conta **Quiabo Mocassim**) em horários agendados. O painel web fica em **http://studio.localhost** (porta 80).

## Estrutura
- `engine/`: motor de vídeo.
  - `styles.py`: 13 estilos, cada um com um modo musical fixo.
  - `mechanics/`: 10 regras (`multiply`, `pendulum`, `arcs`, `shatter`, `orbits`, `grow`, `escape`, `spiro`, `chain`, `drops`), com o registro e os `MOODS` em `__init__.py`.
  - `audio.py`: síntese sonora, grooves e reverb.
  - `render.py`: Cairo + OpenCV, enviando para o FFmpeg.
  - `hooks.py`: cerca de 60 ganchos.
  - `generate.py`: monta o vídeo e impõe a **duração de 62–90s** (o Creator Rewards paga só vídeos com mais de 1 min).
- `app/`:
  - `config.py`: padrões, sobrescritos por `data/settings.json`.
  - `db.py`: SQLite em `data/app.db`.
  - `planner.py`: 6 posts/dia, sem repetir estilo/regra.
  - `worker.py`: threads de render (30h antes) e de post.
  - `tiktok.py`: OAuth com PKCE + Direct Post FILE_UPLOAD (**ainda não testado ao vivo**).
  - `server.py`: FastAPI.
  - `static/`: painel com timeline, player e as ações pular / gerar outro / postar agora.
- `scripts/`:
  - `render_sample.py`: amostras (`--preview` para rascunho).
  - `verify_rule.py`: auditoria da regra do portal.
  - `tiktok_login.py`: autorização única.
  - `install_autostart.ps1`: tarefa agendada.
- `site/`: páginas legais públicas (GitHub Pages) + arquivos de verificação do TikTok.
- `docs/operacao.md`: guia de operação, TikTok e Tailscale. `docs/catalogo.md`: catálogo de 20 regras × 20 estilos (✅ = feito).

## Infra
- **Rodando:** tarefa agendada do Windows "RandomVideoStudio". Usa o `D:\Python\pythonw.exe` (sem janela), inicia no login e tem um vigia a cada 2 min que religa se cair. O `run.py` carrega o `.venv` sozinho.
- **Atualizar o código:** `Stop-ScheduledTask -TaskName RandomVideoStudio`; o vigia sobe a versão nova em até 2 min.
- **Log:** `data/studio.log`. A pasta `data/`, onde ficam o banco, os vídeos, o `settings.json` com as chaves e o token, é ignorada pelo git.
- **Git:**
  - `origin` = github.com/baurri/tiktok-random-experiences (privado). A branch local `main` tem **commits ainda não enviados**: guia do TikTok, docs legais, `site/` e arquivos de verificação.
  - `site` = github.com/baurri/quiabo-mocassim (público, Pages). Publica-se só a pasta `site/`, com `git subtree split --prefix site main` e push do hash para `site:main`.
  - **Regra do usuário:** antes de QUALQUER push, mostrar `git remote -v`, a branch local e a remota, e pedir um "sim" explícito para aquele push.

## TikTok: onde parou
- App criado no portal com: Desktop, Login Kit (redirect `http://localhost:8765/callback/`), Content Posting API com Direct Post, e os escopos `user.info.basic`, `video.upload`, `video.publish`.
- Prefixo `https://baurri.github.io/quiabo-mocassim/` verificado. Termos e privacidade estão em `/terms.html` e `/privacy.html`.
- **Sandbox criado, e as chaves do Sandbox já estão em `data/settings.json`.** Elas nunca vão para o git.
- O formulário de produção não salva sem um vídeo de demonstração; isso fica para a auditoria.

## Próximos passos
1. A conta Quiabo Mocassim precisa estar **privada** e ser *Target user* do Sandbox.
2. Rodar `.venv\Scripts\python scripts\tiktok_login.py`. O usuário faz o login e autoriza no navegador, e o token vai para `data/tiktok_token.json`.
3. No painel, usar **Postar agora** num vídeo pronto e conferir no perfil (SELF_ONLY). Corrigir o `app/tiktok.py` se a API reclamar.
4. **Para a auditoria:** as regras de Direct Post exigem que o criador confirme cada post, numa tela com o nickname, a privacidade escolhida pelo usuário (sem valor padrão), toggles de comentário/dueto/stitch e um texto de consentimento. Propostas:
   - **(a)** tela de aprovação em lote no painel; ou
   - **(b)** enviar como rascunho para a inbox (Upload to TikTok), e o usuário publica pelo celular.

   Depois, gravar o vídeo de demonstração com o Sandbox e enviar para revisão.
5. **Backlog criativo:** 7 estilos (Deserto, Tóquio, Candy, Lava, Gelo, Bauhaus, Mandala) e 10 regras (Encontro gera, Plinko, Corrida, Território, Labirinto, Árvore, Revoada, Dominó, Atratores, Torre).
   - Padrões: regra prometida é cumprida à risca (sem veto escondido), loop perfeito, ritmo ajustado só por parâmetros visíveis ou busca na simulação, som agradável e sem caos.
6. **Opcional:** Tailscale (`tailscale serve --bg 80`) para abrir o painel no celular.
