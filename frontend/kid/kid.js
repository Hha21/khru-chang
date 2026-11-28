// Khru Chang kids' app. Plain JS, no build step. Contract: API.md (relative URLs only).
// Routes (hash, so the phone's back button works):
//   #/                     who are you?
//   #/s/{student}          lessons for the student's grade
//   #/s/{student}/l/{id}   lesson: read, ask, take a worksheet photo
//   #/s/{student}/l/{id}/result   worksheet result (in memory only)
//   #/s/{student}/l/{id}/practice practise 3 more (D9, in memory only)
//   #/s/{student}/ask      ask anything, no lesson (D7)
"use strict";

const app = document.getElementById("app");
const photoInput = document.getElementById("photo");
const TIMEOUT_MS = 60000;

const state = {
  students: null,
  grade: 0,             // 0 = all grades (picker filter)
  picked: null,         // student id highlighted on the picker
  lessons: {},          // grade -> [lesson summary]
  lesson: {},           // id -> full lesson
  chat: {},             // "student:lesson" -> [{q, r | err | pending}]
  result: null,         // {key, lessonId, photoUrl, data | err | pending}
  replies: {},          // student id -> {question_id: reply} from GET /api/replies (D5)
  practice: null,       // D9: {key, lessonId, data | err | pending, answers: [marked], sending, sendErr}
};

// ---------- helpers ----------
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// Language: a UI preference for whoever holds the phone (Patrick tests in English), not the child.
// Thai is the default; English uses the API's *_en fields and falls back to Thai when one is null.
const LANG_KEY = "kc-lang";
let lang = "th";
try { if (localStorage.getItem(LANG_KEY) === "en") lang = "en"; } catch { /* private mode: Thai */ }
document.documentElement.lang = lang;
const EN = () => lang === "en";
const L = (th, en) => (EN() ? en : th);
const tx = (o, base) => (o ? (EN() && o[base + "_en"] != null ? o[base + "_en"] : o[base + "_th"]) : "");
const nameOf = (s) => (EN() && s.name_en ? s.name_en : s.name);
// Same ป./ม. convention in both languages (the dashboard uses it too): P.1-P.6, M.1-M.3.
const gradeLabel = (g) => (g <= 6 ? `${L("ป.", "P.")}${g}` : `${L("ม.", "M.")}${g - 6}`);
const SUBJECT_TH = { math: "คณิตศาสตร์", science: "วิทยาศาสตร์", thai: "ภาษาไทย", english: "ภาษาอังกฤษ" };
const SUBJECT_EN = { math: "Maths", science: "Science", thai: "Thai", english: "English" };
const subject = (k) => (EN() ? SUBJECT_EN : SUBJECT_TH)[k] || k || "";
const langSwitch = () => `
  <button class="lang" data-act="lang" aria-label="${L("เปลี่ยนภาษา (Language)", "Change language (ภาษา)")}">
    <span${EN() ? "" : ' class="on"'}>ไทย</span><span${EN() ? ' class="on"' : ""}>EN</span></button>`;
const MOODS = ["idle", "listening", "thinking", "happy", "encouraging", "celebrate"]; // unknown -> idle (D11)
const ele = (mood, w = 84, cls = "") =>
  `<svg class="ele ${cls}" width="${w}" height="${Math.round(w * 112 / 120)}" aria-hidden="true"><use href="#ele-${MOODS.includes(mood) ? mood : "idle"}"/></svg>`;
// D8: the home-language copy (answer_home, feedback_home, ...) under the Thai, with a small label.
// Shown in EN mode too (the child's home language, not the phone holder's), unless it would just
// repeat the English already on screen. Audio stays Thai.
const HOME_LABEL = { ms: "Melayu", my: "မြန်မာ", en: "English" };
const HOME_TAG = { ms: "ms", my: "my", en: "en" };
function homeCopy(text, homeLang, shown) {
  if (!text || !HOME_LABEL[homeLang] || text === shown) return "";
  return `<div class="home-copy" lang="${HOME_TAG[homeLang]}"><small>${HOME_LABEL[homeLang]}</small>${esc(text)}</div>`;
}
const icon = (id, size = 16) => `<svg width="${size}" height="${size}" aria-hidden="true"><use href="#${id}"/></svg>`;
const avatar = (s, size) => window.KCAvatars.svg(s.avatar, size, s.name);
const student = (id) => (state.students || []).find((s) => s.id === id);
const enc = encodeURIComponent;
const kidHash = (sid) => `#/s/${enc(sid)}`;
const lessonHash = (sid, lid) => `${kidHash(sid)}/l/${enc(lid)}`;
const askHash = (sid) => `${kidHash(sid)}/ask`; // D7 "ask anything": no lesson
const chatHash = (sid, lid) => (lid ? lessonHash(sid, lid) : askHash(sid));
const key = (sid, lid) => `${sid}:${lid}`; // per child, so a shared phone doesn't show A's chat to B

class ApiError extends Error { constructor(th, en, code) { super(th); this.en = en || th; this.code = code || null; } }
// Readable Thai for every way a request can fail.
function thaiError(e) {
  if (e instanceof ApiError) return L(e.message, e.en);
  if (e && e.name === "AbortError") return L("ครูช้างใช้เวลานานเกินไป ลองใหม่อีกครั้งนะ", "Khru Chang took too long. Please try again.");
  return L("ติดต่อกล่องครูช้างไม่ได้ ตรวจดูว่าต่อ WiFi KhruChang อยู่ แล้วลองใหม่นะ",
    "Can't reach the Khru Chang box. Check you're on the KhruChang WiFi, then try again.");
}

async function api(path, opts = {}) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  try {
    const r = await fetch(path, { ...opts, signal: ctrl.signal });
    let body = null;
    try { body = await r.json(); } catch (e) {
      if (e && e.name === "AbortError") throw e; // body-phase timeout -> timeout message
    }
    if (!r.ok) {
      const d = body && body.detail;
      if (d && d.message_th) throw new ApiError(d.message_th, d.message_en, d.code);
      throw r.status === 404 ? new ApiError("ไม่พบข้อมูลนี้", "Not found.")
        : new ApiError("กล่องครูช้างมีปัญหา ลองใหม่อีกครั้งนะ", "The Khru Chang box had a problem. Please try again.");
    }
    if (body == null) throw new ApiError("กล่องครูช้างตอบกลับมาไม่ครบ ลองใหม่อีกครั้งนะ", "The reply was cut off. Please try again.");
    return body;
  } finally {
    clearTimeout(timer);
  }
}

// ---------- audio (copied from frontend/dev) ----------
// Phones block audio.play() unless it follows a tap. Unlock one <audio> element on the first
// tap, then reuse it for every answer.
const player = new Audio();
let unlocked = false;
let playingUrl = null;
let freshUrl = null; // newest audio, not played yet: its ▶ pulses once to say "tap me"
document.addEventListener("click", () => {
  if (unlocked) return;
  player.src = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=";
  // Only count it unlocked once the silent play succeeds; otherwise retry on the next tap.
  player.play().then(() => { unlocked = true; }, () => {});
}, { once: false });
const MIN_PLAYING_MS = 1000; // short clips still show the playing/wave state long enough to notice
let playStarted = 0, stopTimer = null, playErrUrl = null, errTimer = null;
function say(url) {
  if (!url) return;
  if (url === freshUrl) freshUrl = null;
  clearTimeout(stopTimer);
  playingUrl = url; playStarted = Date.now(); playErrUrl = null;
  player.src = url;
  player.play().catch(() => {
    if (playingUrl !== url) return;
    playingUrl = null; playErrUrl = url; markPlaying();
    clearTimeout(errTimer);
    errTimer = setTimeout(() => { playErrUrl = null; markPlaying(); }, 3000);
  });
  markPlaying();
}
function toggle(url) {
  if (playingUrl === url && !player.paused) { player.pause(); playingUrl = null; markPlaying(); }
  else say(url);
}
player.addEventListener("ended", () => {
  const url = playingUrl;
  stopTimer = setTimeout(() => { if (playingUrl === url) { playingUrl = null; markPlaying(); } },
    Math.max(0, MIN_PLAYING_MS - (Date.now() - playStarted)));
});
function markPlaying() {
  document.querySelectorAll(".play-row").forEach((row) => {
    const on = row.dataset.url === playingUrl;
    row.classList.toggle("playing", on);
    const b = row.querySelector(".play");
    if (row.dataset.url !== freshUrl) b.classList.remove("fresh");
    b.innerHTML = icon(on ? "pause" : "play", 22);
    b.setAttribute("aria-label", on ? L("หยุดเสียง", "Stop") : L("ฟังครูช้างพูด", "Listen to Khru Chang"));
    const hint = row.querySelector("small"), err = row.dataset.url === playErrUrl;
    hint.textContent = err ? L("ฟังไม่ได้ ลองอีกครั้งนะ", "Couldn't play. Tap again.") : L("กดฟัง", "Tap to listen");
    hint.classList.toggle("play-err", err);
  });
}
const WAVE = [10, 18, 12, 24, 16, 22, 9, 20, 14, 8];
const playRow = (url) => !url ? "" : `
  <div class="play-row" data-url="${esc(url)}">
    <button class="play${url === freshUrl ? " fresh" : ""}" data-play="${esc(url)}" aria-label="${L("ฟังครูช้างพูด", "Listen to Khru Chang")}">${icon("play", 22)}</button>
    <span class="wave" aria-hidden="true">${WAVE.map((h) => `<i style="--h:${h}px"></i>`).join("")}</span>
    <small>${L("กดฟัง", "Tap to listen")}</small>
  </div>`;

// ---------- photo resize (copied from frontend/dev) ----------
// Resize to ≤1280 px, JPEG ~0.85, before upload (API.md: POST /api/worksheet).
async function resizePhoto(file, maxSide = 1280) {
  const img = await createImageBitmap(file, { imageOrientation: "from-image" });
  const scale = Math.min(1, maxSide / Math.max(img.width, img.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(img.width * scale);
  canvas.height = Math.round(img.height * scale);
  canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
  return new Promise((res) => canvas.toBlob(res, "image/jpeg", 0.85));
}

// ---------- router ----------
const go = (hash) => { if (location.hash !== hash) location.hash = hash; else route(); };
window.addEventListener("hashchange", route);

async function route() {
  stopReplyPoll(); // renderLesson restarts it
  const parts = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  try {
    if (!state.students) state.students = await api("/api/students");
  } catch (e) {
    return renderFatal(thaiError(e));
  }
  if (parts[0] !== "s" || !student(parts[1])) return renderPicker();
  const s = student(parts[1]);
  if (parts[2] === "ask") return renderAsk(s);
  if (parts[2] !== "l" || !parts[3]) return renderLessons(s);
  if (parts[4] === "result") {
    if (state.result && state.result.key === key(s.id, parts[3])) return renderResult(s, parts[3]);
    return go(lessonHash(s.id, parts[3]));
  }
  if (parts[4] === "answer") return renderAnswer(s, parts[3]);
  if (parts[4] === "practice") {
    if (state.practice && state.practice.key === key(s.id, parts[3])) return renderPractice(s, parts[3]);
    return go(lessonHash(s.id, parts[3]));
  }
  return renderLesson(s, parts[3]);
}

let shownHash = null;
function show(html) {
  // Animate only when the screen changes, not when the same screen re-renders.
  const still = shownHash === location.hash;
  shownHash = location.hash;
  app.innerHTML = `<div class="screen${still ? " still" : ""}">${html}</div>`;
  fitDock();
  markPlaying();
}
// The dock is position:fixed; give the screen room for it (its height already includes the safe area).
function fitDock() {
  const screen = app.firstElementChild, dock = screen && screen.querySelector(".dock");
  if (!screen) return;
  screen.classList.toggle("has-dock", !!dock);
  if (dock) screen.style.setProperty("--dock-h", dock.offsetHeight + "px");
}
window.addEventListener("resize", fitDock);

function renderFatal(msg) {
  show(`<div class="center">${ele("encouraging", 120)}
    <h1>${L("ยังติดต่อครูช้างไม่ได้", "Can't reach Khru Chang yet")}</h1><p>${esc(msg)}</p>
    <button class="bigbtn go" data-act="retry">${L("ลองใหม่", "Try again")}</button></div>`);
}

const topbar = (s, backHash, sub) => `
  <div class="topbar">
    <a class="back" href="${backHash}" aria-label="${L("ย้อนกลับ", "Back")}">${icon("back")}</a>
    <span class="mini-av">${avatar(s, 40)}</span>
    <div class="who">${esc(nameOf(s))}<small>${esc(sub)}</small></div>
    ${langSwitch()}
    <button class="switch" data-act="switch">${L("เปลี่ยนคน", "Switch")}</button>
  </div>`;

// ---------- 1. who are you? ----------
function renderPicker() {
  const all = state.students;
  const grades = [...new Set(all.map((s) => s.grade))].sort((a, b) => a - b);
  const list = (state.grade ? all.filter((s) => s.grade === state.grade) : [...all])
    .sort((a, b) => a.grade - b.grade || nameOf(a).localeCompare(nameOf(b), lang));
  const picked = student(state.picked);
  const tabs = app.querySelector(".grade-tabs"), tabsX = tabs ? tabs.scrollLeft : 0;
  const older = (picked ? picked.grade : state.grade) >= 7; // ม.1–ม.3: "หนู" reads as for little kids
  show(`
    <div class="hello">${ele(picked ? "happy" : "idle", 88)}<h1>${EN() ? "Hello!<br>What's your name?" : older ? "สวัสดี!<br>เธอชื่ออะไร?" : "สวัสดีจ้ะ!<br>หนูชื่ออะไรเอ่ย?"}</h1>${langSwitch()}</div>
    <div class="grade-tabs" role="group" aria-label="${L("เลือกชั้น", "Choose a class")}">
      <button class="tab" data-grade="0" aria-pressed="${!state.grade}">${L("ทุกชั้น", "All")}</button>
      ${grades.map((g) => `<button class="tab" data-grade="${g}" aria-pressed="${state.grade === g}">${gradeLabel(g)}</button>`).join("")}
    </div>
    <div class="kids">
      ${list.map((s) => `
        <button class="kid" data-pick="${esc(s.id)}" aria-pressed="${state.picked === s.id}">
          <span class="av">${avatar(s, 64)}</span>
          <b>${esc(nameOf(s))}</b><small>${esc(EN() ? s.name : s.name_en)} · ${gradeLabel(s.grade)}</small>
        </button>`).join("")}
    </div>
    <div class="dock">
      <button class="bigbtn go" data-act="start" ${picked ? "" : "disabled"}>
        ${picked ? L(`ฉันคือ ${esc(picked.name)} · ไปเรียนกัน`, `I'm ${esc(nameOf(picked))}. Let's learn`)
          : EN() ? "Tap your name first" : older ? "แตะชื่อของเธอก่อนนะ" : "แตะชื่อของหนูก่อนนะ"}
      </button>
      <div class="foot-note">${L("ไม่ต้องใช้อินเทอร์เน็ต", "Works without the internet")}</div>
    </div>`);
  // Keep the chip row where it was, and the active chip in view (re-render resets scrollLeft).
  const row = app.querySelector(".grade-tabs"), on = row && row.querySelector('[aria-pressed="true"]');
  if (row) {
    row.scrollLeft = tabsX;
    const r = row.getBoundingClientRect(), c = on && on.getBoundingClientRect();
    if (c && (c.left < r.left || c.right > r.right)) row.scrollLeft += c.left - r.left - (r.width - c.width) / 2;
  }
}

// ---------- 2. lessons for the grade ----------
async function renderLessons(s) {
  const here = location.hash;
  const head = topbar(s, "#/", gradeLabel(s.grade));
  let lessons = state.lessons[s.grade];
  if (!lessons) {
    show(`${head}<div class="center">${ele("thinking", 100, "bob")}<p>${L("กำลังเปิดบทเรียน…", "Opening the lesson…")}</p></div>`);
    try {
      lessons = state.lessons[s.grade] = await api(`/api/lessons?grade=${s.grade}`);
    } catch (e) {
      if (location.hash !== here) return;
      return show(`${head}<div class="error-card">${esc(thaiError(e))}<button class="ghost" data-act="retry">${L("ลองใหม่", "Try again")}</button></div>`);
    }
  }
  if (location.hash !== here) return;
  if (!lessons.length) {
    return show(`${head}<div class="center">${ele("encouraging", 120)}
      <h1>${L(`ยังไม่มีบทเรียนของ ${gradeLabel(s.grade)}`, `No lessons for ${gradeLabel(s.grade)} yet`)}</h1><p>${L("ลองถามครูนะ", "Ask your teacher.")}</p></div>`);
  }
  show(`${head}
    <div class="hello">${ele("happy", 72)}<h1 class="h2">${L("วันนี้เรียน<br>อะไรดีจ๊ะ", "What shall we<br>learn today?")}</h1></div>
    <div class="lessons">
      ${lessons.map((l) => `
        <a class="lesson-card" href="${esc(lessonHash(s.id, l.id))}">
          <h3>${esc(tx(l, "title"))}</h3>
          <span class="meta"><span class="tag ${esc(l.subject)}">${esc(subject(l.subject))}</span>${l.has_worksheet
            ? `<span class="badge">${icon("camera", 18)}${L("มีใบงาน", "Worksheet")}</span>` : ""}</span>
        </a>`).join("")}
    </div>
    <a class="ask-any" href="${esc(askHash(s.id))}">${icon("book", 22)}<span><b>${L("ถามอะไรก็ได้", "Ask anything")}</b>
      <small>${L("ไม่ต้องอยู่ในบทเรียน", "Not just about a lesson")}</small></span></a>`);
}

// ---------- 2b. ask anything (D7): /api/ask with lesson_id null ----------
const ASK_ANY_CHIPS = [
  { th: "ไดโนเสาร์กินอะไร", en: "What did dinosaurs eat?" },
  { th: "ทำไมท้องฟ้าเป็นสีฟ้า", en: "Why is the sky blue?" },
];
function renderAsk(s) {
  const chat = state.chat[key(s.id, null)] || (state.chat[key(s.id, null)] = []);
  const asked = new Set(chat.map((c) => c.q));
  const busy = chat.some((c) => c.pending);
  show(`
    ${topbar(s, esc(kidHash(s.id)), gradeLabel(s.grade))}
    <h2 class="ask-h">${ele("idle", 44)}${L("ถามอะไรก็ได้", "Ask anything")}</h2>
    <p class="muted">${L("ครูช้างหาคำตอบจากบทเรียนและสารานุกรมในกล่อง", "Khru Chang looks in the lessons and the encyclopedia in the box.")}</p>
    <div class="chips">
      ${ASK_ANY_CHIPS.map((q) => `<button class="chip ${asked.has(q.th) ? "used" : ""}" data-ask="${esc(q.th)}" data-ask-en="${esc(q.en)}" ${busy ? "disabled" : ""}>${esc(EN() ? q.en : q.th)}</button>`).join("")}
    </div>
    <div class="chat">${chat.map(chatTurn).join("")}</div>
    ${askBar(s, busy)}`);
  startReplyPoll(s.id, null);
}
const askBar = (s, busy) => `
    <form class="askbar" data-form="ask">
      <input name="q" maxlength="300" autocomplete="off" enterkeyhint="send" placeholder="${EN() ? "Type your question…" : s.grade >= 7 ? "พิมพ์คำถาม…" : "พิมพ์คำถามของหนู…"}" aria-label="${L("พิมพ์คำถาม", "Type a question")}">
      <button type="submit" aria-label="${L("ส่งคำถาม", "Send question")}" ${busy ? "disabled" : ""}>${icon("send", 24)}</button>
    </form>`;

// ---------- 3. lesson: read, ask, photo ----------
async function renderLesson(s, id) {
  const here = location.hash;
  const back = esc(kidHash(s.id));
  let l = state.lesson[id]; // lesson content is the same for every child

  if (!l) {
    show(`${topbar(s, back, gradeLabel(s.grade))}<div class="center">${ele("thinking", 100, "bob")}<p>${L("กำลังเปิดบทเรียน…", "Opening the lesson…")}</p></div>`);
    try {
      l = state.lesson[id] = await api(`/api/lessons/${enc(id)}`);
    } catch (e) {
      if (location.hash !== here) return;
      return show(`${topbar(s, back, gradeLabel(s.grade))}<div class="error-card">${esc(thaiError(e))}<button class="ghost" data-act="retry">${L("ลองใหม่", "Try again")}</button></div>`);
    }
  }
  if (location.hash !== here) return;
  const chat = state.chat[key(s.id, id)] || (state.chat[key(s.id, id)] = []);
  const asked = new Set(chat.map((c) => c.q));
  const text = tx(l, "text");
  const busy = chat.some((c) => c.pending);
  const long = text.length > (EN() ? 420 : 220);
  show(`
    ${topbar(s, back, `${gradeLabel(l.grade)} · ${subject(l.subject)}`)}
    <article class="lesson ${long ? "clamped" : ""}">
      <h1>${esc(tx(l, "title"))}</h1>
      <p>${esc(text)}</p>
      ${long ? `<button class="more" data-act="more">${L("อ่านต่อ", "Read more")}</button>` : ""}
    </article>
    <h2 class="ask-h">${ele("idle", 44)}${L("ถามครูช้างได้เลย", "Ask Khru Chang")}</h2>
    <div class="chips">
      ${l.suggested_questions.map((q) => `<button class="chip ${asked.has(q.th) ? "used" : ""}" data-ask="${esc(q.th)}" data-ask-en="${esc(q.en || "")}" ${busy ? "disabled" : ""}>${esc(EN() && q.en ? q.en : q.th)}</button>`).join("")}
    </div>
    <div class="chat">${chat.map(chatTurn).join("")}</div>
    ${askBar(s, busy)}
    ${l.worksheet ? `<div class="dock">${isChoiceSheet(l)
      ? `<button class="bigbtn" data-act="answer">${L("ตอบใบงาน", "Answer the worksheet")}</button>`
      : `<button class="bigbtn" data-act="photo">${icon("camera", 28)} ${L("ถ่ายรูปใบงาน", "Photo of my worksheet")}</button>`}
    </div>` : ""}`);
  startReplyPoll(s.id, id);
}

function chatTurn(c) {
  const q = `<div class="q">${esc(EN() && c.qEn ? c.qEn : c.q)}</div>`;
  if (c.pending) return q + `<div class="a">${ele("thinking", 56, "bob")}<div class="bub">${L("ครูช้างกำลังคิด", "Khru Chang is thinking")}<span class="thinking-dots"><i></i><i></i><i></i></span></div></div>`;
  if (c.err) return q + `<div class="a">${ele("encouraging", 56)}<div class="bub err">${esc(c.err)}</div></div>`;
  const r = c.r;
  // D7: only source "none" (or an older box that sends no source) means "ask your teacher".
  // An encyclopedia answer is also in_scope:false, but it is a real answer: show it normally.
  const wiki = r.source === "encyclopedia";
  const out = !r.in_scope && !wiki;
  const shown = tx(r, "answer");
  const chip = wiki ? `<span class="src-chip">${icon("book", 16)}${esc(L("จากสารานุกรม", "From the encyclopedia"))}${r.source_title ? `: ${esc(r.source_title)}` : ""}</span>` : "";
  return q + `<div class="a">${ele(r.mood || (out ? "encouraging" : "happy"), 56)}
    <div class="bub ${out ? "ask-teacher" : ""}">${out ? `<b>${L("ถามครูนะ", "Ask your teacher")}</b>` : ""}${chip}${esc(shown)}${homeCopy(r.answer_home, r.home_lang, shown)}${wiki ? `<span class="src-note">${L("ถ้าไม่แน่ใจ ถามครูได้นะ", "Not sure? Ask your teacher.")}</span>` : ""}${playRow(r.audio_url)}</div></div>`
    + (out ? `<div class="teacher-slot" data-qid="${esc(r.id)}">${teacherBubble(r.id, false)}</div>` : "");
}

// ---------- teacher replies (D5) ----------
// While a lesson is open, poll GET /api/replies every 4 s and drop the teacher's answer under the
// child's original question. No autoplay (Patrick): ▶ only. New replies pulse gently.
const REPLY_POLL_MS = 4000;
let replyPoll = null; // {sid, lid, timer}
function teacherBubble(qid, fresh) {
  const { s } = current();
  const rep = s && (state.replies[s.id] || {})[qid];
  if (!rep) return "";
  return `<div class="a teacher${fresh ? " fresh" : ""}"><span class="teacher-av" aria-hidden="true">${L("ครู", "T")}</span>
    <div class="bub teacher-bub"><b>${L("ครูตอบแล้ว", "Your teacher replied")}</b>${esc(tx(rep, "answer"))}${playRow(rep.audio_url)}</div></div>`;
}
function startReplyPoll(sid, lid) {
  if (replyPoll && replyPoll.sid === sid && replyPoll.lid === lid) return;
  stopReplyPoll();
  replyPoll = { sid, lid, timer: null };
  pollReplies(replyPoll);
}
function stopReplyPoll() {
  if (replyPoll) clearTimeout(replyPoll.timer);
  replyPoll = null;
}
async function pollReplies(p) {
  if (replyPoll !== p) return;
  if (location.hash !== chatHash(p.sid, p.lid)) return stopReplyPoll(); // child left the lesson
  if (!document.hidden) {
    try {
      const r = await fetch(`/api/replies?student_id=${enc(p.sid)}`, { cache: "no-store", signal: AbortSignal.timeout(5000) });
      if (r.ok) gotReplies(p.sid, await r.json());
    } catch { /* offline or timed out: try again next tick */ }
  }
  if (replyPoll === p) p.timer = setTimeout(() => pollReplies(p), REPLY_POLL_MS);
}
function gotReplies(sid, list) {
  const mine = state.replies[sid] || (state.replies[sid] = {});
  for (const rep of Array.isArray(list) ? list : []) {
    if (!rep || !rep.question_id || (mine[rep.question_id] && mine[rep.question_id].time === rep.time)) continue;
    mine[rep.question_id] = rep;
    const slot = app.querySelector(`.teacher-slot[data-qid="${CSS.escape(rep.question_id)}"]`);
    if (!slot) continue; // asked on another lesson: shown when the child goes back there
    slot.innerHTML = teacherBubble(rep.question_id, true);
    markPlaying();
    if (document.activeElement?.name !== "q") slot.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
}

async function ask(s, lessonId, question, questionEn) {
  question = question.trim();
  if (!question) return;
  lessonId = lessonId || null; // D7: null = ask anything
  const chat = state.chat[key(s.id, lessonId)];
  const rerender = () => (lessonId ? renderLesson(s, lessonId) : renderAsk(s));
  const turn = { q: question, qEn: questionEn || null, pending: true };
  chat.push(turn);
  freshUrl = null;
  rerender();
  scrollToEnd();
  try {
    turn.r = await api("/api/ask", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ student_id: s.id, lesson_id: lessonId, question }),
    });
  } catch (e) {
    turn.err = thaiError(e);
  }
  turn.pending = false;
  if (turn.r) freshUrl = turn.r.audio_url; // no autoplay (Patrick): the child taps ▶, which pulses once
  if (location.hash === chatHash(s.id, lessonId)) {
    rerender();
    scrollToEnd();
  }
}
const scrollToEnd = () => {
  const last = app.querySelector(".chat > :last-child");
  if (last) last.scrollIntoView({ behavior: "smooth", block: "center" });
};

// ---------- 4. worksheet ----------
async function submitWorksheet(s, lessonId, file) {
  if (state.result && state.result.pending) return; // one photo at a time
  const photoUrl = URL.createObjectURL(file);
  if (state.result && state.result.photoUrl) URL.revokeObjectURL(state.result.photoUrl);
  const res = state.result = { key: key(s.id, lessonId), lessonId, photoUrl, pending: true };
  const resultHash = `${lessonHash(s.id, lessonId)}/result`;
  go(resultHash);
  try {
    let blob;
    try { blob = (await resizePhoto(file)) || file; } catch { blob = file; } // undecodable: let the box judge it
    const fd = new FormData();
    fd.append("student_id", s.id);
    fd.append("lesson_id", lessonId);
    fd.append("photo", blob, "worksheet.jpg");
    res.data = await api("/api/worksheet", { method: "POST", body: fd });
  } catch (e) {
    res.err = thaiError(e);
  }
  res.pending = false;
  if (res.data) freshUrl = res.data.audio_url;
  if (state.result !== res || location.hash !== resultHash) return; // stale: child left
  renderResult(s, lessonId);
  const d = res.data;
  if (d && d.status !== "unclear" && d.total > 0 && d.score === d.total) celebrate(L(`ได้ ${d.score} เต็ม ${d.total}`, `${d.score} out of ${d.total}`));
}

// ---------- 4b. multiple choice: tap to answer (D14) ----------
// Photo reading of coloured-in circles was no better than chance (API.md D14), so multiple-choice
// sheets are answered by tapping; code marks the taps exactly as it marks a photo.
const isChoiceSheet = (l) => !!(l && l.worksheet && l.worksheet.items.length && l.worksheet.items.every((i) => i.type === "choice"));
const answerHash = (sid, lid) => `${lessonHash(sid, lid)}/answer`;

function renderAnswer(s, lessonId) {
  const l = state.lesson[lessonId];
  if (!isChoiceSheet(l)) return go(lessonHash(s.id, lessonId));
  const k = key(s.id, lessonId);
  if (!state.picks || state.picks.key !== k) state.picks = { key: k, answers: {} };
  const a = state.picks.answers, items = l.worksheet.items;
  const done = items.filter((i) => a[i.n]).length;
  show(`${topbar(s, esc(lessonHash(s.id, lessonId)), tx(l.worksheet, "title"))}
    <div class="items">${items.map((it) => `<div class="item choice"><div class="row"><span class="n">${it.n}</span>
      <span class="qt">${esc(EN() && it.question_en ? it.question_en : it.question)}</span></div>
      <div class="opts">${(it.options || []).map((o) => `<button class="chip ${a[it.n] === o.key ? "picked" : ""}" data-n="${it.n}" data-key="${esc(o.key)}" aria-pressed="${a[it.n] === o.key}">${esc(o.key)}) ${esc(EN() && o.en ? o.en : o.th)}</button>`).join("")}</div></div>`).join("")}
    </div>
    <div class="dock"><button class="bigbtn go" data-act="send-answers" ${done ? "" : "disabled"}>${L(`ส่งคำตอบ (${done}/${items.length})`, `Send my answers (${done}/${items.length})`)}</button></div>`);
}

async function submitAnswers(s, lessonId) {
  if (state.result && state.result.pending) return;
  const answers = { ...(state.picks && state.picks.answers) };
  const res = state.result = { key: key(s.id, lessonId), lessonId, pending: true, tapped: true };
  const resultHash = `${lessonHash(s.id, lessonId)}/result`;
  go(resultHash);
  try {
    res.data = await api("/api/worksheet/answers", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ student_id: s.id, lesson_id: lessonId, answers }) });
  } catch (e) {
    res.err = thaiError(e);
  }
  res.pending = false;
  if (res.data) freshUrl = res.data.audio_url;
  if (state.result !== res || location.hash !== resultHash) return;
  renderResult(s, lessonId);
  const d = res.data;
  if (d && d.total > 0 && d.score === d.total) celebrate(L(`ได้ ${d.score} เต็ม ${d.total}`, `${d.score} out of ${d.total}`));
}

// Pop-up-book celebration over the result (popup.js). Shown once, when the result arrives,
// never on a re-render; any tap returns to the result underneath. No sound.
function celebrate(sub, title) {
  KCPopup.show({ title: title || L("เก่งมาก!", "Brilliant!"), sub, cta: L("ต่อไป", "Continue") });
}

function renderResult(s, lessonId) {
  const res = state.result;
  const l = state.lesson[lessonId];
  const ws = l && l.worksheet;
  const head = topbar(s, esc(lessonHash(s.id, lessonId)), ws ? tx(ws, "title") : L("ใบงาน", "Worksheet"));
  if (res.pending) {
    return show(`${head}<div class="center">
      ${res.photoUrl ? `<img class="snap" src="${res.photoUrl}" alt="${L("รูปใบงานที่ถ่าย", "Your worksheet photo")}">` : ""}
      ${ele("thinking", 110, "bob")}
      <h1>${L("ครูช้างกำลังตรวจใบงาน", "Khru Chang is marking it")}<span class="thinking-dots"><i></i><i></i><i></i></span></h1>
      <p>${L("รอแป๊บนึงนะ", "Just a moment.")}</p></div>`);
  }
  if (res.err) {
    return show(`${head}<div class="center">${ele("encouraging", 110)}
      <h1>${L("ตรวจไม่สำเร็จ", "Couldn't mark it")}</h1><p>${esc(res.err)}</p></div>
      <div class="dock">${res.tapped ? `<button class="bigbtn" data-act="send-answers">${L("ส่งคำตอบอีกครั้ง", "Send the answers again")}</button>`
        : `<button class="bigbtn" data-act="photo">${icon("camera", 28)} ${L("ลองส่งรูปอีกครั้ง", "Send the photo again")}</button>`}</div>`);
  }
  const d = res.data;
  if (d.status === "unclear") {
    return show(`${head}<div class="center">
      <img class="snap" src="${res.photoUrl}" alt="${L("รูปใบงานที่ถ่าย", "Your worksheet photo")}">
      ${ele("encouraging", 110)}
      <h1>${L("ครูช้างมองไม่ค่อยเห็นจ้ะ", "Khru Chang can't quite see it")}</h1>
      <p>${esc(tx(d, "feedback"))}</p>${playRow(d.audio_url)}</div>
      <div class="dock"><button class="bigbtn" data-act="photo">${icon("camera", 28)} ${L("ถ่ายรูปใหม่", "Take a new photo")}</button></div>`);
  }
  const stars = Array.from({ length: d.total }, (_, i) =>
    `<svg width="22" height="22" fill="${i < d.score ? "var(--turmeric)" : "#fff8ea"}" aria-hidden="true"><use href="#star"/></svg>`).join("");
  const wrong = d.total - d.score;
  show(`${head}
    <section class="score" aria-label="${L(`คะแนน ${d.score} จาก ${d.total}`, `Score ${d.score} out of ${d.total}`)}">
      <div class="big">${d.score}<small>/${d.total}</small></div>
      <div><p>${L(`ถูก ${d.score} ข้อจาก ${d.total} ข้อ`, `${d.score} of ${d.total} right`)}</p>${wrong ? `<p class="muted">${L("ข้อที่ผิดมาดูด้วยกันนะ", "Let's look at the ones to fix.")}</p>` : ""}
      <div class="stars">${stars}</div></div>
    </section>
    <div class="items">
      ${d.items.map((it) => it.type === "choice" ? choiceItem(it, ws, d.home_lang) : mathItem(it, d.home_lang)).join("")}
    </div>
    <div class="cheer">${ele(d.mood || "encouraging", 86)}<div class="bub">${esc(tx(d, "feedback"))}${homeCopy(d.feedback_home, d.home_lang, tx(d, "feedback"))}${playRow(d.audio_url)}</div></div>
    <div class="dock">
      ${canPractise(l) ? `<button class="bigbtn go" data-act="practice">${L("ฝึกอีก 3 ข้อ", "Practise 3 more")}</button>` : ""}
      <div class="row-btns">
        <a class="ghost link" href="${esc(lessonHash(s.id, lessonId))}">${L("กลับไปบทเรียน", "Back to the lesson")}</a>
        <button class="ghost warm" data-act="${isChoiceSheet(l) ? "answer" : "photo"}">${isChoiceSheet(l) ? L("แก้คำตอบ", "Change my answers") : L("ส่งใบงานใหม่", "Send another")}</button>
      </div>
    </div>`);
}

// An arithmetic or equation item. An equation ("x + 5 = 12") already has its own "=", so the
// child's answer goes on its own line as "x = 8 → x = 7" instead of being glued on with another "=".
const isEquation = (q) => String(q).includes("=") && /x/i.test(q);
const xVal = (a) => String(a).replace(/^\s*x\s*=\s*/i, "");
function mathItem(it, hl, audio) {
  const eqn = isEquation(it.question);
  const val = (a) => esc(eqn ? `x = ${xVal(a)}` : a);
  const given = it.child_answer == null ? `<span class="blank">${L("(ว่าง)", "(blank)")}</span>`
    : it.correct ? val(it.child_answer) : `<span class="strike">${val(it.child_answer)}</span>`;
  const ans = it.correct ? given : `${given} → <span class="fix">${val(it.correct_answer)}</span>`;
  const line = eqn ? `${esc(it.question)}<span class="sol">${ans}</span>` : `${esc(it.question)} = ${ans}`;
  if (it.correct) return `
        <div class="item"><span class="n">${it.n}</span>
          <span class="eq">${line}</span>
          <span class="mark ok" aria-label="${L("ถูก", "Right")}">${icon("tick")}</span></div>`;
  return `
        <div class="item wrong"><div class="row"><span class="n">${it.n}</span>
          <span class="eq">${line}</span>
          <span class="mark no" aria-label="${L("ผิด", "Wrong")}">${icon("cross")}</span></div>
          ${explainBox(it, hl, audio)}</div>`;
}

// A wrong item's explanation, with its home-language copy (D8) and, for practice, its own ▶.
const explainBox = (it, hl, audio) => !tx(it, "explanation") ? ""
  : `<div class="explain">${esc(tx(it, "explanation"))}${homeCopy(it.explanation_home, hl, tx(it, "explanation"))}${audio ? playRow(audio) : ""}</div>`;

// A multiple-choice item (D6): the question, the option the child marked, the right one.
function choiceItem(it, ws, hl) {
  const src = ws && ws.items.find((i) => i.n === it.n);
  const opt = (k) => {
    const o = src && src.options && src.options.find((x) => x.key === k);
    return `${esc(k)})${o ? " " + esc(EN() && o.en ? o.en : o.th) : ""}`;
  };
  const picked = it.child_answer == null ? `<span class="blank">${L("(ยังไม่ได้เลือก)", "(nothing picked)")}</span>`
    : `<span class="${it.correct ? "" : "strike"}">${opt(it.child_answer)}</span>`;
  return `<div class="item choice ${it.correct ? "" : "wrong"}"><div class="row"><span class="n">${it.n}</span>
      <span class="qt">${esc(EN() && it.question_en ? it.question_en : it.question)}</span>
      <span class="mark ${it.correct ? "ok" : "no"}" aria-label="${it.correct ? L("ถูก", "Right") : L("ผิด", "Wrong")}">${icon(it.correct ? "tick" : "cross")}</span></div>
    <div class="pick">${L("หนูเลือก", "You picked")} ${picked}${it.correct ? "" : ` <span class="arrow">→</span> <span class="fix">${opt(it.correct_answer)}</span>`}</div>
    ${it.correct ? "" : explainBox(it, hl)}</div>`;
}

// ---------- 5. practise to mastery (D9) ----------
// Maths lessons only (the box answers 400 not_maths otherwise). One question at a time, typed.
const canPractise = (l) => !!(l && l.subject === "math" && l.worksheet && l.worksheet.items.some((i) => i.type !== "choice"));
const practiceHash = (sid, lid) => `${lessonHash(sid, lid)}/practice`;

async function startPractice(s, lessonId) {
  if (state.practice && state.practice.pending) return;
  const pr = state.practice = { key: key(s.id, lessonId), lessonId, pending: true, answers: [] };
  const here = practiceHash(s.id, lessonId);
  go(here);
  try {
    pr.data = await api("/api/practice", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ student_id: s.id, lesson_id: lessonId }),
    });
    freshUrl = pr.data.audio_url; // no autoplay: the ▶ pulses once
  } catch (e) {
    pr.err = thaiError(e); pr.errCode = e.code || null;
  }
  pr.pending = false;
  if (state.practice === pr && location.hash === here) renderPractice(s, lessonId);
}

async function answerPractice(s, lessonId, value) {
  const pr = state.practice;
  const next = pr && pr.data && pr.data.items.find((i) => !pr.answers.some((a) => a.n === i.n));
  if (!next || pr.sending) return;
  pr.sending = true; pr.sendErr = null; pr.sendCode = null; pr.draft = value;
  renderPractice(s, lessonId);
  try {
    const r = await api(`/api/practice/${enc(pr.data.id)}/answer`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ n: next.n, answer: value }),
    });
    pr.answers.push(r); pr.draft = "";
    if (r.mastered && !pr.masteredAt) pr.masteredAt = pr.justMastered = r.n;
    freshUrl = r.audio_url;
  } catch (e) {
    pr.sendErr = thaiError(e); pr.sendCode = e.code || null; // 404 practice_not_found / 400 bad_item: start again
  }
  pr.sending = false;
  if (state.practice === pr && location.hash === practiceHash(s.id, lessonId)) {
    renderPractice(s, lessonId);
    const q = app.querySelector(".pr-master, .pr-q, .pr-end");
    if (q) q.scrollIntoView({ behavior: "smooth", block: "center" });
    if (pr.justMastered) celebrate(L("ถูก 3 ข้อติดกัน", "3 in a row"), L("เก่งมาก! ผ่านแล้ว", "Brilliant! You've got it"));
  }
  pr.justMastered = null;
}

function renderPractice(s, lessonId) {
  const pr = state.practice;
  const l = state.lesson[lessonId];
  const back = esc(lessonHash(s.id, lessonId));
  const head = topbar(s, back, L("ฝึกอีกนิด", "Practice"));
  if (pr.pending) {
    return show(`${head}<div class="center">${ele("thinking", 110, "bob")}
      <h1>${L("ครูช้างกำลังเตรียมโจทย์", "Khru Chang is making questions")}<span class="thinking-dots"><i></i><i></i><i></i></span></h1></div>`);
  }
  if (pr.err) {
    const notMaths = pr.errCode === "not_maths";
    return show(`${head}<div class="center">${ele("encouraging", 110)}
      <h1>${notMaths ? L("บทนี้ยังไม่มีแบบฝึกเพิ่ม", "No extra practice for this lesson yet") : L("เริ่มฝึกไม่ได้", "Couldn't start practice")}</h1>
      <p>${esc(pr.err)}</p></div>
      <div class="dock row-btns"><a class="ghost link" href="${back}">${L("กลับไปบทเรียน", "Back to the lesson")}</a>
      ${notMaths ? "" : `<button class="ghost warm" data-act="practice-again">${L("ลองใหม่", "Try again")}</button>`}</div>`);
  }
  const d = pr.data, hl = s.home_lang;
  const last = pr.answers[pr.answers.length - 1];
  const streak = Math.min(last ? last.streak : 0, 3);
  const done = last ? last.done : false;
  const mastered = pr.answers.some((a) => a.mastered);
  const right = pr.answers.filter((a) => a.correct).length;
  const next = done ? null : d.items.find((i) => !pr.answers.some((a) => a.n === i.n));
  const intro = tx(d, "intro");
  const dots = [0, 1, 2].map((i) => `<i class="${i < streak ? "on" : ""}"></i>`).join("");
  const eqn = next && isEquation(next.question);
  const minus = next && (eqn || (l && l.grade >= 7) || /-|−/.test(next.question));
  let masterCard = "";
  if (mastered) {
    const a = pr.answers.find((x) => x.n === pr.masteredAt) || last;
    masterCard = `<div class="pr-master">${ele("celebrate", 112)}
      <div><h2>${L("เก่งมาก! ผ่านแล้ว", "Brilliant! You've got it")}</h2>
      <p>${L(`ถูก 3 ข้อติดกัน เรื่อง${esc(d.label_th)}`, `3 in a row: ${esc(d.label_en)}`)}</p>${a.mood === "celebrate" ? playRow(a.audio_url) : ""}</div></div>`;
  }
  show(`${head}
    <div class="cheer pr-intro">${ele(last ? (last.mood || "happy") : "listening", 72)}
      <div class="bub"><b class="pr-skill">${esc(tx(d, "label"))}</b>${esc(intro)}${homeCopy(d.intro_home, hl, intro)}${playRow(d.audio_url)}</div></div>
    <div class="streak" role="img" aria-label="${L(`ถูกติดกัน ${streak} ข้อ`, `${streak} right in a row`)}"><span class="dots">${dots}</span>
      <small>${L(`ถูกติดกัน ${streak}/3`, `${streak}/3 in a row`)}</small></div>
    <div class="items">${pr.answers.map((a) => `<div class="pr-done">${mathItem(a, hl, a.correct ? null : a.audio_url)}</div>`).join("")}</div>
    ${masterCard}
    ${next ? `<form class="pr-q" data-form="practice">
      <div class="pr-n">${L(`ข้อ ${next.n} จาก ${d.items.length}`, `Question ${next.n} of ${d.items.length}`)}</div>
      <div class="pr-expr">${esc(next.question)}</div>
      <div class="pr-in">${eqn ? `<span class="pr-x">x =</span>` : ""}${minus ? `<button type="button" class="pr-minus" data-act="minus" aria-label="${L("ใส่เครื่องหมายลบ", "Make it negative")}">−</button>` : ""}
        <input name="a" inputmode="numeric" autocomplete="off" enterkeyhint="done" maxlength="8" value="${esc(pr.draft || "")}"
          aria-label="${L("คำตอบ", "Your answer")}" ${pr.sending ? "disabled" : ""}>
        <button type="submit" aria-label="${L("ส่งคำตอบ", "Check my answer")}" ${pr.sending ? "disabled" : ""}>${pr.sending ? `<span class="thinking-dots"><i></i><i></i><i></i></span>` : icon("send", 24)}</button></div>
      ${pr.sendErr ? `<div class="error-card">${esc(pr.sendErr)}${pr.sendCode ? `<button type="button" class="ghost" data-act="practice-again">${L("เริ่มใหม่", "Start again")}</button>` : ""}</div>` : ""}
    </form>` : ""}
    ${done ? `<p class="pr-end">${L(`ฝึกครบแล้ว ถูก ${right} จาก ${d.items.length} ข้อ`, `All done: ${right} of ${d.items.length} right`)}</p>
    <div class="dock row-btns">
      <a class="ghost link" href="${back}">${L("กลับไปบทเรียน", "Back to the lesson")}</a>
      <button class="ghost warm" data-act="practice-again">${L("ฝึกอีกครั้ง", "Practise again")}</button>
    </div>` : ""}`);
}

// ---------- events ----------
const current = () => {
  const p = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  return { s: student(p[1]), lessonId: p[3] };
};

app.addEventListener("click", (ev) => {
  const t = ev.target.closest("button");
  if (!t) return;
  const { s, lessonId } = current();
  if (t.dataset.grade !== undefined) { state.grade = +t.dataset.grade; renderPicker(); }
  else if (t.dataset.pick) { state.picked = t.dataset.pick; renderPicker(); }
  else if (t.dataset.play) toggle(t.dataset.play);
  else if (t.dataset.ask) ask(s, lessonId, t.dataset.ask, t.dataset.askEn);
  else if (t.dataset.act === "start") go(kidHash(state.picked));
  else if (t.dataset.act === "switch") { state.picked = null; player.pause(); playingUrl = null; go("#/"); }
  else if (t.dataset.act === "retry") route();
  else if (t.dataset.act === "lang") {
    lang = EN() ? "th" : "en";
    document.documentElement.lang = lang;
    try { localStorage.setItem(LANG_KEY, lang); } catch { /* not remembered: fine */ }
    route();
  }
  else if (t.dataset.key && t.dataset.n) {
    if (state.picks) state.picks.answers[t.dataset.n] = t.dataset.key;
    renderAnswer(s, lessonId);
  }
  else if (t.dataset.act === "answer") go(answerHash(s.id, lessonId));
  else if (t.dataset.act === "send-answers") submitAnswers(s, lessonId);
  else if (t.dataset.act === "photo") { photoInput.value = ""; photoInput.click(); }
  else if (t.dataset.act === "practice" || t.dataset.act === "practice-again") { KCPopup.askMotion(); startPractice(s, lessonId); }
  else if (t.dataset.act === "minus") {
    const inp = t.parentElement.querySelector("input");
    inp.value = inp.value.startsWith("-") ? inp.value.slice(1) : "-" + inp.value;
    inp.focus();
  }
  else if (t.dataset.act === "more") { t.closest(".lesson").classList.remove("clamped"); t.remove(); }
});

app.addEventListener("submit", (ev) => {
  ev.preventDefault();
  const { s, lessonId } = current();
  if (ev.target.dataset.form === "practice") {
    // Digits and a leading minus; "x = 4" is fine too (the box accepts "4" or "x = 4").
    const v = ev.target.elements.a.value.trim().replace(/−/g, "-").replace(/^x\s*=\s*/i, "").replace(/\s+/g, "");
    // iOS asks for tilt permission only inside a tap: piggyback on the answer tap (once a page).
    if (/^-?\d+$/.test(v)) { KCPopup.askMotion(); answerPractice(s, lessonId, v); }
    else ev.target.elements.a.focus();
    return;
  }
  const input = ev.target.elements.q;
  const chat = state.chat[key(s.id, lessonId || null)];
  if (input.value.trim() && chat && !chat.some((c) => c.pending)) ask(s, lessonId, input.value);
});

// Elephant listens while the child types.
app.addEventListener("focusin", (ev) => { if (ev.target.name === "q") setTopMood("listening"); });
app.addEventListener("focusout", (ev) => { if (ev.target.name === "q") setTopMood(null); });
function setTopMood(mood) {
  const use = app.querySelector(".ask-h use");
  if (use) use.setAttribute("href", `#ele-${mood || "idle"}`);
}

photoInput.addEventListener("change", () => {
  const file = photoInput.files[0];
  const { s, lessonId } = current();
  if (file && s && lessonId) submitWorksheet(s, lessonId, file);
});

// Shared phones: never remember the child. Every page open starts at the picker (Patrick).
if (location.hash && location.hash !== "#/") history.replaceState(null, "", "#/");
route();

// DEV (temporary): ?celebrate=1 shows the pop-up on load, only against the mock box (the mock
// always gets Q1 wrong, so 5/5 can't happen there). A real box ignores it.
if (/[?&]celebrate=1(&|$)/.test(location.search)) {
  api("/api/health").then((h) => { if (h.mock) celebrate(L("ได้ 5 เต็ม 5", "5 out of 5")); }, () => {});
}
