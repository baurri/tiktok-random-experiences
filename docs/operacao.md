# Operação do estúdio

## Rodar

```bash
.venv\Scripts\python run.py
```

(Isso é para rodar manualmente. Com a tarefa agendada ativa, não rode junto, porque os dois disputam a porta 80.)

O painel fica em **http://studio.localhost**. Funciona direto no Chrome, Edge e Firefox, sem configurar nada, porque todo endereço `*.localhost` aponta para o próprio PC. Se a porta 80 estiver ocupada, troque `server_port` em `data/settings.json` e use `http://studio.localhost:PORTA`.

Para manter o estúdio sempre ligado:

1. **Iniciar com o Windows** (já instalado): `scripts\install_autostart.ps1` cria a tarefa agendada "RandomVideoStudio". Ela roda **sem nenhuma janela** (usa o `pythonw.exe` da instalação do Python), inicia no seu login e tem um **vigia**: dispara a cada 2 minutos e, se o estúdio tiver caído por qualquer motivo, sobe de novo. Se já estiver rodando, o Windows ignora o disparo.
   - Iniciar agora: `Start-ScheduledTask -TaskName RandomVideoStudio`
   - Desligar de vez: `Disable-ScheduledTask -TaskName RandomVideoStudio` e depois `Stop-ScheduledTask -TaskName RandomVideoStudio`. Só parar não basta, porque o vigia religa em até 2 min.
   - Religar: `Enable-ScheduledTask -TaskName RandomVideoStudio`
   - Ver o estado: `Get-ScheduledTask -TaskName RandomVideoStudio`
   - Remover: `Unregister-ScheduledTask -TaskName RandomVideoStudio -Confirm:$false`
   - Depois de atualizar o código: `Stop-ScheduledTask -TaskName RandomVideoStudio`; o vigia sobe a versão nova em até 2 min (ou rode `Start-ScheduledTask` na hora).
2. **Não suspender na tomada:** Configurações → Sistema → Energia → Tela e suspensão → "Quando conectado, suspender após: **Nunca**". A tela pode apagar à vontade.
3. **Tampa do notebook:** Painel de Controle → Opções de energia → "Escolher a função do fechamento da tampa" → na tomada: **Não fazer nada**.
4. **Precisa estar logado:** a tarefa roda na sua sessão do Windows. Ligado e logado (mesmo com a tela bloqueada) funciona; na tela de login após reiniciar, não.
5. **Logs:** ficam em `data/studio.log`.

Se o PC estiver desligado no horário de um post, ele ainda sai se o atraso for de até 3 h (`late_post_grace_hours`). Passando disso, o vídeo fica marcado como "Perdido" e o planejador segue a agenda.

## Como os vídeos chegam (Telegram, desde 27/11/2026)

O fluxo é `post_mode: "telegram"`. No horário de cada vídeo, o bot do Telegram envia:

1. o MP4, com o horário, o formato e o passo a passo para postar ("Abra o vídeo → Compartilhar → TikTok");
2. a descrição, numa mensagem separada (segure → Copiar).

O arquivo chega ao Telegram sem recompressão; o teste com o vídeo de 27/11 chegou com os mesmos 8.633.790 bytes. A postagem no TikTok é sempre feita à mão, pelo app.

Antes disso, o fluxo era `"draft"`: rascunho na caixa do TikTok pela API. Ele foi abandonado porque o TikTok chegou a segurar rascunhos por 7 horas, e um deles nunca chegou. Para voltar a ele, troque `post_mode` em `data/settings.json` para `"draft"` (o TikTok precisa estar conectado).

O painel virou só histórico interno: "Sent" quer dizer "enviado ao Telegram".

## Desafio da contagem (série diária, desde 02/12/2026)

Todo dia, no horário das **21:30** (`series_slot`), sai o **"Desafio da contagem"**: o bico dispara rajadas de fichas de quiabo num pote, elas quicam e batem umas nas outras, o espectador conta e comenta o número. **A resposta nunca aparece**: o pessoal compara os números nos comentários (pedido do criador em 02/12/2026). Até 02/12/2026 a série saía às 23:30; passou para 21:30 porque cada vídeo é postado à mão a partir do Telegram e tudo precisa chegar até as 22:00 (21:30 ± 12 min).

- **As peças (desde 02/12/2026):** as fichas do jogo, um quiabo verde numa ficha redonda colorida (verde, amarelo, laranja, rosa, roxo e turquesa; 4 cores por episódio). Elas substituíram as fatias, que pareciam estrelas-do-mar. As fichas encostam umas nas outras, mas uma nunca cobre a outra. Na contagem, que vai fileira por fileira de baixo para cima, cada ficha contada dá um pulinho e fica com um aro branco até o fim. A arte fica em `engine/assets/okra_tokens/`. Para trocá-la, rode `.venv\Scripts\python scripts\build_okra_tokens.py`, que lê os recortes de `game-design-lab/art-review/1-pecas-redondas/recortes-opcao-A/` e desenha a moeda dourada. Os episódios que já estavam prontos com as fatias (#1 a #18) foram gerados de novo em 02/12/2026, com os mesmos números e horários, e o estúdio os aprovou de novo sozinho.
- **Na tela:** o título "Desafio da contagem" fica no topo o vídeo inteiro, **sem número** ("#2" confundia quem assiste). Depois da última rajada aparece "Quantos caíram? Comenta seu número!" e, embaixo, cada ficha é contada fileira por fileira com um anel e um "blim", cada vez mais rápido, **sem número na tela e sem resultado**. No fim, o Quiabo aponta para a direita e ali aparece "Comenta sua resposta!" com um convite que muda a cada dia ("Amanhã tem mais!", "Desafie um amigo!", "Acompanhe os próximos jogos!"… em `engine/hooks.py`, `SERIES_INVITE`). A legenda segue a mesma regra: sem número, com o convite do dia.
- **Desafiador desde o #1 (02/12/2026):** as fichas saem em rajadas de 2 a 4 ao mesmo tempo, em leque, e quicam (`BOUNCE`, `WALL`) no chão, nas paredes e umas nas outras antes de a pilha assentar; não há uma nota por ficha, então não dá para contar de ouvido. Nenhuma ficha sai do pote: o número certo é exatamente o que caiu (fica salvo no `meta_json`, campo `count`). Velocidade exata, sem a aceleração dos outros vídeos. Cerca de 30 s por episódio.
- **Dificuldade e o que contar:** cresce com N (`engine/mechanics/series.py`, `level()`): 30 fichas em rajadas de até 4 a cada ~1,25 s no #1, até 56 fichas em rajadas de até 6 a cada ~0,8 s. O que se conta muda todo dia, em rodízio (`CYCLE`): as fichas de quiabo (conta tudo), só os maxixes, o ciclo do quiabo (conta tudo), só os mocassins, só os jilós, só as flores, só os quiabos de óculos e só os dourados. Nos dias de "só os X", as outras fichas nunca se parecem com o alvo e apagam na contagem final. As fichas novas saem da arte nova do jogo e ficam em `engine/assets/okra_tokens/` (refazer com `.venv\Scripts\python scripts\build_count_pieces.py`).
- **Numeração interna por data:** N = dias desde `series_start` (02/12/2026 = 1) + 1, no calendário de São Paulo. O número não aparece mais para o público; ele só decide a dificuldade e qual convite entra no fim.
- **Idioma:** a série é **só em português**: a brincadeira nos comentários funciona com o mesmo público vendo todos os episódios, numa língua só.
- **Aprovação:** os episódios são aprovados sozinhos ao renderizar (a série foi aprovada como um todo).
- **Outros horários:** 12:30 é o Jogo de atenção (veja abaixo); 20:00 segue com os formatos em teste, **sem o `guess`** (`rotation_exclude`): nunca saem dois vídeos de contagem no mesmo dia.
- **Telegram:** o aviso do episódio traz uma linha a mais: o vídeo também pode ir para o **Instagram Reels**, com a mesma descrição. Na descrição, o número aparece como "nº 12" (no TikTok, "#12" viraria hashtag) e a hashtag da série é **#desafiodacontagem**.
- **Replanejar a fila** (depois de mudar `series_slot`, `series_start` ou `rotation_exclude`): `.venv\Scripts\python scripts\replan_series.py` (veja antes com `--dry-run`). Ele faz um backup `data/app.db.bak-AAAAMMDD-HHMMSS`, troca os vídeos do horário da série por episódios e o `guess` dos outros horários por outros formatos, e deixa o resto como está. O estúdio renderiza e aprova os novos sozinho.

## Jogo de atenção (série do almoço, desde 03/12/2026)

Todo dia, no horário das **12:30** (`attention_slot`), sai um **"Jogo de atenção"**: um jogo que só pede atenção, sem tocar em nada. Tem algo para procurar ou seguir, um tempo, e no fim a pergunta. **A resposta nunca aparece**: o pessoal compara e discute nos comentários (pedido do criador em 02/12/2026). À noite, às 21:30, continua o Desafio da contagem.

- **Os 5 jogos** (`engine/mechanics/attention_scene.py` e `attention_games.py`), de 22 a 26 s cada:
  - **Ache as diferenças** (`diferencas`): a mesma salinha duas vezes, em cima e embaixo (o Quiabo Mocassim, mini quiabos, fichas, moeda, coroa, troféu, coração, caixa, janela e prateleira), com **3 a 7 diferenças**: ficha de outra cor, algo que sumiu ou apareceu, espelhado, mudado de lugar, maior, trocado por outra coisa ou girado. 15 s de cronômetro, depois "Quantas diferenças você achou?". As diferenças nunca são marcadas.
  - **O que mudou?** (`mudou`): uma salinha maior; a imagem pisca e volta com **uma** coisa diferente. Mostra ANTES / DEPOIS / ANTES / DEPOIS e pergunta "O que mudou? Comenta!".
  - **Onde está o quiabo?** (`panelas`): o mini quiabo pula numa de 3 panelas iguais, as tampas fecham e as panelas se embaralham: trocas cada vez mais rápidas, trocas por cima da do meio, as três girando e movimentos falsos (uma panela pula, duas começam a trocar e voltam). A que passa na frente fica mais baixa e maior, a de trás mais alta e menor, então quem presta atenção consegue seguir. Depois as panelas ganham os números 1, 2 e 3: "Em qual panela está? Comenta 1, 2 ou 3!". As tampas nunca abrem de novo.
  - **Ache o diferente** (`intruso`): uma grade de peças iguais (fichas, mocassins, o Quiabo…) com colunas A–E e linhas numeradas (peças grandes, de ~140 px); uma peça está espelhada, girada ou num tom diferente. "Achou? Comenta a linha e a coluna!".
  - **Preste atenção!** (`desfile`): mini quiabos e o Quiabo Mocassim atravessam um parque em 3 caminhos; conte só os de coroa, só os com coração ou só os de boné. "Quantos de coroa passaram?".
- **Rodízio:** o jogo depende só da data (`app/planner.py`, `attention_game`). Os jogos vêm em ciclos: no primeiro ciclo na ordem de `attention_games` (03/12 diferenças, 04/12 panelas, 05/12 diferente, 06/12 o que mudou, 07/12 desfile), depois cada ciclo embaralhado. Cada jogo aparece uma vez por ciclo e **o mesmo jogo nunca sai dois dias seguidos**. Pular ou perder um dia não muda os outros. Para descansar um jogo, tire-o de `attention_games`.
- **Na tela:** o título do jogo fica no topo o vídeo inteiro, sem número. Velocidade exata (o cronômetro e o embaralhamento são segundos reais, sem a aceleração dos outros vídeos). Na pergunta, o Quiabo aparece pensando ao lado dela; no fim, ele aponta para a direita e ali aparece "Comenta sua resposta!" com o convite do dia ("Amanhã tem mais!", "Desafie um amigo!", "Marca quem não achou!"… em `engine/mechanics/attention.py`, `INVITE`). Enquanto o jogo roda, ele ocupa a tela toda, do título até o cronômetro lá embaixo (no celular, os detalhes precisam ser os maiores possíveis); quando vem a pergunta, o jogo inteiro encolhe suavemente para cima e abre espaço para a pergunta e o Quiabo. Nada importante fica embaixo dos botões do TikTok, à direita.
- **Justo:** os testes (`tests/test_attention.py`) conferem que cada diferença muda uma área bem visível e que nada mais muda entre as duas imagens; que em "O que mudou?" muda uma coisa só, e grande; que as panelas nunca andam rápido demais nem se sobrepõem na mesma altura; que na grade só uma peça é diferente; que no desfile ninguém cobre ninguém e todos passam antes da pergunta; e que nenhuma imagem é marcada no fim.
- **A resposta (só para você):** fica no `meta_json` do vídeo e no `.json` ao lado do mp4 (`answer`: o número da panela, a casa da grade ou quantos passaram; `differences` e `ops` nas diferenças; `change` em "O que mudou?"). Nunca vai para a tela nem para a legenda.
- **Legenda:** o que procurar, o pedido para comentar e comparar com a galera, o convite do dia e até 5 hashtags (`#quiabomocassim #jogodeatencao`, a do jogo, `#desafio #fyp`), sem número e sem resposta.
- **Idioma e aprovação:** só em português (`attention_lang`) e aprovado sozinho ao renderizar, como o Desafio da contagem. O aviso do Telegram diz "Jogo de atenção: <nome do jogo>" e traz a linha do Instagram Reels.
- **Outros horários:** os jogos de atenção (e a contagem) nunca entram no rodízio das 20:00.
- **Replanejar a fila:** o mesmo `.venv\Scripts\python scripts\replan_series.py` (veja antes com `--dry-run`) troca cada vídeo futuro das 12:30 pelo jogo do dia (backup do banco antes, o vídeo antigo fica "skipped" e o novo entra no mesmo minuto). O estúdio renderiza e aprova os novos sozinho.

## Posts de foto (Telegram, a cada 2–3 dias)

Nos dias de foto, às **17:30** (`photo_time`, longe dos horários de vídeo), o bot envia uma imagem e a descrição dela, para postar no **perfil do TikTok (modo foto)** e no **Instagram**.

- **Arquivos:** `data/social/01.png` + `data/social/01.json` com `{"caption": "..."}`, depois `02`, `03`… Saem em ordem e **cada imagem uma vez só** (fica registrado no banco, tabela `photos`).
- **Dias:** a partir de `photo_start` (03/12/2026), alternando intervalos de 2 e 3 dias (`photo_gap_days`): 03/12, 05/12, 08/12, 10/12, 13/12… São dias fixos do calendário: um dia pulado não empurra os seguintes.
- **Como chega:** a imagem vai **como arquivo** (`sendDocument`), com os bytes originais; pelo `sendPhoto` o Telegram recomprime a foto para um JPEG menor, e o TikTok e o Instagram ainda comprimem de novo. Abra o arquivo → salve na galeria → poste. A descrição vem logo depois, sozinha numa mensagem (segure → Copiar).
- **Se faltar imagem:** pasta vazia, arquivo ainda sendo escrito (menos de 1 minuto), PNG incompleto ou JSON sem `caption` nunca derrubam nada: o estúdio escreve uma linha no `data/studio.log` e pula o dia. Se o envio falhar, a imagem não é gasta e sai no próximo dia de foto. PC desligado por mais de 3 h depois das 17:30: o dia fica como "Missed".
- **Painel:** os posts de foto aparecem na linha do tempo (enviados, pulados e os próximos); clicar abre a imagem.
- **Log:** ao iniciar, o estúdio escreve no `data/studio.log` os próximos episódios da série e os próximos dias de foto, com quantas imagens estão prontas.

**Espaço em disco:** a cada hora, o estúdio apaga o arquivo de vídeo de todo horário pulado ou perdido, além de restos de renders (`.wav` e logs) com mais de 6 h. O registro e a miniatura continuam no painel.

## Painel no celular (Tailscale)

1. Instale o Tailscale no PC e no celular (https://tailscale.com/download) e entre com a **mesma conta** nos dois.
2. No PC, rode:
   ```bash
   tailscale serve --bg 80
   ```
   Ele mostra um endereço `https://<nome-do-pc>.<tailnet>.ts.net`, que só abre nos seus aparelhos.
3. No celular, abra esse endereço. Dica: "Adicionar à tela inicial" deixa o painel com cara de app.

Com o `tailscale serve` não é preciso abrir porta no firewall.

## Conectar o TikTok (API oficial)

Leva uns 20 minutos. Tudo que envolve login e chaves é feito por você.

### 1. Publicar a Política de Privacidade e os Termos
O TikTok exige dois links públicos para criar o app. Os textos estão prontos em `docs/legal/privacy-policy.md` e `docs/legal/terms-of-service.md`. Publique cada um como página pública, por exemplo no Notion ("Share → Publish to web") ou no Google Docs ("Arquivo → Compartilhar → Publicar na Web"), e guarde os dois links.

### 2. Criar o app
1. Entre em https://developers.tiktok.com com a **conta do TikTok do projeto** e aceite os termos de desenvolvedor.
2. **Manage apps → Connect an app**, com o tipo *Individual*.
3. Preencha: nome (ex.: "Random Video Studio"), ícone (qualquer imagem quadrada, até uma miniatura de vídeo serve), categoria (*Entertainment*), descrição curta e os dois links do passo 1.
4. Em **Platforms**, marque **Desktop**.

### 3. Produtos e permissões
1. **Add products → Login Kit.** Em *Redirect URI* (Desktop), cadastre `http://localhost:8765/callback/`. Se o portal recusar `localhost`, use `http://127.0.0.1:8765/callback/` e troque `tiktok_redirect_uri` em `data/settings.json`.
2. **Add products → Content Posting API**, e ative **Direct Post**.
3. **Scopes:** `user.info.basic`, `video.upload`, `video.publish`.

### 4. Sandbox (testar sem esperar aprovação)
Crie um **Sandbox** do app e, em **Target users**, adicione a conta do TikTok do projeto. O Sandbox tem as próprias chaves: use as dele para testar.

### 5. Colar as chaves
Abra `data/settings.json` e cole o **Client key** e o **Client secret** entre as aspas. Esse arquivo nunca vai para o git.

### 6. Deixar a conta do TikTok privada (por enquanto)
Enquanto o app não for auditado, o TikTok só aceita posts de **contas privadas**, e os vídeos saem visíveis só para você (`SELF_ONLY`). No app: Perfil → ☰ → Configurações e privacidade → Privacidade → **Conta privada**.

### 7. Autorizar
```bash
.venv\Scripts\python scripts\tiktok_login.py
```
O navegador abre o TikTok; **você** entra e autoriza. Ao ver "Pronto!", o painel passa a mostrar "TikTok conectado", sem reiniciar nada.

### 8. Aprovar e testar
Todo vídeo renderizado fica em **Aguardando aprovação** e nunca é enviado automaticamente sem essa etapa:

1. abra o vídeo e assista à prévia;
2. clique em **Revisar e aprovar publicação**;
3. edite a legenda, escolha a privacidade (não há valor pré-selecionado) e ative manualmente as interações desejadas;
4. declare conteúdo comercial ou gerado por IA quando aplicável e marque o consentimento de música explícito;
5. escolha **Aprovar para o horário** ou **Aprovar e postar agora**.

No Sandbox, use `Somente eu`. O vídeo deve aparecer no perfil visível só para você. Se der erro, a mensagem aparece no próprio card.

Uma aprovação vale somente para aquele vídeo. Gerar outro vídeo apaga a aprovação anterior.

Para preparar vários posts, use **Aprovar em lote**, escolha o dia e preencha cada card. Privacidade, interações, declaração comercial e consentimento continuam sendo escolhas individuais; o botão final apenas registra de uma vez os cards já revisados.

### 9. Ficar público (auditoria)
No portal: **Content Posting API → Direct Post → Apply for audit**. Depois de aprovado:
1. volte a conta para pública;
2. troque as chaves pelas de produção;
3. ponha `"tiktok_privacy": "PUBLIC_TO_EVERYONE"` no `settings.json`.

## Ajustes (`data/settings.json`)

Qualquer chave de `app/config.py` pode ser sobrescrita aqui:

| Chave | Padrão | Para quê |
|---|---|---|
| `slots` | 12:30, 20:00, 21:30 | horários dos posts (o último chega no máximo às 21:42) |
| `slot_jitter_min` | 12 | variação aleatória (± minutos) |
| `plan_days_ahead` | 30 | quantos dias à frente planejar |
| `render_hours_ahead` | 720 (30 dias) | quanto tempo antes renderizar |
| `duration_range` | [35, 50] | duração dos vídeos (s) |
| `langs` | pt, pt, pt, es | idioma dos outros formatos (repetição = peso) |
| `weights` | (formatos em teste) | ex.: `{"style": {"zen": 2}, "mechanic": {"escape": 1.5}}` para favorecer o que performa |
| `series_enabled` | true | liga/desliga o Desafio da contagem |
| `series_slot` | 21:30 | horário da série (precisa estar em `slots`) |
| `series_start` | 2026-12-02 | data do episódio #1 (a numeração sai daqui) |
| `series_lang` | pt | idioma da série |
| `rotation_exclude` | ["guess"] | formatos que os outros horários não recebem enquanto a série roda |
| `attention_enabled` | true | liga/desliga o Jogo de atenção |
| `attention_slot` | 12:30 | horário do Jogo de atenção (precisa estar em `slots`) |
| `attention_start` | 2026-12-03 | primeiro dia do rodízio (o jogo e o convite saem da data) |
| `attention_lang` | pt | idioma do Jogo de atenção |
| `attention_games` | diferencas, panelas, intruso, mudou, desfile | jogos no rodízio (o primeiro ciclo segue esta ordem) |
| `photos_enabled` | true | liga/desliga os posts de foto |
| `photo_time` | 17:30 | horário dos posts de foto |
| `photo_start` | 2026-12-03 | primeiro dia de foto |
| `photo_gap_days` | [2, 3] | intervalos entre dias de foto, em ciclo |
