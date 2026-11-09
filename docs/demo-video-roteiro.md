# Roteiro: vídeo de demonstração para a auditoria do TikTok

**Objetivo:** mostrar ao revisor, de ponta a ponta e no **Sandbox**, como o Quiabo Mocassim usa cada produto e escopo pedido. São eles: **Login Kit** (`user.info.basic`) e **Content Posting API** com Direct Post (`video.upload`, `video.publish`).

**Duração ideal:** 2 a 4 minutos. **Limite:** até 5 arquivos, 50 MB cada, em mp4/mov.

---

## Antes de gravar (preparação)

1. **Zerar a autorização, para o revisor ver a tela de consentimento completa:**
   - No app do TikTok: Perfil → ☰ → Configurações e privacidade → Segurança → Permissões de apps → remova **Quiabo Mocassim**.
   - No PC, renomeie `data\tiktok_token.json` para `data\tiktok_token.bak`. Se algo der errado, é só voltar o nome.
2. **Ter pelo menos um vídeo "Para aprovar"** no painel (http://studio.localhost). Hoje há 6.
3. **Deixar abertos:**
   - o navegador com o painel;
   - um terminal na pasta do projeto;
   - o perfil do TikTok, no celular espelhado ou em tiktok.com logado na conta, para mostrar o post no final.
4. **Fechar notificações e abas pessoais.** Nada de senha, chave ou `settings.json` na tela.
5. **Gravação:** o **Clipchamp** (vem no Windows) ou o **OBS**, gravando a **tela inteira**, porque vamos alternar entre terminal, navegador e TikTok. O Win+Alt+R grava só uma janela, então não serve aqui.
6. **Idioma:** o painel está em português. Na edição, coloque **legendas curtas em inglês** em cada cena; os textos sugeridos estão abaixo. Isso facilita muito para o revisor.

---

## Cenas

### Cena 1 · Abertura (≈10 s)
- **Mostrar:** o painel do Quiabo Mocassim (linha do tempo com vídeos postados, para aprovar e na fila).
- **Legenda:** *"Quiabo Mocassim: a personal desktop tool that publishes the owner's own algorithmic art videos to their TikTok account. Recorded in the Sandbox environment."*

### Cena 2 · Login Kit + `user.info.basic` (≈40 s)
1. No terminal, rode `.venv\Scripts\python scripts\tiktok_login.py`.
2. O navegador abre a página de autorização do TikTok. **Pause 2–3 s** mostrando o nome do app e as permissões pedidas.
3. Entre na conta Quiabo Mocassim e clique em **Authorize**.
4. Aparece a página "Pronto! Pode fechar esta aba."; o terminal mostra "Conectado!".
5. Volte ao painel: o selo no topo muda para **"TikTok conectado · privado"**.
- **Legenda:** *"Login Kit (desktop OAuth with PKCE). The owner authorizes once. user.info.basic is used only to show which account is connected."*

### Cena 3 · Revisar e aprovar uma publicação, com `creator_info` (≈70 s)
1. Clique em **Aprovação diária** (ou abra um card "Para aprovar") → **Revisar e aprovar publicação**.
2. Mostre o aviso **"Consultando as opções da conta…"** e, em seguida, **"Publicar como @…"** com o nickname real da conta.
3. Mostre a **prévia do vídeo** tocando.
4. **Quem pode assistir?**: mostre que começa em **"Escolha a privacidade…"**, sem valor pré-marcado, e escolha a opção disponível. No Sandbox é "Somente eu".
5. **Interações**: mostre que comentários, dueto e stitch vêm **desmarcados** e marque manualmente os que quiser.
6. **Conteúdo comercial**: ligue para mostrar as opções e o aviso mudando ("O vídeo será identificado como parceria paga") e depois desligue.
7. **Legenda**: edite uma palavra, para mostrar que é editável.
8. Mostre o **texto de consentimento** e marque a caixa.
- **Legenda:** *"Before every post the creator reviews it: nickname and privacy options come from creator_info, privacy has no default, interactions are opt-in, commercial content can be disclosed, the caption is editable, and the creator gives explicit consent."*

### Cena 4 · Publicar: `video.upload` + `video.publish` (≈40 s)
1. Clique em **Aprovar e postar agora**.
2. Mostre o status mudando para **Postando…** e depois **Postado**. Corte a espera na edição, se for longa.
3. Vá ao **perfil do TikTok** e mostre o vídeo publicado (privado, visível só para você), com a legenda que você editou.
- **Legenda:** *"The tool uploads the MP4 (FILE_UPLOAD, single chunk) and publishes it with the settings the creator chose. While unaudited, posts are private (SELF_ONLY)."*

### Cena 5 · Agendamento com aprovação explícita (≈30 s)
1. Abra **Aprovar em lote** e mostre "Revise e preencha cada publicação separadamente": cada card com privacidade, interações e consentimento próprios.
2. Aprove um vídeo com **Aprovar para o horário** e mostre na linha do tempo que ele ficou **Aprovado** no horário dele.
3. Mostre que um vídeo **não aprovado** continua em "Para aprovar" e não é postado.
- **Legenda:** *"Scheduled posts are published only after the creator approved each one with the same review screen. Nothing is ever posted without explicit approval."*

### Cena 6 · Encerramento (≈10 s)
- **Mostrar:** o painel com o post novo como **Postado**.
- **Legenda:** *"Only the owner's own account is used. Tokens are stored locally; no other users' data is accessed."*

---

## Depois de gravar
- Exporte em 1080p. Se passar de 50 MB, exporte em 720p ou divida em duas partes (por exemplo, cenas 1–3 e 4–6).
- Se deu tudo certo, **apague** `data\tiktok_token.bak`. O login da cena 2 já gerou um token novo.
- No portal: app de **produção** → anexe o vídeo → confira a explicação dos produtos e escopos → **Submit for review**.

## Checklist do revisor (tudo isso precisa aparecer)
- [ ] Tela de autorização do TikTok com o nome do app e os escopos
- [ ] Nickname vindo da conta ("Publicar como @…")
- [ ] Privacidade **sem** valor padrão, com as opções vindas do TikTok
- [ ] Interações desmarcadas por padrão, marcadas manualmente
- [ ] Opção de conteúdo comercial
- [ ] Prévia do vídeo + legenda editável
- [ ] Consentimento explícito antes de publicar
- [ ] Vídeo aparecendo no perfil do TikTok
- [ ] Postagem agendada só depois de aprovação explícita
