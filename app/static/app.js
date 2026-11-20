"use strict";

const STATUS = {
  posted: "Sent to TikTok", ready: "Awaiting approval", approved: "Approved", planned: "Queued", rendering: "Rendering",
  posting: "Sending", failed: "Failed", needs_auth: "Waiting for TikTok", missed: "Missed",
  skipped: "Skipped",
};
const PROBLEM = new Set(["failed", "missed", "needs_auth"]);
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

let state = { videos: [], status: null, filter: "all", openId: null, firstLoad: true, tz: "America/Sao_Paulo", watch: null, fastTimer: null };
const inProgress = (v) => v && (v.status === "posting" || (v.status === "approved" && new Date(v.scheduled_at) <= new Date()));

const fmtTime = (iso) => new Date(iso).toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", timeZone: state.tz });
const dayKey = (iso) => new Date(iso).toLocaleDateString("en-CA", { timeZone: state.tz });
const fmtDay = (key) => {
  const today = new Date().toLocaleDateString("en-CA", { timeZone: state.tz });
  const d = new Date(key + "T12:00:00");
  const diff = Math.round((d - new Date(today + "T12:00:00")) / 86400000);
  const label = diff === 0 ? "Today" : diff === 1 ? "Tomorrow" : diff === -1 ? "Yesterday" : "";
  const nice = d.toLocaleDateString("en-US", { weekday: "short", day: "numeric", month: "short" });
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
    <span>${v.status === "rendering" ? "rendering…" : "queued"}</span></div>`;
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
  if (!byDay.size) html = `<p class="sub" style="margin-top:30px">Nothing here yet. The planner will build the schedule in a moment.</p>`;
  for (const [k, list] of byDay) {
    let cells = "";
    let nowPlaced = false;
    for (const v of list) {
      if (!nowPlaced && k === todayKey && new Date(v.scheduled_at) >= now) {
        cells += `<div class="now-line" id="now">NOW ${fmtTime(now.toISOString())}</div>`;
        nowPlaced = true;
      }
      cells += card(v, now);
    }
    if (k === todayKey && !nowPlaced) cells += `<div class="now-line" id="now">NOW ${fmtTime(now.toISOString())}</div>`;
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
  $("#clock").textContent = new Date().toLocaleString("en-US", { timeZone: state.tz, weekday: "long", hour: "2-digit", minute: "2-digit" });
  const conn = $("#conn");
  conn.className = "conn " + (s.tiktok_connected ? "ok" : "off");
  conn.textContent = s.tiktok_connected ? "TikTok connected" : "TikTok not connected";
  const c = s.counts || {};
  const n = s.next;
  const nextHtml = n
    ? `<div class="next" data-id="${n.id}">${n.thumb_url ? `<img src="${n.thumb_url}" alt="">` : `<div class="ph" style="width:54px;aspect-ratio:9/16;border-radius:8px;background:${s.styles[n.style]?.bg || "#222"}"></div>`}
        <div><div class="label">Next post</div><div class="big">in ${until(n.scheduled_at)}</div>
        <div class="what">${fmtTime(n.scheduled_at)} · ${esc(n.style_name)} · ${esc(n.rule_name)}</div></div></div>`
    : `<div class="next"><div><div class="label">Next post</div><div class="big">—</div></div></div>`;
  const stat = (num, label, cls) => `<div class="card-stat"><div class="n ${cls}">${num || 0}</div><div class="l">${label}</div></div>`;
  $("#hero").innerHTML = nextHtml + stat(c.posted, "Sent", "s-posted") + stat(c.ready, "To approve", "s-ready")
    + stat(c.approved, "Approved", "s-approved")
    + stat((c.planned || 0) + (c.rendering || 0), "Queued", "s-planned")
    + stat((c.failed || 0) + (c.missed || 0) + (c.needs_auth || 0), "Issues", "s-failed");
  const banner = $("#banner");
  if (!s.tiktok_connected) {
    banner.classList.remove("hidden");
    banner.textContent = s.tiktok_configured
      ? "The TikTok app is configured but the account is not authorized yet: run scripts/tiktok_login.py. Videos keep being generated."
      : "TikTok not connected yet: videos are generated and scheduled, and will be posted once the developer app is set up.";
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
    nop.textContent = v.status === "rendering" ? "Rendering now…" : "Not rendered yet. It will be ready up to ~30 h before its time slot.";
  }
  const m = v.meta || {};
  const when = new Date(v.scheduled_at).toLocaleString("en-US", { timeZone: state.tz, weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
  const canSkip = ["planned", "ready", "approved", "needs_auth", "failed"].includes(v.status);
  const canRe = !["rendering", "posting", "posted"].includes(v.status);
  const connected = !!state.status?.tiktok_connected;
  const canSend = ["ready", "approved", "needs_auth"].includes(v.status) && v.video_url && connected;
  const canUnapprove = v.status === "approved" && !inProgress(v);
  const canRetry = v.status === "failed" && !!v.approved_at && !!v.video_url;
  const needsConnection = !connected && (canRetry || (["ready", "approved", "needs_auth", "failed"].includes(v.status) && v.video_url));
  $("#details").innerHTML = `
    <span class="pill s-${v.status}" style="position:static">${STATUS[v.status] || v.status}</span>
    <h3 style="margin-top:10px">${esc(v.style_name)} · ${esc(v.rule_name)}</h3>
    <div class="when">${when}</div>
    ${v.caption ? `<div class="caption">${esc(v.caption)}</div><button class="copy" data-act="copy-caption">Copy caption</button>` : ""}
    <dl class="kv">
      <dt>Duration</dt><dd>${v.duration}s</dd>
      ${m.key ? `<dt>Key</dt><dd>${esc(m.key)}</dd>` : ""}
      <dt>Seed</dt><dd>${v.seed}</dd>
      ${v.render_seconds ? `<dt>Render</dt><dd>${v.render_seconds}s</dd>` : ""}
      ${v.approved_at ? `<dt>Approved</dt><dd>${new Date(v.approved_at).toLocaleString("en-US", { timeZone: state.tz })}</dd>` : ""}
      ${v.posted_at ? `<dt>Sent</dt><dd>${new Date(v.posted_at).toLocaleString("en-US", { timeZone: state.tz })}</dd>` : ""}
      <dt>ID</dt><dd>#${v.id}</dd>
    </dl>
    ${inProgress(v) ? `<div class="progress"><span class="spinner" aria-hidden="true"></span><div><strong>Sending to your TikTok inbox…</strong><div class="sub">Uploading the video and waiting for TikTok to process it. This usually takes under a minute.</div></div></div>` : ""}
    ${v.status === "posted" ? `<div class="okbox"><strong>In your TikTok inbox ✓</strong><div class="sub">Open the TikTok notification, paste the caption and post it as public.</div></div>` : ""}
    ${v.error ? `<div class="err">${esc(v.error)}</div>` : ""}
    ${needsConnection ? `<div class="banner-inline">TikTok isn't connected, so this video can't be sent yet. Run <code>scripts\\tiktok_login.py</code> and the buttons will appear here.</div>` : ""}
    <div class="actions">
      ${canRetry && connected && !inProgress(v) ? `<button class="primary" data-act="retry">Retry sending</button>` : ""}
      ${canSend && !inProgress(v) ? `<button data-act="send-now">Send to TikTok now</button>` : ""}
      ${canUnapprove ? `<button data-act="unapprove">Remove approval</button>` : ""}
      ${canRe ? `<button data-act="rerender">Generate another video</button>` : ""}
      ${canSkip ? `<button data-act="skip">Skip this time slot</button>` : ""}
    </div>`;
  const dlg = $("#modal");
  if (!dlg.open) dlg.showModal();
}

const monthKey = (iso) => new Date(iso).toLocaleDateString("en-CA", { timeZone: state.tz }).slice(0, 7);
const monthName = (key) => new Date(key + "-15T12:00:00").toLocaleDateString("en-US", { month: "long", year: "numeric" });
const future = (v) => new Date(v.scheduled_at) > new Date();
const OPEN = ["planned", "rendering", "ready", "approved", "needs_auth"];

function renderMonth() {
  const key = $("#month-pick").value;
  const vids = state.videos.filter((v) => monthKey(v.scheduled_at) === key && future(v) && OPEN.includes(v.status));
  const ready = vids.filter((v) => v.status === "ready" && v.video_url);
  const approved = vids.filter((v) => v.status === "approved");
  const pending = vids.filter((v) => v.status === "planned" || v.status === "rendering");
  $("#month-summary").innerHTML = `<b>${ready.length}</b> to approve · <b>${approved.length}</b> approved`
    + (pending.length ? ` · <b>${pending.length}</b> still being generated` : "");
  $("#month-grid").innerHTML = vids.length ? vids.map((v) => card(v, new Date())).join("") : `<p class="sub">Nothing planned for this month yet.</p>`;
  const btn = $("#month-submit");
  btn.disabled = !ready.length || !$("#month-consent").checked;
  btn.textContent = ready.length ? `Approve ${ready.length} video${ready.length > 1 ? "s" : ""} of ${monthName(key)}` : "Nothing to approve";
}

function openMonth() {
  const keys = [...new Set(state.videos.filter((v) => future(v) && OPEN.includes(v.status)).map((v) => monthKey(v.scheduled_at)))].sort();
  const firstReady = keys.find((k) => state.videos.some((v) => v.status === "ready" && future(v) && monthKey(v.scheduled_at) === k));
  $("#month-pick").innerHTML = keys.map((k) => `<option value="${k}">${monthName(k)}</option>`).join("");
  if (firstReady) $("#month-pick").value = firstReady;
  $("#month-consent").checked = false;
  $("#month-error").classList.add("hidden");
  renderMonth();
  $("#month-modal").showModal();
}

async function submitMonth() {
  const btn = $("#month-submit");
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner" aria-hidden="true"></span> Approving…`;
  const r = await fetch("/api/approve-month", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ month: $("#month-pick").value, consent: $("#month-consent").checked }) });
  if (!r.ok) {
    $("#month-error").textContent = (await r.json()).detail || "Could not approve";
    $("#month-error").classList.remove("hidden");
  }
  $("#month-consent").checked = false;
  await refresh();
  renderMonth();
}

async function copyCaption(button) {
  const text = state.videos.find((x) => x.id === state.openId)?.caption || "";
  try { await navigator.clipboard.writeText(text); }
  catch {                                    // plain http (e.g. over Tailscale): old-school copy
    const ta = document.createElement("textarea"); ta.value = text; document.body.appendChild(ta);
    ta.select(); document.execCommand("copy"); ta.remove();
  }
  button.textContent = "Copied ✓";
  setTimeout(() => { button.textContent = "Copy caption"; }, 1500);
}

async function act(name, button) {
  const id = state.openId;
  if (button) { button.disabled = true; button.innerHTML = `<span class="spinner" aria-hidden="true"></span> ${button.textContent}`; }
  const r = await fetch(`/api/videos/${id}/${name}`, { method: "POST" });
  if (!r.ok) { alert((await r.json()).detail || "Not possible"); if (button) openModal(id); return; }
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
    if ($("#month-modal").open) renderMonth();
    const open = state.videos.find((x) => x.id === state.openId);
    if ($("#modal").open && inProgress(open) && !state.fastTimer) {
      state.fastTimer = setTimeout(() => { state.fastTimer = null; refresh(); }, 2000);
    }
  } catch (e) {
    $("#conn").textContent = "no connection to the server";
    $("#conn").className = "conn off";
  }
}

document.addEventListener("click", (e) => {
  const v = e.target.closest("[data-id]");
  if (v && (!e.target.closest("dialog") || e.target.closest("#month-grid"))) { openModal(Number(v.dataset.id)); return; }
  const a = e.target.closest("[data-act]");
  if (a) {
    if (a.dataset.act === "copy-caption") copyCaption(a);
    else act(a.dataset.act, a);
  }
});
$("#close").addEventListener("click", () => $("#modal").close());
$("#modal").addEventListener("close", () => { $("#player").pause(); state.openId = null; state.watch = null; });
$("#modal").addEventListener("click", (e) => { if (e.target.id === "modal") $("#modal").close(); });
$("#filters").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  state.filter = b.dataset.f;
  document.querySelectorAll("#filters button").forEach((x) => x.classList.toggle("on", x === b));
  renderTimeline();
});
$("#jump").addEventListener("click", () => document.getElementById("now")?.scrollIntoView({ behavior: "smooth", block: "center" }));
$("#month-open").addEventListener("click", openMonth);
$("#month-close").addEventListener("click", () => $("#month-modal").close());
$("#month-pick").addEventListener("change", renderMonth);
$("#month-consent").addEventListener("change", renderMonth);
$("#month-submit").addEventListener("click", submitMonth);
window.addEventListener("scroll", () => {
  const n = document.getElementById("now");
  if (!n) return;
  const r = n.getBoundingClientRect();
  $("#jump").classList.toggle("hidden", r.top > 0 && r.bottom < innerHeight);
});

refresh();
setInterval(refresh, 15000);
