"use strict";

const STATUS = {
  posted: "Posted", ready: "Awaiting approval", approved: "Approved", planned: "Queued", rendering: "Rendering",
  posting: "Posting", failed: "Failed", needs_auth: "Waiting for TikTok", missed: "Missed",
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
  conn.textContent = s.tiktok_connected ? `TikTok connected${s.privacy === "SELF_ONLY" ? " · private" : ""}` : "TikTok not connected";
  const c = s.counts || {};
  const n = s.next;
  const nextHtml = n
    ? `<div class="next" data-id="${n.id}">${n.thumb_url ? `<img src="${n.thumb_url}" alt="">` : `<div class="ph" style="width:54px;aspect-ratio:9/16;border-radius:8px;background:${s.styles[n.style]?.bg || "#222"}"></div>`}
        <div><div class="label">Next post</div><div class="big">in ${until(n.scheduled_at)}</div>
        <div class="what">${fmtTime(n.scheduled_at)} · ${esc(n.style_name)} · ${esc(n.rule_name)}</div></div></div>`
    : `<div class="next"><div><div class="label">Next post</div><div class="big">—</div></div></div>`;
  const stat = (num, label, cls) => `<div class="card-stat"><div class="n ${cls}">${num || 0}</div><div class="l">${label}</div></div>`;
  $("#hero").innerHTML = nextHtml + stat(c.posted, "Posted", "s-posted") + stat(c.ready, "To approve", "s-ready")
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
  const canApprove = ["ready", "approved", "needs_auth", "failed"].includes(v.status) && v.video_url && state.status?.tiktok_connected;
  const canPost = v.status === "approved";
  const connected = !!state.status?.tiktok_connected;
  const canRetry = v.status === "failed" && !!v.approved_at && !!v.video_url;
  const needsConnection = !connected && (canRetry || (["ready", "approved", "needs_auth", "failed"].includes(v.status) && v.video_url));
  $("#details").innerHTML = `
    <span class="pill s-${v.status}" style="position:static">${STATUS[v.status] || v.status}</span>
    <h3 style="margin-top:10px">${esc(v.style_name)} · ${esc(v.rule_name)}</h3>
    <div class="when">${when}</div>
    ${v.caption ? `<div class="caption">${esc(v.caption)}</div>` : ""}
    <dl class="kv">
      <dt>Duration</dt><dd>${v.duration}s</dd>
      ${m.key ? `<dt>Key</dt><dd>${esc(m.key)}</dd>` : ""}
      <dt>Seed</dt><dd>${v.seed}</dd>
      ${v.render_seconds ? `<dt>Render</dt><dd>${v.render_seconds}s</dd>` : ""}
      ${v.posted_at ? `<dt>Posted</dt><dd>${new Date(v.posted_at).toLocaleString("en-US", { timeZone: state.tz })}${v.privacy ? " · " + esc(v.privacy) : ""}</dd>` : ""}
      ${v.approved_at ? `<dt>Approved</dt><dd>${new Date(v.approved_at).toLocaleString("en-US", { timeZone: state.tz })} · ${esc(v.privacy)}</dd>` : ""}
      <dt>ID</dt><dd>#${v.id}</dd>
    </dl>
    ${inProgress(v) ? `<div class="progress"><span class="spinner" aria-hidden="true"></span><div><strong>${v.status === "posting" ? "Uploading to TikTok…" : "Sending to TikTok…"}</strong><div class="sub">Uploading the video and waiting for TikTok to process it. This usually takes under a minute.</div></div></div>` : ""}
    ${v.status === "posted" && state.watch === v.id ? `<div class="okbox"><strong>Posted to TikTok ✓</strong><div class="sub">It can take a minute to show up on your profile.</div></div>` : ""}
    ${v.error ? `<div class="err">${v.status === "failed" && state.watch === v.id ? "<strong>Posting failed.</strong> " : ""}${esc(v.error)}</div>` : ""}
    ${needsConnection ? `<div class="banner-inline">TikTok isn't connected, so this video can't be posted yet. Run <code>scripts\\tiktok_login.py</code> and the buttons will appear here.</div>` : ""}
    ${canApprove && !inProgress(v) ? `<section class="approval" id="approval"><button class="primary" data-act="review">Review and approve post</button></section>` : ""}
    <div class="actions">
      ${canRetry && connected && !inProgress(v) ? `<button class="primary" data-act="retry">Retry post</button>` : ""}
      ${canPost ? `<button data-act="post-now">Post approved video now</button>` : ""}
      ${canRe ? `<button data-act="rerender">Generate another video</button>` : ""}
      ${canSkip ? `<button data-act="skip">Skip this time slot</button>` : ""}
    </div>`;
  const dlg = $("#modal");
  if (!dlg.open) dlg.showModal();
}

async function showApproval() {
  const box = $("#approval");
  if (!box) return;
  box.innerHTML = `<p class="sub">Loading account options…</p>`;
  try {
    const r = await fetch("/api/tiktok/creator-info");
    if (!r.ok) throw new Error((await r.json()).detail || "Could not reach TikTok");
    const info = await r.json();
    const labels = {
      PUBLIC_TO_EVERYONE: "Everyone",
      MUTUAL_FOLLOW_FRIENDS: "Friends (mutual followers)",
      FOLLOWER_OF_CREATOR: "Followers",
      SELF_ONLY: "Only me",
    };
    const v = state.videos.find((x) => x.id === state.openId);
    const options = info.privacy_options.map((x) => `<option value="${esc(x)}">${esc(labels[x] || x)}</option>`).join("");
    const toggle = (name, label, unavailable) => `<label class="toggle"><input type="checkbox" name="${name}" ${unavailable ? "disabled" : ""}><span>${label}${unavailable ? " · disabled for this account" : ""}</span></label>`;
    box.innerHTML = `<form id="approval-form" class="approval-form">
      <div class="approval-title">Post as <strong>@${esc(info.nickname)}</strong></div>
      <div class="limit-ok">${v.duration}s of ${info.max_duration}s allowed</div>
      <label class="field"><span>Caption</span><textarea name="caption" maxlength="2200" required>${esc(v.caption || "")}</textarea></label>
      <label class="field"><span>Who can watch this video?</span><select name="privacy" required><option value="" selected disabled>Choose privacy…</option>${options}</select></label>
      <fieldset><legend>Allow users to</legend>
        ${toggle("allow_comment", "Comment", info.comment_disabled)}
        ${toggle("allow_duet", "Duet", info.duet_disabled)}
        ${toggle("allow_stitch", "Stitch", info.stitch_disabled)}
      </fieldset>
      <label class="toggle"><input type="checkbox" name="commercial"><span>Disclose video content: this video promotes a brand, product or service</span></label>
      <div class="commercial-options hidden">
        ${toggle("brand_organic", "Your brand · promotional content", false)}
        ${toggle("brand_content", "Branded content · paid partnership", false)}
        <p class="sub commercial-note"></p>
      </div>
      <label class="toggle aigc"><input type="checkbox" name="is_aigc"><span>Label as AI-generated content</span></label>
      <label class="consent"><input type="checkbox" name="consent" required><span>By posting, you agree to TikTok's Music Usage Confirmation and authorize this video to be uploaded.</span></label>
      <div class="approval-actions"><button type="submit" class="primary" data-post-now="false">Approve for scheduled time</button><button type="submit" data-post-now="true">Approve and post now</button></div>
      <div class="err hidden" id="approval-error"></div>
    </form>`;
  } catch (e) {
    box.innerHTML = `<div class="err">${esc(e.message)}</div>`;
  }
}

async function submitApproval(e) {
  e.preventDefault();
  const submitter = e.submitter;
  const err = $("#approval-error");
  const form = e.target;
  const payload = {
    caption: form.elements.caption.value,
    privacy: form.elements.privacy.value,
    disable_comment: !form.elements.allow_comment.checked,
    disable_duet: !form.elements.allow_duet.checked,
    disable_stitch: !form.elements.allow_stitch.checked,
    commercial: form.elements.commercial.checked,
    brand_content: form.elements.commercial.checked && form.elements.brand_content.checked,
    brand_organic: form.elements.commercial.checked && form.elements.brand_organic.checked,
    is_aigc: form.elements.is_aigc.checked,
    consent: form.elements.consent.checked,
    post_now: submitter?.dataset.postNow === "true",
  };
  document.querySelectorAll("#approval-form button").forEach((b) => b.disabled = true);
  if (submitter) submitter.innerHTML = `<span class="spinner" aria-hidden="true"></span> ${payload.post_now ? "Sending…" : "Approving…"}`;
  const r = await fetch(`/api/videos/${state.openId}/approve`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  if (!r.ok) {
    err.textContent = (await r.json()).detail || "Could not approve";
    err.classList.remove("hidden");
    document.querySelectorAll("#approval-form button").forEach((b) => b.disabled = false);
    if (submitter) submitter.textContent = payload.post_now ? "Approve and post now" : "Approve for scheduled time";
    return;
  }
  if (payload.post_now) state.watch = state.openId;
  await refresh();
  openModal(state.openId);
}

function updateCommercial(form) {
  const on = form.elements.commercial.checked;
  form.querySelector(".commercial-options").classList.toggle("hidden", !on);
  const branded = form.elements.brand_content.checked;
  const organic = form.elements.brand_organic.checked;
  const privateOption = [...form.elements.privacy.options].find((o) => o.value === "SELF_ONLY");
  if (privateOption) privateOption.disabled = on && branded;
  if (on && branded && form.elements.privacy.value === "SELF_ONLY") form.elements.privacy.value = "";
  const note = form.querySelector(".commercial-note");
  note.textContent = branded ? "Your video will be labeled as 'Paid partnership'." : organic ? "Your video will be labeled as 'Promotional content'." : "Select at least one option.";
  const consent = form.querySelector(".consent span");
  consent.textContent = on && branded
    ? "By posting, you agree to TikTok's Branded Content Policy and Music Usage Confirmation, and authorize this video to be uploaded."
    : "By posting, you agree to TikTok's Music Usage Confirmation and authorize this video to be uploaded.";
}

function batchForm(info, v) {
  const labels = { PUBLIC_TO_EVERYONE: "Everyone", MUTUAL_FOLLOW_FRIENDS: "Friends", FOLLOWER_OF_CREATOR: "Followers", SELF_ONLY: "Only me" };
  const options = info.privacy_options.map((x) => `<option value="${esc(x)}">${esc(labels[x] || x)}</option>`).join("");
  const toggle = (name, label, unavailable) => `<label class="toggle"><input type="checkbox" name="${name}" ${unavailable ? "disabled" : ""}><span>${label}${unavailable ? " · disabled" : ""}</span></label>`;
  return `<form class="approval-form batch-form" data-video-id="${v.id}">
    <div class="batch-card-head"><div><strong>${fmtDay(dayKey(v.scheduled_at)).replace(/<[^>]+>/g, "")} · ${fmtTime(v.scheduled_at)}</strong><div class="sub">${esc(v.style_name)}</div><div class="sub">${esc(v.rule_name)} · ${v.duration}s</div></div></div>
    <video class="batch-preview" src="${v.video_url}" poster="${v.thumb_url}" controls playsinline preload="none"></video>
    <label class="field"><span>Caption</span><textarea name="caption" maxlength="2200" required>${esc(v.caption || "")}</textarea></label>
    <label class="field"><span>Who can watch this video?</span><select name="privacy" required><option value="" selected disabled>Choose…</option>${options}</select></label>
    <fieldset><legend>Allow users to · tick manually to allow</legend>${toggle("allow_comment", "Comment", info.comment_disabled)}${toggle("allow_duet", "Duet", info.duet_disabled)}${toggle("allow_stitch", "Stitch", info.stitch_disabled)}</fieldset>
    <label class="toggle"><input type="checkbox" name="commercial"><span>Commercial content</span></label>
    <div class="commercial-options hidden">${toggle("brand_organic", "Your brand", false)}${toggle("brand_content", "Branded content", false)}<p class="sub commercial-note"></p></div>
    <label class="toggle aigc"><input type="checkbox" name="is_aigc"><span>AI-generated content</span></label>
    <label class="consent"><input type="checkbox" name="consent" required><span>By posting, you agree to TikTok's Music Usage Confirmation and authorize this video to be uploaded.</span></label>
    <div class="err hidden form-error"></div>
  </form>`;
}

async function renderBatchDay(info) {
  const day = $("#batch-day").value;
  const videos = state.videos.filter((v) => (day === "week" || dayKey(v.scheduled_at) === day) && v.status === "ready" && v.video_url && new Date(v.scheduled_at) > new Date());
  $("#batch-list").innerHTML = videos.length ? videos.map((v) => batchForm(info, v)).join("") : `<p class="sub">No videos awaiting approval on this day.</p>`;
  updateBatchButton();
}

async function openBatch() {
  const dlg = $("#batch-modal");
  $("#batch-list").innerHTML = `<p class="sub">Loading account and videos…</p>`;
  dlg.showModal();
  try {
    const r = await fetch("/api/tiktok/creator-info");
    if (!r.ok) throw new Error((await r.json()).detail || "Could not reach TikTok");
    const info = await r.json();
    dlg._creatorInfo = info;
    const days = [...new Set(state.videos.filter((v) => v.status === "ready" && v.video_url && new Date(v.scheduled_at) > new Date()).map((v) => dayKey(v.scheduled_at)))].sort();
    const pending = state.videos.filter((v) => v.status === "ready" && v.video_url && new Date(v.scheduled_at) > new Date()).length;
    $("#batch-day").innerHTML = `<option value="week">Whole week · ${pending} post${pending === 1 ? "" : "s"}</option>`
      + days.map((d) => `<option value="${d}">${fmtDay(d).replace(/<[^>]+>/g, "")}</option>`).join("");
    await renderBatchDay(info);
  } catch (e) { $("#batch-list").innerHTML = `<div class="err">${esc(e.message)}</div>`; }
}

function payloadFromForm(form) {
  return {
    caption: form.elements.caption.value, privacy: form.elements.privacy.value,
    disable_comment: !form.elements.allow_comment.checked, disable_duet: !form.elements.allow_duet.checked,
    disable_stitch: !form.elements.allow_stitch.checked, commercial: form.elements.commercial.checked,
    brand_content: form.elements.commercial.checked && form.elements.brand_content.checked,
    brand_organic: form.elements.commercial.checked && form.elements.brand_organic.checked,
    is_aigc: form.elements.is_aigc.checked, consent: form.elements.consent.checked, post_now: false,
  };
}

function selectedBatchForms() {
  return [...document.querySelectorAll(".batch-form")].filter((f) => f.elements.consent.checked);
}

function updateBatchButton() {
  const n = selectedBatchForms().length;
  const btn = $("#batch-submit");
  btn.textContent = n ? `Approve ${n} selected post${n > 1 ? "s" : ""}` : "Approve selected posts";
  btn.disabled = n === 0;
}

async function submitBatch() {
  // Only the posts the creator reviewed and consented to are approved; the rest stay untouched.
  const forms = selectedBatchForms();
  const error = $("#batch-error");
  error.classList.add("hidden");
  if (!forms.length) {
    error.textContent = "Tick the consent box on the posts you want to approve.";
    error.classList.remove("hidden");
    return;
  }
  if (forms.some((f) => !f.reportValidity())) return;
  $("#batch-submit").disabled = true;
  $("#batch-submit").innerHTML = `<span class="spinner" aria-hidden="true"></span> Approving ${forms.length}…`;
  for (const form of forms) {
    const r = await fetch(`/api/videos/${form.dataset.videoId}/approve`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payloadFromForm(form)) });
    if (!r.ok) {
      const msg = (await r.json()).detail || "Could not approve";
      const formError = form.querySelector(".form-error"); formError.textContent = msg; formError.classList.remove("hidden");
      error.textContent = `Approval stopped at video #${form.dataset.videoId}. The previous ones stay approved.`; error.classList.remove("hidden");
      $("#batch-submit").disabled = false;
      return;
    }
  }
  await refresh();
  $("#batch-modal").close();
}

async function act(name, button) {
  const id = state.openId;
  if (button) { button.disabled = true; button.innerHTML = `<span class="spinner" aria-hidden="true"></span> ${button.textContent}`; }
  const r = await fetch(`/api/videos/${id}/${name}`, { method: "POST" });
  if (!r.ok) { alert((await r.json()).detail || "Not possible"); if (button) openModal(id); return; }
  if (name === "post-now" || name === "retry") state.watch = id;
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
  if (v && !e.target.closest("dialog")) { openModal(Number(v.dataset.id)); return; }
  const a = e.target.closest("[data-act]");
  if (a) {
    if (a.dataset.act === "review") showApproval();
    else act(a.dataset.act, a);
  }
});
document.addEventListener("submit", (e) => { if (e.target.id === "approval-form") submitApproval(e); });
document.addEventListener("change", (e) => {
  const form = e.target.closest(".approval-form");
  if (form && ["commercial", "brand_content", "brand_organic", "privacy"].includes(e.target.name)) updateCommercial(form);
  if (form && form.classList.contains("batch-form") && e.target.name === "consent") updateBatchButton();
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
$("#batch-open").addEventListener("click", openBatch);
$("#batch-close").addEventListener("click", () => $("#batch-modal").close());
$("#batch-modal").addEventListener("close", () => document.querySelectorAll(".batch-preview").forEach((p) => p.pause()));
// one preview at a time
document.addEventListener("play", (e) => {
  if (!e.target.classList?.contains("batch-preview")) return;
  document.querySelectorAll(".batch-preview").forEach((p) => { if (p !== e.target) p.pause(); });
}, true);
$("#batch-day").addEventListener("change", () => renderBatchDay($("#batch-modal")._creatorInfo));
$("#batch-submit").addEventListener("click", submitBatch);
window.addEventListener("scroll", () => {
  const n = document.getElementById("now");
  if (!n) return;
  const r = n.getBoundingClientRect();
  $("#jump").classList.toggle("hidden", r.top > 0 && r.bottom < innerHeight);
});

refresh();
setInterval(refresh, 15000);
