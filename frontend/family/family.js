// Khru Chang family view (API.md D15). Plain JS, no build step, relative URLs only.
// Written for a grandparent who may not read well, maybe on an old phone: one big Listen button,
// large Thai, English only as subtitles (EN toggle), and a message to copy into LINE for parents
// working far away. Routes (hash):
//   #/                    "ask the teacher for your family link"
//   #/{student}           4-digit family code keypad
//   #/{student}/{code}    the child's summary (the teacher's QR code opens this directly)
"use strict";

const app = document.getElementById("app");
const TIMEOUT_MS = 60000;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const icon = (id, w = 24, h = w) => `<svg width="${w}" height="${h}" aria-hidden="true"><use href="#${id}"/></svg>`;
const MOODS = ["idle", "happy", "encouraging", "celebrate"];
const ele = (mood, w = 96) =>
  `<svg class="ele" width="${w}" height="${Math.round(w * 112 / 120)}" aria-hidden="true"><use href="#ele-${MOODS.includes(mood) ? mood : "idle"}"/></svg>`;

// ---------- language: Thai always; English shown underneath as subtitles ----------
const LANG_KEY = "kc-lang"; // shared with the kids' app on this phone
let en = false;
try { en = localStorage.getItem(LANG_KEY) === "en"; } catch { /* private mode */ }
const sub = (text) => (en && text ? `<span class="en">${esc(text)}</span>` : "");
const both = (th, enText) => `${esc(th)}${sub(enText)}`;
const langSwitch = () => `
  <button class="lang" data-act="lang" aria-pressed="${en}" aria-label="English subtitles">
    <span class="on">ไทย</span><span${en ? ' class="on"' : ""}>EN</span></button>`;
const gradeLabel = (g) => (g <= 6 ? `ป.${g}` : `ม.${g - 6}`);
const gradeEn = (g) => (g <= 6 ? `P.${g}` : `M.${g - 6}`);

class ApiError extends Error {
  constructor(status, th, enMsg, code) { super(th); this.status = status; this.en = enMsg; this.code = code; }
}
async function api(path) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  try {
    const r = await fetch(path, { signal: ctrl.signal });
    let body = null;
    try { body = await r.json(); } catch (e) { if (e && e.name === "AbortError") throw e; }
    if (!r.ok) {
      const d = body && body.detail;
      throw new ApiError(r.status, d && d.message_th, d && d.message_en, d && d.code);
    }
    return body;
  } finally { clearTimeout(timer); }
}
const netError = (e) => (e && e.name === "AbortError"
  ? ["กล่องครูช้างตอบช้าเกินไป ลองใหม่อีกครั้งนะคะ", "The Khru Chang box took too long. Please try again."]
  : ["ติดต่อกล่องครูช้างไม่ได้ ต่อ WiFi KhruChang ที่โรงเรียนแล้วลองใหม่นะคะ",
     "Can't reach the Khru Chang box. Join the KhruChang WiFi at the school, then try again."]);

// ---------- audio: phones only play after a tap, so unlock one element on the first tap ----------
const player = new Audio();
let unlocked = false, playing = false;
document.addEventListener("click", () => {
  if (unlocked) return;
  player.src = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=";
  player.play().then(() => { unlocked = true; }, () => {});
});
player.addEventListener("ended", () => { playing = false; markListen(); });
player.addEventListener("pause", () => { playing = false; markListen(); });
function listen(url) {
  if (playing) { player.pause(); return; }
  player.src = url;
  playing = true; markListen();
  player.play().catch(() => { playing = false; markListen(true); });
}
function markListen(failed) {
  const b = document.querySelector(".listen");
  if (!b) return;
  b.classList.toggle("playing", playing);
  b.querySelector(".li-ico").innerHTML = icon(playing ? "pause" : "play", 34, 36);
  b.querySelector(".li-th").textContent = failed ? "เปิดเสียงไม่ได้" : playing ? "กดเพื่อหยุด" : "ฟังสรุป";
  const e = b.querySelector(".li-en");
  if (e) e.textContent = failed ? "Couldn't play, tap again" : playing ? "Playing, tap to stop" : "Listen";
}

// ---------- router ----------
let students = null;
window.addEventListener("hashchange", route);
async function route() {
  const [sid, code] = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  if (!sid) return renderHome();
  try {
    if (!students) students = await api("../api/students");
  } catch (e) { return renderError(...netError(e)); }
  const s = students.find((x) => x.id === sid);
  if (!s) return renderError("ไม่พบชื่อนักเรียนนี้ ขอลิงก์ใหม่จากครูนะคะ", "This child isn't on the box. Ask the teacher for a new link.");
  if (!/^\d{4}$/.test(code || "")) return renderKeypad(s);
  return loadFamily(s, code);
}

let shownHash = null;
function show(html, keepScroll) {
  // Animate only when the screen changes, not on every keypad tap or language switch.
  const still = shownHash === location.hash;
  shownHash = location.hash;
  app.innerHTML = `<div class="screen${still ? " still" : ""}">${html}</div>`;
  if (!still && !keepScroll) window.scrollTo(0, 0);
}
const avatar = (s, size) => (window.KCAvatars ? window.KCAvatars.svg(s.avatar, size, s.name) : "");

function renderHome() {
  show(`<div class="center">${ele("happy", 130)}
    <h1>${both("ครูช้าง · สำหรับครอบครัว", "Khru Chang · for families")}</h1>
    <p>${both("สแกน QR หรือเปิดลิงก์ที่ครูให้ เพื่อดูว่าหลานหรือลูกเรียนเป็นอย่างไรบ้าง",
      "Scan the QR code or open the link from the teacher to see how your child is doing.")}</p>
    ${langSwitch()}</div>`);
}

function renderError(th, enMsg, retry = true) {
  show(`<div class="center">${ele("encouraging", 120)}
    <h1>${both(th, enMsg)}</h1>
    ${retry ? `<button class="bigbtn" data-act="retry">${both("ลองใหม่", "Try again")}</button>` : ""}</div>`);
}

// ---------- keypad ----------
let digits = "", keyMsg = null, busy = false;
function renderKeypad(s) {
  const dots = [0, 1, 2, 3].map((i) => `<i class="${i < digits.length ? "on" : ""}">${i < digits.length ? digits[i] : ""}</i>`).join("");
  const keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "del", "0", "ok"];
  show(`
    <div class="bar"><span class="av">${avatar(s, 52)}</span>
      <div class="who">${esc(s.name)}<small>${esc(s.name_en)} · ${gradeLabel(s.grade)}${en ? ` (${gradeEn(s.grade)})` : ""}</small></div>${langSwitch()}</div>
    <h1 class="kp-h">${both("ใส่รหัสครอบครัว 4 ตัว", "Enter the 4-digit family code")}</h1>
    <p class="kp-sub">${both("รหัสอยู่ในกระดาษหรือข้อความจากครู", "It's on the note or message from the teacher.")}</p>
    <div class="dots${keyMsg ? " shake" : ""}" aria-label="${digits.length} / 4">${dots}</div>
    <p class="kp-msg${keyMsg ? " err" : ""}" role="alert">${keyMsg ? both(keyMsg[0], keyMsg[1]) : "&nbsp;"}</p>
    <div class="keypad">${keys.map((k) => k === "del"
      ? `<button class="key ghosty" data-key="del" aria-label="ลบ / delete">${icon("del", 34, 30)}</button>`
      : k === "ok"
        ? `<button class="key ok" data-key="ok" aria-label="ตกลง / OK" ${digits.length === 4 && !busy ? "" : "disabled"}>${icon("tick", 34)}</button>`
        : `<button class="key" data-key="${k}">${k}</button>`).join("")}</div>`);
}
function keypadStudent() {
  const sid = decodeURIComponent(location.hash.replace(/^#\/?/, "").split("/")[0]);
  return (students || []).find((x) => x.id === sid);
}
async function submitCode(s) {
  if (digits.length !== 4 || busy) return;
  busy = true; keyMsg = null; renderKeypad(s);
  try {
    await api(`../api/family/${encodeURIComponent(s.id)}?code=${digits}`);
    const code = digits; digits = ""; busy = false;
    location.hash = `#/${encodeURIComponent(s.id)}/${code}`; // the summary screen loads it again (cheap, no model)
  } catch (e) {
    busy = false; digits = "";
    if (e instanceof ApiError && e.status === 403) keyMsg = ["รหัสไม่ถูกต้อง ลองใหม่อีกครั้งนะคะ", "That code isn't right. Please try again."];
    else if (e instanceof ApiError && e.status === 429) keyMsg = ["ลองผิดหลายครั้งแล้ว รอ 10 นาทีแล้วลองใหม่ หรือถามครูนะคะ", "Too many wrong tries. Wait 10 minutes, or ask the teacher."];
    else keyMsg = netError(e);
    renderKeypad(s);
  }
}

// ---------- the family page ----------
let last = null; // {s, code, data}
async function loadFamily(s, code) {
  show(`<div class="center">${ele("idle", 110)}<h1>${both("กำลังดูข้อมูลของ" + s.name + "…", "Looking up " + s.name_en + "…")}</h1></div>`);
  try {
    const d = await api(`../api/family/${encodeURIComponent(s.id)}?code=${encodeURIComponent(code)}`);
    last = { s, code, data: d };
    renderFamily();
  } catch (e) {
    if (e instanceof ApiError && (e.status === 403 || e.status === 429)) {
      digits = "";
      keyMsg = e.status === 403 ? ["รหัสในลิงก์ไม่ถูกต้อง ใส่รหัสใหม่นะคะ", "The code in the link isn't right. Please enter it."]
        : ["ลองผิดหลายครั้งแล้ว รอ 10 นาทีแล้วลองใหม่ หรือถามครูนะคะ", "Too many wrong tries. Wait 10 minutes, or ask the teacher."];
      location.replace(`#/${encodeURIComponent(s.id)}`);
      return;
    }
    if (e instanceof ApiError && e.status === 404) return renderError("ไม่พบชื่อนักเรียนนี้ ขอลิงก์ใหม่จากครูนะคะ", "This child isn't on the box. Ask the teacher for a new link.", false);
    renderError(...netError(e));
  }
}

const ACT_ICON = [
  [/carry|borrow|add|subtract|sub|long-mult|operation/, "i-sticks"],
  [/times|division|multipl/, "i-eggs"],
  [/integer/, "i-line"],
  [/eq/, "i-scale"],
  [/plant/, "i-plant"],
  [/water/, "i-water"],
  [/vowel|word|thai|english|read/, "i-book"],
  [/money|coin|baht/, "i-coins"],
];
const actIcon = (skill) => (ACT_ICON.find(([re]) => re.test(skill || "")) || [null, "i-talk"])[1];

function stars(score, total) {
  const n = total ? Math.round((score / total) * 5) : 0;
  return `<span class="stars" aria-label="${score} / ${total}">${[0, 1, 2, 3, 4].map((i) =>
    `<svg width="26" height="26" aria-hidden="true" style="fill:${i < n ? "var(--turmeric)" : "#fff"}"><use href="#star"/></svg>`).join("")}</span>`;
}
const hhmm = (iso) => { try { return new Date(iso).toLocaleTimeString("th-TH", { hour: "2-digit", minute: "2-digit" }); } catch { return ""; } };
const KIND = { worksheet: ["ใบงาน", "worksheet"], ask: ["ถาม", "question"], flagged: ["ถามครู", "for the teacher"],
  practice: ["ฝึก", "practice"], coding: ["ช้างหาทาง", "coding"] };

function renderFamily() {
  const { s, data: d } = last;
  const st = d.stats || {};
  const mood = (d.mastered || []).length ? "celebrate" : (d.stuck_on || []).length ? "encouraging" : "happy";
  const score = d.latest_score && d.latest_score.total ? d.latest_score : null;
  const tiles = [
    [st.worksheets, "ใบงาน", "worksheets"], [st.questions, "คำถาม", "questions"],
    [st.coding_solved, "ช้างหาทาง", "coding levels"], [st.mastered, "เก่งแล้ว", "mastered"],
  ];
  show(`
    <div class="bar"><span class="av">${avatar(d.student || s, 52)}</span>
      <div class="who">${both("ครอบครัวของ" + (d.student || s).name, (d.student || s).name_en + "'s family")}
        <small>${gradeLabel((d.student || s).grade)}${en ? ` · ${gradeEn((d.student || s).grade)}` : ""} · ครูช้าง</small></div>${langSwitch()}</div>

    <div class="hero">${ele(mood, 104)}
      ${d.audio_url ? `<button class="listen" data-listen="${esc(d.audio_url)}">
        <span class="li-ico">${icon("play", 34, 36)}</span>
        <span class="li-txt"><b class="li-th">ฟังสรุป</b>${en ? `<span class="li-en">Listen</span>` : ""}</span></button>` : ""}
    </div>

    <section class="card summary">
      <p class="sum-th">${esc(d.summary_th)}</p>${sub(d.summary_en)}
      ${score ? `<div class="score">${stars(score.score, score.total)}<span>${both(`ใบงานล่าสุด ถูก ${score.score} จาก ${score.total} ข้อ`, `Latest worksheet: ${score.score} of ${score.total} right`)}</span></div>` : ""}
    </section>

    <div class="tiles">${tiles.map(([n, th, e]) => `<div class="tile"><b>${n ?? 0}</b><span>${both(th, e)}</span></div>`).join("")}</div>

    ${(d.mastered || []).length ? `<h2>${both("เก่งแล้ว", "Mastered")}</h2>
      <div class="chips">${d.mastered.map((k) => `<span class="chip good">${icon("tick", 18)}${both(k.label_th, k.label_en)}</span>`).join("")}</div>` : ""}
    ${(d.stuck_on || []).length ? `<h2>${both("กำลังฝึก", "Still practising")}</h2>
      <div class="chips">${d.stuck_on.map((k) => `<span class="chip work">${both(k.label_th, k.label_en)}</span>`).join("")}</div>` : ""}

    ${(d.home_activities || []).length ? `<h2>${both("ทำที่บ้านด้วยกัน", "Try at home together")}</h2>
      <div class="acts">${d.home_activities.map((a) => `<div class="act">${icon(actIcon(a.skill), 48)}<p>${both(a.th, a.en)}</p></div>`).join("")}</div>` : ""}

    ${(d.highlights || []).length ? `<h2>${both("ล่าสุดที่โรงเรียน", "Recently at school")}</h2>
      <ol class="hl">${d.highlights.map((h) => { const k = KIND[h.kind] || [h.kind, h.kind];
        return `<li><span class="when">${hhmm(h.time)}</span><span class="kind">${both(k[0], k[1])}</span><span class="what">${both(h.summary_th, h.summary_en)}</span></li>`; }).join("")}</ol>` : ""}

    ${d.line_message_th ? `<h2>${both("ส่งข่าวถึงพ่อแม่", "Send news to the parents")}</h2>
      <section class="card line">
        <p class="hint">${both("คัดลอกข้อความนี้ แล้ววางใน LINE ตอนมีสัญญาณ", "Copy this message and paste it into LINE when there's signal.")}</p>
        <div class="msg" id="line-msg">${esc(d.line_message_th)}</div>${sub(d.line_message_en)}
        <button class="bigbtn" data-act="copy" id="copy-btn">${icon("copy", 26)}<span class="cp-txt">${both("คัดลอกส่ง LINE", "Copy for LINE")}</span></button>
      </section>` : ""}

    <p class="foot">${both("ข้อมูลนี้อยู่ในกล่องครูช้างที่โรงเรียนเท่านั้น", "This information stays on the Khru Chang box at the school.")}</p>`);
}

// Clipboard: navigator.clipboard needs HTTPS, and the box is plain HTTP, so fall back to a hidden
// textarea + execCommand("copy"). If even that fails, select the message so it can be copied by hand.
function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text).then(() => true, () => fallbackCopy(text));
  return Promise.resolve(fallbackCopy(text));
}
function fallbackCopy(text) {
  const ta = document.createElement("textarea");
  ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.top = "-1000px";
  document.body.appendChild(ta); ta.select(); ta.setSelectionRange(0, text.length);
  let ok = false;
  try { ok = document.execCommand("copy"); } catch { ok = false; }
  ta.remove();
  return ok;
}
function selectMsg() {
  const el = document.getElementById("line-msg");
  if (!el) return;
  const r = document.createRange(); r.selectNodeContents(el);
  const sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(r);
}

// ---------- events ----------
app.addEventListener("click", async (ev) => {
  const t = ev.target.closest("button");
  if (!t) return;
  if (t.dataset.act === "lang") {
    en = !en;
    try { localStorage.setItem(LANG_KEY, en ? "en" : "th"); } catch { /* private mode */ }
    if (last && location.hash.split("/").length > 2) renderFamily(); else route();
  } else if (t.dataset.act === "retry") route();
  else if (t.dataset.listen) listen(t.dataset.listen);
  else if (t.dataset.act === "copy") {
    const ok = await copyText(last.data.line_message_th);
    const label = t.querySelector(".cp-txt");
    if (ok) { t.classList.add("done"); label.innerHTML = both("คัดลอกแล้ว ไปวางใน LINE ได้เลย", "Copied. Paste it into LINE."); }
    else { selectMsg(); label.innerHTML = both("เลือกข้อความให้แล้ว กดค้างเพื่อคัดลอก", "Message selected: press and hold to copy."); }
  } else if (t.dataset.key) {
    const s = keypadStudent();
    if (!s) return;
    const k = t.dataset.key;
    if (k === "del") { digits = digits.slice(0, -1); keyMsg = null; renderKeypad(s); }
    else if (k === "ok") submitCode(s);
    else if (digits.length < 4) {
      digits += k; keyMsg = null; renderKeypad(s);
      if (digits.length === 4) submitCode(s);
    }
  }
});

route();
