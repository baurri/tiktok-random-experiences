"use strict";

const STATUS = {
  posted: "Postado", ready: "Pronto", planned: "Na fila", rendering: "Renderizando",
  posting: "Postando", failed: "Falhou", needs_auth: "Aguardando TikTok", missed: "Perdido",
  skipped: "Pulado",
};
const PROBLEM = new Set(["failed", "missed", "needs_auth"]);
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

let state = { videos: [], status: null, filter: "all", openId: null, firstLoad: true, tz: "America/Sao_Paulo" };

const fmtTime = (iso) => new Date(iso).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", timeZone: state.tz });
const dayKey = (iso) => new Date(iso).toLocaleDateString("en-CA", { timeZone: state.tz });
const fmtDay = (key) => {
  const today = new Date().toLocaleDateString("en-CA", { timeZone: state.tz });
  const d = new Date(key + "T12:00:00");
  const diff = Math.round((d - new Date(today + "T12:00:00")) / 86400000);
  const label = diff === 0 ? "Hoje" : diff === 1 ? "Amanhã" : diff === -1 ? "Ontem" : "";
  const nice = d.toLocaleDateString("pt-BR", { weekday: "short", day: "numeric", month: "short" });
  return label ? `<b>${label}</b> · ${nice}` : `<b>${nice}</b>`;
};
function until(iso) {
  let s = Math.max(0, Math.round((new Date(iso) - Date.now()) / 1000));
  const h = Math.floor(s / 3600); s -= h * 3600;
  const m = Math.floor(s / 60);
  return h ? `${h}h ${String(m).padStart(2, "0")}min` : `${m} min`;
}

function placeholder(v) {
  const st = state.status?.styles?.[v.style];
  const [a, b] = st ? st.colors : ["#333", "#555"];
  const bg = st ? st.bg : "#111";
  return `<div class="ph" style="background:radial-gradient(circle at 30% 30%, ${a}55, transparent 55%),radial-gradient(circle at 70% 70%, ${b}44, transparent 60%),${bg}">
    <span>${v.status === "rendering" ? "renderizando…" : "na fila"}</span></div>`;
}

function card(v, now) {
  const past = new Date(v.scheduled_at) < now;
  const media = v.thumb_url ? `<img loading="lazy" src="${v.thumb_url}" alt="">` : placeholder(v);
  return `<button class="v ${past ? "past" : ""}" data-id="${v.id}">
    <div class="thumb">${media}
      <span class="pill s-${v.status} ${v.status}">${STATUS[v.status] || v.status}</span>
      <span class="time">${fmtTime(v.scheduled_at)}</span>
      <span class="dur">${Math.round(v.duration)}s</span>
    </div>
    <div class="info">
      <div class="meta">${esc(v.style_name)} · ${esc(v.rule_name)}</div>
      <div class="hook">${esc(v.hook || "—")}</div>
    </div></button>`;
}

function matches(v) {
  const f = state.filter;
  if (f === "all") return true;
  if (f === "problem") return PROBLEM.has(v.status);
  if (f === "planned") return v.status === "planned" || v.status === "rendering";
  return v.status === f;
}

function renderTimeline() {
  const now = new Date();
  const byDay = new Map();
  for (const v of state.videos.filter(matches)) {
    const k = dayKey(v.scheduled_at);
    if (!byDay.has(k)) byDay.set(k, []);
    byDay.get(k).push(v);
  }
  const todayKey = now.toLocaleDateString("en-CA", { timeZone: state.tz });
  if (state.filter === "all" && !byDay.has(todayKey)) {      // "now" always has a place
    const keys = [...byDay.keys(), todayKey].sort();
    const sorted = new Map(keys.map((k) => [k, byDay.get(k) || []]));
    byDay.clear();
    for (const [k, v] of sorted) byDay.set(k, v);
  }
  let html = "";
  if (!byDay.size) html = `<p class="sub" style="margin-top:30px">Nada por aqui ainda. O planejador cria a agenda em instantes.</p>`;
  for (const [k, list] of byDay) {
    let cells = "";
    let nowPlaced = false;
    for (const v of list) {
      if (!nowPlaced && k === todayKey && new Date(v.scheduled_at) >= now) {
        cells += `<div class="now-line" id="now">AGORA ${fmtTime(now.toISOString())}</div>`;
        nowPlaced = true;
      }
      cells += card(v, now);
    }
    if (k === todayKey && !nowPlaced) cells += `<div class="now-line" id="now">AGORA ${fmtTime(now.toISOString())}</div>`;
    html += `<section class="day"><h2>${fmtDay(k)}</h2><div class="grid">${cells}</div></section>`;
  }
  $("#timeline").innerHTML = html;
  if (state.firstLoad) {
    state.firstLoad = false;
    document.getElementById("now")?.scrollIntoView({ block: "center" });
  }
}

function renderHeader() {
  const s = state.status;
  if (!s) return;
  $("#clock").textContent = new Date().toLocaleString("pt-BR", { timeZone: state.tz, weekday: "long", hour: "2-digit", minute: "2-digit" });
  const conn = $("#conn");
  conn.className = "conn " + (s.tiktok_connected ? "ok" : "off");
  conn.textContent = s.tiktok_connected ? `TikTok conectado${s.privacy === "SELF_ONLY" ? " · privado" : ""}` : "TikTok não conectado";
  const c = s.counts || {};
  const n = s.next;
  const nextHtml = n
    ? `<div class="next" data-id="${n.id}">${n.thumb_url ? `<img src="${n.thumb_url}" alt="">` : `<div class="ph" style="width:54px;aspect-ratio:9/16;border-radius:8px;background:${s.styles[n.style]?.bg || "#222"}"></div>`}
        <div><div class="label">Próximo post</div><div class="big">em ${until(n.scheduled_at)}</div>
        <div class="what">${fmtTime(n.scheduled_at)} · ${esc(n.style_name)} · ${esc(n.rule_name)}</div></div></div>`
    : `<div class="next"><div><div class="label">Próximo post</div><div class="big">—</div></div></div>`;
  const stat = (num, label, cls) => `<div class="card-stat"><div class="n ${cls}">${num || 0}</div><div class="l">${label}</div></div>`;
  $("#hero").innerHTML = nextHtml + stat(c.posted, "Postados", "s-posted") + stat(c.ready, "Prontos", "s-ready")
    + stat((c.planned || 0) + (c.rendering || 0), "Na fila", "s-planned")
    + stat((c.failed || 0) + (c.missed || 0) + (c.needs_auth || 0), "Problemas", "s-failed");
  const banner = $("#banner");
  if (!s.tiktok_connected) {
    banner.classList.remove("hidden");
    banner.textContent = s.tiktok_configured
      ? "O app do TikTok está configurado, mas falta autorizar a conta: rode scripts/tiktok_login.py. Os vídeos continuam sendo gerados normalmente."
      : "TikTok ainda não conectado: os vídeos são gerados e agendados, e serão postados assim que você configurar o app de desenvolvedor.";
  } else banner.classList.add("hidden");
}

function openModal(id) {
  const v = state.videos.find((x) => x.id === id) || (state.status?.next?.id === id ? state.status.next : null);
  if (!v) return;
  state.openId = id;
  const player = $("#player");
  const nop = $("#noplayer");
  if (v.video_url) {
    if (!player.src.endsWith(v.video_url)) { player.src = v.video_url; player.play().catch(() => {}); }
    player.classList.remove("hidden"); nop.classList.add("hidden");
  } else {
    player.removeAttribute("src"); player.load();
    player.classList.add("hidden"); nop.classList.remove("hidden");
    nop.textContent = v.status === "rendering" ? "Renderizando agora…" : "Ainda não renderizado. Fica pronto até ~30 h antes do horário.";
  }
  const m = v.meta || {};
  const when = new Date(v.scheduled_at).toLocaleString("pt-BR", { timeZone: state.tz, weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
  const canSkip = ["planned", "ready", "needs_auth", "failed"].includes(v.status);
  const canRe = !["rendering", "posting", "posted"].includes(v.status);
  const canPost = ["ready", "needs_auth"].includes(v.status) && state.status?.tiktok_connected;
  $("#details").innerHTML = `
    <span class="pill s-${v.status}" style="position:static">${STATUS[v.status] || v.status}</span>
    <h3 style="margin-top:10px">${esc(v.style_name)} · ${esc(v.rule_name)}</h3>
    <div class="when">${when}</div>
    ${v.caption ? `<div class="caption">${esc(v.caption)}</div>` : ""}
    <dl class="kv">
      <dt>Duração</dt><dd>${v.duration}s</dd>
      ${m.key ? `<dt>Tom</dt><dd>${esc(m.key)}</dd>` : ""}
      <dt>Seed</dt><dd>${v.seed}</dd>
      ${v.render_seconds ? `<dt>Render</dt><dd>${v.render_seconds}s</dd>` : ""}
      ${v.posted_at ? `<dt>Postado</dt><dd>${new Date(v.posted_at).toLocaleString("pt-BR", { timeZone: state.tz })}${v.privacy ? " · " + esc(v.privacy) : ""}</dd>` : ""}
      <dt>ID</dt><dd>#${v.id}</dd>
    </dl>
    ${v.error ? `<div class="err">${esc(v.error)}</div>` : ""}
    <div class="actions">
      ${canPost ? `<button class="primary" data-act="post-now">Postar agora</button>` : ""}
      ${canRe ? `<button data-act="rerender">Gerar outro vídeo</button>` : ""}
      ${canSkip ? `<button data-act="skip">Pular este horário</button>` : ""}
    </div>`;
  const dlg = $("#modal");
  if (!dlg.open) dlg.showModal();
}

async function act(name) {
  const id = state.openId;
  const r = await fetch(`/api/videos/${id}/${name}`, { method: "POST" });
  if (!r.ok) { alert((await r.json()).detail || "Não foi possível"); return; }
  await refresh();
  openModal(id);
}

async function refresh() {
  try {
    const [t, s] = await Promise.all([fetch("/api/timeline").then((r) => r.json()), fetch("/api/status").then((r) => r.json())]);
    state.videos = t.videos;
    state.status = s;
    state.tz = s.timezone || state.tz;
    renderHeader();
    renderTimeline();
    if (state.openId && $("#modal").open) openModal(state.openId);
  } catch (e) {
    $("#conn").textContent = "sem conexão com o servidor";
    $("#conn").className = "conn off";
  }
}

document.addEventListener("click", (e) => {
  const v = e.target.closest("[data-id]");
  if (v && !e.target.closest("dialog")) { openModal(Number(v.dataset.id)); return; }
  const a = e.target.closest("[data-act]");
  if (a) act(a.dataset.act);
});
$("#close").addEventListener("click", () => $("#modal").close());
$("#modal").addEventListener("close", () => { $("#player").pause(); state.openId = null; });
$("#modal").addEventListener("click", (e) => { if (e.target.id === "modal") $("#modal").close(); });
$("#filters").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  state.filter = b.dataset.f;
  document.querySelectorAll("#filters button").forEach((x) => x.classList.toggle("on", x === b));
  renderTimeline();
});
$("#jump").addEventListener("click", () => document.getElementById("now")?.scrollIntoView({ behavior: "smooth", block: "center" }));
window.addEventListener("scroll", () => {
  const n = document.getElementById("now");
  if (!n) return;
  const r = n.getBoundingClientRect();
  $("#jump").classList.toggle("hidden", r.top > 0 && r.bottom < innerHeight);
});

refresh();
setInterval(refresh, 15000);
