"use strict";
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
let API = null;
const S = { info: null, cfg: null, st: null, starting: 0 };

function toast(msg, ms = 2600) {
  const t = $("#toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove("show"), ms);
}

function setCfg(key, value) { S.cfg[key] = value; API.set(key, value); }

// ------------------------------------------------------------ tiles
function tiles(el, list, key) {
  el.innerHTML = "";
  for (const f of list) {
    const b = document.createElement("button");
    b.className = "tile" + (S.cfg[key] === f.id ? " sel" : "");
    b.innerHTML = `<b>${f.name}</b><span>${f.desc}</span>`;
    b.onclick = () => { setCfg(key, f.id); tiles(el, list, key); };
    el.appendChild(b);
  }
}

function options(sel, list, value, emptyLabel) {
  sel.innerHTML = "";
  if (!list.length) { const o = new Option(emptyLabel, ""); sel.add(o); return; }
  for (const n of list) sel.add(new Option(n, n));
  sel.value = list.includes(value) ? value : list[0];
}

function segs() {
  $$("#level button").forEach(b => { b.classList.toggle("sel", b.dataset.v === S.cfg.level); b.onclick = () => { setCfg("level", b.dataset.v); segs(); }; });
  $$("#colors button").forEach(b => { b.classList.toggle("sel", b.dataset.v === S.cfg.ascii_color); b.onclick = () => { setCfg("ascii_color", b.dataset.v); segs(); }; });
}

// ------------------------------------------------------------ off confirmation
function confirmOff(part) {
  const what = { video: "camera disguise", voice: "voice disguise", all: "One Click OpSec" }[part];
  $("#mtitle").textContent = `Turn off ${what}?`;
  $("#mtext").innerHTML = part === "all"
    ? "Discord will show <i>Camera protected</i> and hear silence until you turn it on again. Type <code>off</code> to confirm."
    : `Type <code>off</code> to confirm.`;
  const inp = $("#minput"), ok = $("#mok");
  inp.value = ""; inp.placeholder = "type off"; ok.disabled = true;
  ok.textContent = "Turn off"; ok.className = "danger";
  $("#modal").hidden = false;
  setTimeout(() => inp.focus(), 30);
  inp.oninput = () => { ok.disabled = inp.value.trim().toLowerCase() !== "off"; };
  inp.onkeydown = (e) => { if (e.key === "Enter" && !ok.disabled) ok.click(); if (e.key === "Escape") $("#mcancel").click(); };
  $("#mcancel").onclick = () => { $("#modal").hidden = true; };
  ok.onclick = async () => {
    const done = await API.turn_off(part, inp.value);
    $("#modal").hidden = true;
    if (done) {
      if (part !== "voice") S.cfg.video_on = false;
      if (part !== "video") S.cfg.voice_on = false;
      toast(part === "all" ? "Turning off…" : `Turned off ${what}`);
    }
  };
}

// ------------------------------------------------------------ restore after a kill-switch trip
function confirmRestore() {
  $("#mtitle").textContent = "Turn your webcam and mic back on?";
  $("#mtext").innerHTML = "The kill switch switched them off because OpSec stopped unexpectedly. "
    + "This switches them back on and restarts the disguise. Type <code>turn on</code> to confirm.";
  const inp = $("#minput"), ok = $("#mok");
  inp.value = ""; inp.placeholder = "type turn on"; ok.disabled = true;
  ok.textContent = "Turn on"; ok.className = "primary";
  $("#modal").hidden = false;
  setTimeout(() => inp.focus(), 30);
  const valid = () => inp.value.trim().toLowerCase().split(/\s+/).join(" ") === "turn on";
  inp.oninput = () => { ok.disabled = !valid(); };
  inp.onkeydown = (e) => { if (e.key === "Enter" && !ok.disabled) ok.click(); if (e.key === "Escape") $("#mcancel").click(); };
  $("#mcancel").onclick = () => { $("#modal").hidden = true; };
  ok.onclick = async () => {
    $("#modal").hidden = true;
    S.starting = Date.now(); render();
    const r = await API.restore(inp.value);
    if (r === "cancelled") { S.starting = 0; toast("Windows didn't give permission, so the kill switch stays on"); }
    else toast("Switching your webcam and mic back on…");
  };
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
    if (S.st && S.st.guard) { $("#uerr").textContent = "Turn OpSec off first (type “off”): updating would stop your protection."; $("#uerr").hidden = false; return; }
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

async function turnOn(parts) {
  S.starting = Date.now();
  render();
  const r = await API.turn_on(parts);
  if (r === "cancelled") { S.starting = 0; toast("Windows didn't give permission, so OpSec is still off"); }
  parts.forEach(p => S.cfg[p + "_on"] = true);
}

// ------------------------------------------------------------ status
function render() {
  const st = S.st || {};
  const g = st.guard;
  const tripped = st.tripped || [];
  const on = !!g && g.phase === "on";
  const setup = !!g && g.phase === "setup";
  if (g) S.starting = 0;
  const starting = !g && S.starting && Date.now() - S.starting < 120000;
  const chip = $("#chip");
  chip.className = "chip" + (tripped.length ? " bad" : on ? " on" : (setup || starting) ? " busy" : "");
  chip.querySelector("span").textContent = tripped.length ? "KILL SWITCH" : on ? "PROTECTED" : (setup || starting) ? "STARTING" : "OFF";

  const big = $("#bigbtn"), txt = $("#bigtxt");
  big.className = "bigbtn" + (tripped.length ? " bad" : on ? " locked" : (setup || starting) ? " busy" : "");
  txt.textContent = tripped.length ? "Turn back on…" : on ? "OpSec is on" : (setup || starting) ? "Starting…" : "Turn on OpSec";
  $("#ptitle").textContent = tripped.length ? "Your webcam and mic are switched off"
    : on ? "Locked until you restart the PC" : setup ? (g.message || "Setting up…") : starting ? "Waiting for Windows permission…" : "Off";
  $("#psub").textContent = tripped.length
    ? `OpSec's ${tripped.map(t => t === "video" ? "camera" : "voice").join(" and ")} stopped unexpectedly, so Windows switched the real device off. Click the button and type “turn on” to get it back, or restart your PC.`
    : on ? "Your real face and voice never reach Discord. To stop early, use Turn off and type “off”."
    : "One click hides your face and voice in Discord. It stays on until you restart the PC or type “off”.";
  $("#offall").hidden = !on;

  // camera card
  const v = st.video, vOn = on && S.cfg.video_on;
  $("#vsw").classList.toggle("on", vOn);
  const vs = $("#vstat");
  const failed = (g && g.failed) || {};
  if (tripped.includes("video")) { vs.textContent = "Kill switch tripped: webcam switched off"; vs.className = "bad"; }
  else if (vOn && failed.video) { vs.textContent = "Couldn't start the camera disguise (" + failed.video + ")"; vs.className = "warn"; }
  else if (vOn && v && v.error) { vs.textContent = v.error; vs.className = "warn"; }
  else if (vOn && v) { vs.textContent = v.watching ? `Protected · Discord is watching · ${v.fps} fps` : "Protected · ready for Discord"; vs.className = "on"; }
  else if (vOn) { vs.textContent = "Starting…"; vs.className = ""; }
  else { vs.textContent = S.cfg.video_on ? "Off until you turn OpSec on" : "Off"; vs.className = ""; }

  // voice card
  const a = st.voice, aOn = on && S.cfg.voice_on;
  $("#asw").classList.toggle("on", aOn);
  const as = $("#astat");
  if (tripped.includes("voice")) { as.textContent = "Kill switch tripped: microphone switched off"; as.className = "bad"; }
  else if (aOn && failed.voice) { as.textContent = "Couldn't start the voice disguise (" + failed.voice + ")"; as.className = "warn"; }
  else if (aOn && a && a.error) { as.textContent = a.error; as.className = "warn"; }
  else if (aOn && a) { as.textContent = `Protected · ${a.mic || "microphone"}`; as.className = "on"; }
  else if (aOn) { as.textContent = "Starting…"; as.className = ""; }
  else { as.textContent = S.cfg.voice_on ? "Off until you turn OpSec on" : "Off"; as.className = ""; }
  const lvl = a ? a.level : 0;
  $("#meter").style.width = Math.round(lvl * 100) + "%";
  $(".meter").classList.toggle("shut", !(a && a.gate_open));

  // preview
  const pv = $("#preview");
  if (st.preview) { $("#pimg").src = st.preview; pv.classList.add("live"); }
  else { pv.classList.remove("live"); $("#pcardsub").textContent = tripped.includes("video") ? "Kill switch tripped: your webcam is switched off" : on ? "Starting the disguise…" : "This is what Discord sees while OpSec is off"; }
}

function setupNote() {
  const i = S.info, el = $("#setup");
  const need = [];
  if (!i.camera_installed) need.push("One Click OpSec Camera");
  if (!i.cable) need.push('VB-CABLE, a free virtual microphone by VB-Audio (by turning on you accept its <a id="lic">licence</a>)');
  el.innerHTML = !i.win11 ? "One Click OpSec Camera needs Windows 11. Voice disguise works on Windows 10 too."
    : need.length ? "The first time you turn on, OpSec installs " + need.join(" and ") + ". Windows asks for permission once." : "";
  const lic = $("#lic"); if (lic) lic.onclick = () => API.open_url("https://vb-audio.com/Services/licensing.htm");
}

async function poll() {
  for (;;) {
    try { S.st = await API.status(true); } catch (e) { }
    try { render(); } catch (e) { console.error(e); }
    await new Promise(r => setTimeout(r, 140));
  }
}

async function start() {
  API = window.pywebview.api;
  S.info = await API.init();
  pollUpdate();
  S.cfg = S.info.cfg;
  tiles($("#vtiles"), S.info.video_filters, "video_filter");
  tiles($("#atiles"), S.info.voice_filters, "voice_filter");
  options($("#camsel"), S.info.cameras, S.cfg.camera, "No webcam found");
  options($("#micsel"), S.info.mics, S.cfg.mic, "Default microphone");
  $("#camsel").onchange = (e) => setCfg("camera", e.target.value);
  $("#micsel").onchange = (e) => setCfg("mic", e.target.value);
  $("#gate").value = S.cfg.gate; $("#gate").oninput = (e) => setCfg("gate", +e.target.value);
  $("#monitor").checked = S.cfg.monitor; $("#monitor").onchange = (e) => setCfg("monitor", e.target.checked);
  segs();
  setupNote();

  $("#bigbtn").onclick = () => {
    const st = S.st || {};
    if ((st.tripped || []).length) { if (!S.starting) confirmRestore(); return; }
    if (st.guard || S.starting) return;
    const parts = [];
    if (S.cfg.video_on) parts.push("video");
    if (S.cfg.voice_on) parts.push("voice");
    turnOn(parts.length ? parts : ["video", "voice"]);
  };
  $("#offall").onclick = () => confirmOff("all");
  $("#vsw").onclick = () => {
    const on = S.st && S.st.guard && S.cfg.video_on;
    if (on) confirmOff("video"); else turnOn(["video"]);
  };
  $("#asw").onclick = () => {
    const on = S.st && S.st.guard && S.cfg.voice_on;
    if (on) confirmOff("voice"); else turnOn(["voice"]);
  };

  $("#drag").addEventListener("mousedown", (e) => { if (e.button === 0 && e.detail === 1) API.win_drag(); });
  $("#drag").addEventListener("dblclick", () => API.win_max());
  $("#wmin").onclick = () => API.win_min();
  $("#wmax").onclick = () => API.win_max();
  $("#wclose").onclick = () => API.win_close();
  setInterval(async () => { try { Object.assign(S.info, await API.devices()); setupNote(); } catch (e) { } }, 8000);
  poll();
}
window.addEventListener("pywebviewready", start);
