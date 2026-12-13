"use strict";
const $ = (s) => document.querySelector(s);
let API = null;
const S = { info: null, cfg: null, st: null, starting: { video: 0, voice: 0 } };
const PART = { video: { key: "video_on", name: "camera" }, voice: { key: "voice_on", name: "voice" } };

function toast(msg, ms = 2600) {
  const t = $("#toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove("show"), ms);
}

function setCfg(key, value) { S.cfg[key] = value; API.set(key, value); }

// ------------------------------------------------------------ choices
function pills(el, list, key, after) {
  el.innerHTML = "";
  for (const f of list) {
    const b = document.createElement("button");
    b.textContent = f.name; b.title = f.desc;
    b.className = S.cfg[key] === f.id ? "sel" : "";
    b.onclick = () => { setCfg(key, f.id); pills(el, list, key, after); after && after(); };
    el.appendChild(b);
  }
}

function options(sel, list, value, emptyLabel) {
  sel.innerHTML = "";
  if (!list.length) { sel.add(new Option(emptyLabel, "")); return; }
  for (const n of list) sel.add(new Option(n, n));
  sel.value = list.includes(value) ? value : list[0];
}

const UNIT = { pixelate: "blocks", shatter: "shards" };
function detailUI() {
  const eff = S.cfg.video_filter, d = S.info.detail[eff], box = $("#detail");
  box.hidden = !d;
  if (!d) return;
  const sl = $("#dslider"), cur = (S.cfg.detail || {})[eff] ?? d.default;
  sl.min = d.min; sl.max = d.max; sl.value = cur;
  sl.title = "Fewer is harder to recognise";
  const label = () => { $("#dval").textContent = `${sl.value} ${UNIT[eff] || "columns"}`; $("#dreset").hidden = +sl.value === d.default; };
  label();
  sl.oninput = label;
  sl.onchange = () => { S.cfg.detail = Object.assign({}, S.cfg.detail, { [eff]: +sl.value }); API.set_detail(eff, +sl.value); label(); };
  $("#dreset").onclick = () => { const x = Object.assign({}, S.cfg.detail); delete x[eff]; S.cfg.detail = x; API.set_detail(eff, null); detailUI(); };
}

// ------------------------------------------------------------ typed confirmations
function confirmTyped({ title, text, word, ok, cls, run }) {
  $("#mtitle").textContent = title;
  $("#mtext").innerHTML = `${text} Type <code>${word}</code> to confirm.`;
  const inp = $("#minput"), btn = $("#mok");
  inp.value = ""; inp.placeholder = "type " + word;
  btn.textContent = ok; btn.className = cls; btn.disabled = true;
  $("#modal").hidden = false;
  setTimeout(() => inp.focus(), 30);
  const valid = () => inp.value.trim().toLowerCase().split(/\s+/).join(" ") === word;
  inp.oninput = () => { btn.disabled = !valid(); };
  inp.onkeydown = (e) => { if (e.key === "Enter" && valid()) btn.click(); if (e.key === "Escape") $("#mcancel").click(); };
  $("#mcancel").onclick = () => { $("#modal").hidden = true; };
  btn.onclick = async () => { if (!valid()) return; $("#modal").hidden = true; await run(inp.value); };
}

function askOff(part) {
  confirmTyped({
    title: `Turn off the ${PART[part].name} disguise?`,
    text: part === "video" ? "Discord will show a black “Camera protected” picture until you turn it on again."
                           : "Discord will hear silence until you turn it on again.",
    word: "turn off", ok: "Turn off", cls: "danger",
    run: async (typed) => {
      if (await API.turn_off(part, typed)) { S.cfg[PART[part].key] = false; toast(`${part === "video" ? "Camera" : "Voice"} disguise off`); }
      else toast("Not turned off: type “turn off” exactly");
    },
  });
}

function askRestore(part) {
  confirmTyped({
    title: `Turn your ${part === "video" ? "webcam" : "microphone"} back on?`,
    text: "The kill switch switched it off because the disguise stopped unexpectedly. This switches it back on and restarts the disguise.",
    word: "turn on", ok: "Turn on", cls: "primary",
    run: async (typed) => {
      S.starting[part] = Date.now(); render();
      const r = await API.restore(typed);
      if (r === "cancelled") { S.starting[part] = 0; toast("Windows didn't give permission, so it stays switched off"); }
    },
  });
}

async function turnOn(part) {
  S.starting[part] = Date.now(); S.cfg[PART[part].key] = true; render();
  const r = await API.turn_on([part]);
  if (r === "cancelled") { S.starting[part] = 0; S.cfg[PART[part].key] = false; toast("Windows didn't give permission, so it stays off"); }
}

// ------------------------------------------------------------ updates (changelog first)
function esc(s) { return s.replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]); }
function notesHtml(md) {
  // a small, safe subset of Markdown: headings, bullets, **bold**, `code`; everything escaped first
  const out = []; let list = false;
  const inline = (t) => esc(t).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/\*([^*\s][^*]*?)\*/g, "<i>$1</i>").replace(/`([^`]+)`/g, "<code>$1</code>");
  for (const raw of (md || "").split(/\r?\n/)) {
    const line = raw.trim();
    const li = line.match(/^[-*]\s+(.*)/);
    if (li) { if (!list) { out.push("<ul>"); list = true; } out.push("<li>" + inline(li[1]) + "</li>"); continue; }
    if (list) { out.push("</ul>"); list = false; }
    const h = line.match(/^#{1,6}\s+(.*)/);
    if (h) out.push("<h4>" + inline(h[1]) + "</h4>");
    else if (line) out.push("<p>" + inline(line) + "</p>");
  }
  if (list) out.push("</ul>");
  return out.join("") || "<p>No changelog was published for this version.</p>";
}

function showUpdate(u) {
  $("#utitle").textContent = `Update to ${u.latest}`;
  $("#usub").textContent = `You have ${u.current}.` + (u.published ? ` Released ${u.published}.` : "") + " Here's what changes:";
  $("#unotes").innerHTML = notesHtml(u.notes);
  $("#uerr").hidden = true; $("#ubar").hidden = true;
  const ok = $("#uok"); ok.disabled = false; ok.textContent = "Install update";
  $("#umodal").hidden = false;
  $("#ucancel").onclick = () => { $("#umodal").hidden = true; };
  ok.onclick = async () => {
    if (S.st && S.st.guard) { $("#uerr").textContent = "Turn the camera and voice off first (type “turn off”): updating would stop your protection."; $("#uerr").hidden = false; return; }
    ok.disabled = true; ok.textContent = "Updating…"; $("#ubar").hidden = false;
    await API.update_install();
    const tick = async () => {
      const s = await API.update_state();
      $("#ubar i").style.width = Math.round((s.progress || 0) * 100) + "%";
      if (s.status === "error") { $("#uerr").textContent = s.error; $("#uerr").hidden = false; ok.disabled = false; ok.textContent = "Try again"; $("#ubar").hidden = true; return; }
      if (s.status === "installing") { ok.textContent = "Restarting…"; }
      setTimeout(tick, 300);
    };
    tick();
  };
}

async function pollUpdate(n = 0) {
  const u = await API.update_state();
  if (u.status === "checking" || (u.status === "idle" && n < 40)) return setTimeout(() => pollUpdate(n + 1), 750);
  const b = $("#updbtn");
  if (u.status === "available") {
    b.hidden = false; b.textContent = `Update to ${u.latest}`; b.onclick = async () => showUpdate(await API.update_state());
  }
}

// ------------------------------------------------------------ status
function partState(part) {
  const st = S.st || {}, g = st.guard, tripped = st.tripped || [];
  const want = S.cfg[PART[part].key];
  const run = st[part];
  if (tripped.includes(part)) return "tripped";
  if (g && g.phase === "on" && want) return run ? "on" : "starting";
  if (S.starting[part] && Date.now() - S.starting[part] < 120000) return "starting";
  return "off";
}

function render() {
  const st = S.st || {}, g = st.guard, failed = (g && g.failed) || {};
  for (const part of ["video", "voice"]) {
    const ps = partState(part);
    if (ps === "on" || ps === "tripped" || (ps === "off" && !S.cfg[PART[part].key])) S.starting[part] = 0;
    const card = $(part === "video" ? "#vcard" : "#acard");
    const pow = $(part === "video" ? "#vpow" : "#apow");
    const stat = $(part === "video" ? "#vstat" : "#astat");
    card.className = "card" + (ps === "on" ? " on" : ps === "tripped" ? " bad" : "");
    pow.className = "power" + (ps === "on" ? " on" : ps === "starting" ? " busy" : "");
    pow.querySelector("span").textContent = ps === "on" ? "On" : ps === "starting" ? "Starting" : "Off";
    pow.disabled = ps === "tripped";
    $(part === "video" ? "#vkill" : "#akill").hidden = ps !== "tripped";
    const run = st[part];
    let text = "Off", cls = "";
    if (ps === "tripped") { text = "Kill switch tripped"; cls = "bad"; }
    else if (ps === "starting") {
      text = g && g.phase === "setup" ? (g.message || "Setting up…") : g && g.message && g.message !== "Protected" ? g.message : g ? "Starting…" : "Waiting for Windows permission…";
    }
    else if (ps === "on" && failed[part]) { text = "Couldn't start (" + failed[part] + ")"; cls = "warn"; }
    else if (ps === "on" && run && run.error) { text = run.error; cls = "warn"; }
    else if (ps === "on" && part === "video") { text = run.watching ? `On · Discord is watching · ${run.fps} fps` : "On · ready for Discord"; cls = "on"; }
    else if (ps === "on") { text = `On · ${run.mic || "microphone"}`; cls = "on"; }
    stat.textContent = text; stat.className = cls;
  }
  // preview
  const pv = $("#preview"), vps = partState("video");
  if (st.preview && vps === "on") { $("#pimg").src = st.preview; pv.classList.add("live"); }
  else {
    pv.classList.remove("live");
    $("#pcardsub").textContent = vps === "tripped" ? "Kill switch: webcam switched off" : vps === "starting" ? "Starting…" : "Camera off";
  }
  // voice meter
  const a = st.voice;
  $("#meter").style.width = Math.round((a && partState("voice") === "on" ? a.level : 0) * 100) + "%";
  $("#meterbox").classList.toggle("shut", !(a && a.gate_open));
}

function footer() {
  const i = S.info, need = [];
  if (!i.camera_installed) need.push("One Click OpSec Camera");
  if (!i.cable) need.push('VB-CABLE (a free virtual microphone by VB-Audio; turning voice on accepts its <a href="#" id="lic">licence</a>)');
  let html = 'In Discord: <b>Camera</b> → One Click OpSec Camera &nbsp;·&nbsp; <b>Input device</b> → CABLE Output';
  if (!i.win11) html += "<br>The camera needs Windows 11. Voice works on Windows 10 too.";
  else if (need.length) html += "<br>The first time, OpSec installs " + need.join(" and ") + ".";
  $("#foot").innerHTML = html;
  const lic = $("#lic"); if (lic) lic.onclick = (e) => { e.preventDefault(); API.open_url("https://vb-audio.com/Services/licensing.htm"); };
}

async function poll() {
  for (;;) {
    try { S.st = await API.status(true); } catch (e) { }
    try { render(); } catch (e) { console.error(e); }
    await new Promise(r => setTimeout(r, 140));
  }
}

function onPower(part) {
  const ps = partState(part);
  if (ps === "tripped") return askRestore(part);
  if (ps === "on" || (ps === "starting" && S.st && S.st.guard)) return askOff(part);
  if (ps === "off") turnOn(part);
}

async function start() {
  API = window.pywebview.api;
  S.info = await API.init();
  S.cfg = S.info.cfg;
  pollUpdate();
  pills($("#vpills"), S.info.video_filters, "video_filter", detailUI);
  pills($("#apills"), S.info.voice_filters, "voice_filter");
  detailUI();
  options($("#camsel"), S.info.cameras, S.cfg.camera, "No webcam found");
  options($("#micsel"), S.info.mics, S.cfg.mic, "Default microphone");
  $("#camsel").onchange = (e) => setCfg("camera", e.target.value);
  $("#micsel").onchange = (e) => setCfg("mic", e.target.value);
  $("#monitor").checked = S.cfg.monitor; $("#monitor").onchange = (e) => setCfg("monitor", e.target.checked);
  footer();
  $("#vpow").onclick = () => onPower("video");
  $("#apow").onclick = () => onPower("voice");
  $("#vback").onclick = () => askRestore("video");
  $("#aback").onclick = () => askRestore("voice");
  $("#drag").addEventListener("mousedown", (e) => { if (e.button === 0 && e.detail === 1) API.win_drag(); });
  $("#drag").addEventListener("dblclick", () => API.win_max());
  $("#wmin").onclick = () => API.win_min();
  $("#wmax").onclick = () => API.win_max();
  $("#wclose").onclick = () => API.win_close();
  setInterval(async () => { try { Object.assign(S.info, await API.devices()); footer(); } catch (e) { } }, 8000);
  poll();
}
window.addEventListener("pywebviewready", start);
