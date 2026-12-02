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

Todo dia, no horário das **23:30** (`series_slot`), sai o **"Desafio da contagem #N"**: fichas de quiabo caem uma a uma num pote, o espectador conta, comenta o número e depois cada ficha é contada na tela. Foi o formato dos únicos 2 vídeos com comentários (os dois às 23:30).

- **As peças (desde 02/12/2026):** as fichas do jogo, um quiabo verde numa ficha redonda colorida (verde, amarelo, laranja, rosa, roxo e turquesa; 4 cores por episódio). Elas substituíram as fatias, que pareciam estrelas-do-mar. As fichas encostam umas nas outras, mas uma nunca cobre a outra. Na contagem, que vai fileira por fileira de baixo para cima, cada ficha contada dá um pulinho e fica com um aro branco até o fim. A arte fica em `engine/assets/okra_tokens/`. Para trocá-la, rode `.venv\Scripts\python scripts\build_okra_tokens.py`, que lê os recortes de `game-design-lab/art-review/1-pecas-redondas/recortes-opcao-A/` e desenha a moeda dourada. Os episódios que já estavam prontos com as fatias (#1 a #18) foram gerados de novo em 02/12/2026, com os mesmos números e horários, e o estúdio os aprovou de novo sozinho.
- **Na tela:** o título "Desafio da contagem #N" fica no topo o vídeo inteiro; antes da resposta aparece "Comenta seu número antes da resposta!" com 3-2-1; no fim, o resultado e "Acertou? Comenta! / Amanhã: #N+1".
- **Justo e legível:** uma ficha por vez (nunca duas juntas, no máximo ~2,8 por segundo), cada uma com uma nota (dá para contar de ouvido), velocidade exata (sem a aceleração dos outros vídeos) e nenhuma ficha sai do pote: a resposta é exatamente o que caiu. O Quiabo Mocassim nunca fica na frente das fichas. A miniatura mostra o pote pela metade, para ninguém contar com o vídeo pausado.
- **Dificuldade:** cresce devagar com N (`engine/mechanics/series.py`, `level()`): de 18 fichas a ~0,9/s no #1 até 40 fichas a 2,4/s (por volta do #39). A partir do #8, a cada 3 episódios (#8, #11, #14…) vem a variação **"conte só os DOURADOS"**. Os dourados são moedas de ouro metálicas, com aro e um brilho que pisca, bem diferentes da ficha amarela (nesses episódios não aparece ficha amarela nem laranja). As outras fichas são verdes, rosa, roxas ou turquesa e apagam quando a contagem começa. Duração: 35 a ~47 s.
- **Numeração por data de postagem:** N = dias desde `series_start` (02/12/2026 = #1) + 1, no calendário de São Paulo. Pular, perder (PC desligado) ou gerar de novo um episódio nunca muda os números: o dia pulado fica como um buraco na sequência, e o "Amanhã: #N+1" sempre bate com o dia seguinte.
- **Idioma:** a série é **só em português**. Os números, o "Amanhã: #N+1" e a brincadeira nos comentários só funcionam com o mesmo público vendo todos os episódios, numa língua só (os 2 vídeos com comentários eram em pt). O espanhol continua nos outros dois horários, com o mesmo peso de antes (1 em cada 4 vídeos, chave `langs`); no total, ~17% dos posts saem em espanhol (antes, 25%). Para voltar a ~22%, use `"langs": ["pt", "pt", "es"]`.
- **Aprovação:** os episódios são aprovados sozinhos ao renderizar (a série foi aprovada como um todo).
- **Outros horários:** 12:30 e 20:00 seguem com os formatos em teste, **sem o `guess`** (`rotation_exclude`): nunca saem dois vídeos de contagem no mesmo dia.
- **Telegram:** o aviso do episódio traz uma linha a mais: o vídeo também pode ir para o **Instagram Reels**, com a mesma descrição. Na descrição, o número aparece como "nº 12" (no TikTok, "#12" viraria hashtag) e a hashtag da série é **#desafiodacontagem**.
- **Replanejar a fila** (depois de mudar `series_slot`, `series_start` ou `rotation_exclude`): `.venv\Scripts\python scripts\replan_series.py` (veja antes com `--dry-run`). Ele faz um backup `data/app.db.bak-AAAAMMDD-HHMMSS`, troca os vídeos do horário da série por episódios e o `guess` dos outros horários por outros formatos, e deixa o resto como está. O estúdio renderiza e aprova os novos sozinho.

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
| `slots` | 12:30, 20:00, 23:30 | horários dos posts |
| `slot_jitter_min` | 12 | variação aleatória (± minutos) |
| `plan_days_ahead` | 30 | quantos dias à frente planejar |
| `render_hours_ahead` | 720 (30 dias) | quanto tempo antes renderizar |
| `duration_range` | [35, 50] | duração dos vídeos (s) |
| `langs` | pt, pt, pt, es | idioma dos outros formatos (repetição = peso) |
| `weights` | (formatos em teste) | ex.: `{"style": {"zen": 2}, "mechanic": {"escape": 1.5}}` para favorecer o que performa |
| `series_enabled` | true | liga/desliga o Desafio da contagem |
| `series_slot` | 23:30 | horário da série (precisa estar em `slots`) |
| `series_start` | 2026-12-02 | data do episódio #1 (a numeração sai daqui) |
| `series_lang` | pt | idioma da série |
| `rotation_exclude` | ["guess"] | formatos que os outros horários não recebem enquanto a série roda |
| `photos_enabled` | true | liga/desliga os posts de foto |
| `photo_time` | 17:30 | horário dos posts de foto |
| `photo_start` | 2026-12-03 | primeiro dia de foto |
| `photo_gap_days` | [2, 3] | intervalos entre dias de foto, em ciclo |
