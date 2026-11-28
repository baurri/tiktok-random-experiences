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
| `slots` | 07:30, 11:30, 13:30, 18:00, 20:00, 22:00 | horários dos posts |
| `slot_jitter_min` | 12 | variação aleatória (± minutos) |
| `plan_days_ahead` | 2 | quantos dias à frente planejar |
| `render_hours_ahead` | 30 | quanto tempo antes renderizar |
| `duration_range` | [62, 90] | duração (monetizável: mais de 1 min) |
| `weights` | — | ex.: `{"style": {"zen": 2}, "mechanic": {"escape": 1.5}}` para favorecer o que performa |
