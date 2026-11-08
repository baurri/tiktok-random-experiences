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

1. Crie uma conta em https://developers.tiktok.com e um **app**.
2. Adicione os produtos **Login Kit** e **Content Posting API**, e ative o **Direct Post**.
3. Escopos: `user.info.basic`, `video.upload`, `video.publish`.
4. Cadastre o redirect URI `http://localhost:8765/callback/`. Se o TikTok exigir outro formato, troque também em `data/settings.json`.
5. Crie `data/settings.json` com as chaves do app:
   ```json
   {
     "tiktok_client_key": "SUA_CLIENT_KEY",
     "tiktok_client_secret": "SEU_CLIENT_SECRET"
   }
   ```
6. Rode `.venv\Scripts\python scripts\tiktok_login.py`. O navegador abre o TikTok; **você** entra na conta e autoriza. O token fica salvo em `data/tiktok_token.json`, que não vai para o git.
7. Enquanto o TikTok não aprovar o app (auditoria), os posts saem como **privados** (`SELF_ONLY`). Depois da aprovação, ponha `"tiktok_privacy": "PUBLIC_TO_EVERYONE"` no `settings.json`.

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
