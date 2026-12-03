// Agenda do Telegram com o PC desligado (scripts/cloud_agenda.py builds schedule.json and the media).
// A cron every minute sends the items whose minute has come. Secrets: TG_TOKEN, TG_CHAT (wrangler secret).
import SCHEDULE from './schedule.json';

const MEDIA = `https://quiabo-agenda.pages.dev/${SCHEDULE.media}/`;

async function tg(env, method, body) {
  const init = body instanceof FormData
    ? { method: 'POST', body }
    : { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) };
  const r = await fetch(`https://api.telegram.org/bot${env.TG_TOKEN}/${method}`, init);
  const j = await r.json();
  if (!j.ok) throw new Error(`${method}: ${j.description}`);
  return j.result;
}

async function deliver(env, it) {
  const chat_id = env.TG_CHAT;
  if (it.kind === 'text') return tg(env, 'sendMessage', { chat_id, text: it.text });
  if (it.kind === 'video') {
    await tg(env, 'sendVideo', { chat_id, video: MEDIA + it.file, caption: it.text.slice(0, 1024),
      supports_streaming: true, duration: it.duration, width: 1080, height: 1920 });
  } else {
    // sendDocument by URL only takes gif/pdf/zip: upload the png (original quality, like the studio)
    const img = await fetch(MEDIA + it.file);
    if (!img.ok) throw new Error(`imagem ${img.status}`);
    const fd = new FormData();
    fd.append('chat_id', String(chat_id));
    fd.append('caption', it.text.slice(0, 1024));
    fd.append('document', new File([await img.arrayBuffer()], it.file, { type: 'image/png' }));
    await tg(env, 'sendDocument', fd);
  }
  await tg(env, 'sendMessage', { chat_id, text: it.caption, disable_web_page_preview: true });
}

export default {
  async scheduled(event, env) {
    const minute = Math.floor(event.scheduledTime / 60000);
    for (const it of SCHEDULE.items) {
      if (Math.floor(Date.parse(it.at) / 60000) !== minute) continue;
      try {
        await deliver(env, it);
      } catch (e) {
        try {
          await tg(env, 'sendMessage', { chat_id: env.TG_CHAT, text: `⚠️ Falha no envio agendado (${it.label}): ${String(e && e.message).slice(0, 200)}` });
        } catch { /* nothing else to do */ }
      }
    }
  },
};
