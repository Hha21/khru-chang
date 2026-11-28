// Khru Chang kids' app. Plain JS, no build step. Contract: API.md (relative URLs only).
// Routes (hash, so the phone's back button works):
//   #/                     who are you?
//   #/s/{student}          lessons for the student's grade
//   #/s/{student}/l/{id}   lesson: read, ask, take a worksheet photo
//   #/s/{student}/l/{id}/result   worksheet result (in memory only)
//   #/s/{student}/l/{id}/practice practise 3 more (D9, in memory only)
//   #/s/{student}/ask      ask anything, no lesson (D7)
//   #/s/{student}/l/{id}/answer   answer the worksheet in the app (D14: tap choices, or type maths)
//   #/s/{student}/code     elephant coding game: levels (D13)
//   #/s/{student}/code/{p} one coding puzzle (D13)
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
  answers: {},          // D14: "student:lesson" -> {n: "ข" | "42"} picked or typed in the app
  code: { puzzles: null, prog: {}, run: {} }, // D13: puzzles; "student:puzzle" -> program / last run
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
  if (parts[2] === "code") return parts[3] ? renderPuzzle(s, parts[3]) : renderLevels(s);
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
      <small>${L("ไม่ต้องอยู่ในบทเรียน", "Not just about a lesson")}</small></span></a>
    <a class="ask-any code-entry" href="${esc(codeHash(s.id))}">${icon("route", 26)}<span><b>${L("ช้างหาทาง", "Elephant coding")}</b>
      <small>${L("เกมเขียนโปรแกรม · วิทยาการคำนวณ", "A coding game · computing science")}</small></span></a>`);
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
    ${l.worksheet ? `<div class="dock">${allChoice(l)
      ? `<a class="bigbtn" href="${esc(answerHash(s.id, id))}">${icon("tap", 28)} ${L("ทำใบงานในแอป", "Answer the worksheet")}</a>`
      : `<button class="bigbtn" data-act="photo">${icon("camera", 28)} ${L("ถ่ายรูปใบงาน", "Photo of my worksheet")}</button>
      <a class="type-link" href="${esc(answerHash(s.id, id))}">${L("พิมพ์คำตอบแทน", "Type answers instead")}</a>`}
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
  const again = res.typed // D14: answered in the app, so "again" goes back to the answer screen
    ? `<a class="bigbtn" href="${esc(answerHash(s.id, lessonId))}">${icon("tap", 28)} ${L("ตอบใหม่อีกครั้ง", "Answer again")}</a>`
    : `<button class="bigbtn" data-act="photo">${icon("camera", 28)} ${L("ลองส่งรูปอีกครั้ง", "Send the photo again")}</button>`;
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
      <div class="dock">${again}</div>`);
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
        ${res.typed ? `<a class="ghost warm link" href="${esc(answerHash(s.id, lessonId))}">${L("ทำใหม่", "Do it again")}</a>`
          : `<button class="ghost warm" data-act="photo">${L("ส่งใบงานใหม่", "Send another")}</button>`}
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

// ---------- 6. answer the worksheet in the app (D14) ----------
// Multiple choice is answered by tapping (photo reading of the circles isn't reliable, API.md D14);
// maths can be typed as a fallback to the photo. Same marking and the same result screen.
const answerHash = (sid, lid) => `${lessonHash(sid, lid)}/answer`;
const allChoice = (l) => !!(l && l.worksheet && l.worksheet.items.length && l.worksheet.items.every((i) => i.type === "choice"));
const answered = (v) => v != null && String(v).trim() !== "";

async function renderAnswer(s, id) {
  const here = location.hash;
  const back = esc(lessonHash(s.id, id));
  let l = state.lesson[id];
  if (!l) {
    show(`${topbar(s, back, gradeLabel(s.grade))}<div class="center">${ele("thinking", 100, "bob")}<p>${L("กำลังเปิดใบงาน…", "Opening the worksheet…")}</p></div>`);
    try { l = state.lesson[id] = await api(`/api/lessons/${enc(id)}`); } catch (e) {
      if (location.hash !== here) return;
      return show(`${topbar(s, back, gradeLabel(s.grade))}<div class="error-card">${esc(thaiError(e))}<button class="ghost" data-act="retry">${L("ลองใหม่", "Try again")}</button></div>`);
    }
  }
  if (location.hash !== here) return;
  if (!l.worksheet) return go(lessonHash(s.id, id));
  const ws = l.worksheet;
  const picks = state.answers[key(s.id, id)] || (state.answers[key(s.id, id)] = {});
  const choice = allChoice(l);
  show(`${topbar(s, back, tx(ws, "title"))}
    <div class="hello">${ele("listening", 64)}<h1 class="h2">${choice ? L("แตะคำตอบที่ถูก<br>ข้อละหนึ่งคำตอบ", "Tap one answer<br>for each question")
      : L("พิมพ์คำตอบ<br>ลงในช่องนะ", "Type each answer<br>in its box")}</h1></div>
    <div class="ans-list">${ws.items.map((it) => it.type === "choice" ? choiceQ(it, picks) : typedQ(it, picks, l)).join("")}</div>
    <div class="dock"><button class="bigbtn go" data-act="send-answers">${sendLabel(ws, picks)}</button></div>`);
  updateSend(ws, picks);
}
const sendLabel = (ws, picks) => {
  const n = ws.items.filter((i) => answered(picks[i.n])).length;
  return L(`ส่งคำตอบ (${n}/${ws.items.length})`, `Check my answers (${n}/${ws.items.length})`);
};
function updateSend(ws, picks) {
  const b = app.querySelector('[data-act="send-answers"]');
  if (!b) return;
  b.textContent = sendLabel(ws, picks);
  b.disabled = !ws.items.some((i) => answered(picks[i.n]));
}
function choiceQ(it, picks) {
  const q = EN() && it.question_en ? it.question_en : (it.question_th || it.question);
  return `<fieldset class="ans-q"><legend class="q-head"><span class="n">${it.n}</span><span>${esc(q)}</span></legend>
    <div class="opts">${(it.options || []).map((o) => `
      <button type="button" class="opt" data-q="${it.n}" data-opt="${esc(o.key)}" aria-pressed="${picks[it.n] === o.key}">
        <b>${esc(o.key)}</b><span>${esc(EN() && o.en ? o.en : o.th)}</span></button>`).join("")}</div></fieldset>`;
}
function typedQ(it, picks, l) {
  const eqn = isEquation(it.question);
  const minus = eqn || l.grade >= 7 || /-|−/.test(it.question);
  return `<div class="ans-q typed"><div class="q-head"><span class="n">${it.n}</span>
      <span class="eq">${esc(it.question)}${eqn ? "" : " ="}</span></div>
    <div class="pr-in">${eqn ? `<span class="pr-x">x =</span>` : ""}${minus ? `<button type="button" class="pr-minus" data-act="minus" aria-label="${L("ใส่เครื่องหมายลบ", "Make it negative")}">−</button>` : ""}
      <input data-q="${it.n}" inputmode="numeric" autocomplete="off" enterkeyhint="next" maxlength="8"
        value="${esc(picks[it.n] || "")}" aria-label="${L(`คำตอบข้อ ${it.n}`, `Answer ${it.n}`)}"></div></div>`;
}

async function submitAnswers(s, lessonId) {
  if (state.result && state.result.pending) return;
  const l = state.lesson[lessonId];
  const k = key(s.id, lessonId), picks = state.answers[k] || {};
  const answers = {};
  for (const it of l.worksheet.items) {
    let v = picks[it.n];
    if (answered(v) && it.type !== "choice") v = String(v).trim().replace(/−/g, "-").replace(/^x\s*=\s*/i, "").replace(/\s+/g, "");
    answers[String(it.n)] = answered(v) ? v : null;
  }
  if (state.result && state.result.photoUrl) URL.revokeObjectURL(state.result.photoUrl);
  const res = state.result = { key: k, lessonId, photoUrl: null, typed: true, pending: true };
  const resultHash = `${lessonHash(s.id, lessonId)}/result`;
  go(resultHash);
  try {
    res.data = await api("/api/worksheet/answers", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ student_id: s.id, lesson_id: lessonId, answers }),
    });
    delete state.answers[k]; // marked: "do it again" starts from a clean sheet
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

// ---------- 7. elephant coding game (D13, วิทยาการคำนวณ) ----------
// The child plans moves (U D L R, plus repeat blocks on loop levels), presses Run, and the box
// simulates the route. We animate the returned path; the hint names the step that went wrong.
const codeHash = (sid) => `${kidHash(sid)}/code`;
const puzzleHash = (sid, pid) => `${codeHash(sid)}/${enc(pid)}`;
const MOVE = { U: [0, -1], D: [0, 1], L: [-1, 0], R: [1, 0] };
const MOVE_NAME = { U: ["ขึ้น", "Up"], D: ["ลง", "Down"], L: ["ซ้าย", "Left"], R: ["ขวา", "Right"] };
const ROT = { U: 0, R: 90, D: 180, L: 270 };
const CONCEPT = { sequence: ["ลำดับขั้นตอน", "Sequence"], debug: ["หาจุดผิด", "Debugging"], loop: ["ทำซ้ำ", "Loops"] };
const conceptLabel = (c) => L(...(CONCEPT[c] || [c, c]));
const STEP_MS = 350, MAX_ITEMS = 30, MAX_MOVES = 60, MAX_IN_BLOCK = 6;
const arrow = (m, size = 26) => `<svg width="${size}" height="${size}" style="transform:rotate(${ROT[m]}deg)" aria-hidden="true"><use href="#arr"/></svg>`;
const expand = (items) => items.flatMap((t) => typeof t === "string" ? [t] : Array.from({ length: t.repeat }, () => t.do).flat());
const starRow = (n, size = 18) => [0, 1, 2].map((i) =>
  `<svg width="${size}" height="${size}" fill="${i < n ? "var(--turmeric)" : "#fff8ea"}" aria-hidden="true"><use href="#star"/></svg>`).join("");

// Best stars per child and puzzle live on the phone (the box keeps the dashboard's count).
const starKey = (sid) => `kc-code-stars:${sid}`;
function getStars(sid) { try { return JSON.parse(localStorage.getItem(starKey(sid)) || "{}") || {}; } catch { return {}; } }
function saveStars(sid, pid, n) {
  const m = getStars(sid);
  if ((m[pid] || 0) >= n) return;
  m[pid] = n;
  try { localStorage.setItem(starKey(sid), JSON.stringify(m)); } catch { /* private mode: not remembered */ }
}

async function loadPuzzles(head) {
  if (state.code.puzzles) return state.code.puzzles;
  const here = location.hash;
  show(`${head}<div class="center">${ele("thinking", 100, "bob")}<p>${L("กำลังเปิดเกม…", "Opening the game…")}</p></div>`);
  try {
    state.code.puzzles = await api("/api/coding/puzzles");
  } catch (e) {
    if (location.hash === here) show(`${head}<div class="error-card">${esc(thaiError(e))}<button class="ghost" data-act="retry">${L("ลองใหม่", "Try again")}</button></div>`);
    return null;
  }
  return location.hash === here ? state.code.puzzles : null;
}

async function renderLevels(s) {
  const head = topbar(s, esc(kidHash(s.id)), L("ช้างหาทาง · วิทยาการคำนวณ", "Elephant coding · computing"));
  const puzzles = await loadPuzzles(head);
  if (!puzzles) return;
  const stars = getStars(s.id);
  const next = puzzles.find((p) => !stars[p.id]);
  show(`${head}
    <div class="hello">${ele("happy", 72)}<h1 class="h2">${L("พาช้างไป<br>กินกล้วยกัน", "Walk the elephant<br>to the bananas")}</h1></div>
    <p class="muted code-lead">${L("วางลูกศรทีละก้าว แล้วกดให้ช้างเดิน ถ้าช้างชนต้นไม้ ลองหาจุดผิดแล้วแก้นะ",
      "Plan the steps with arrows, then press Run. If the elephant bumps into a tree, find the mistake and fix it.")}</p>
    <div class="levels">${puzzles.map((p) => `
      <a class="level-card${next && p.id === next.id ? " next" : ""}" href="${esc(puzzleHash(s.id, p.id))}">
        <span class="lv">${p.level}</span>
        <span class="lv-body"><b>${esc(tx(p, "title"))}</b><small class="concept ${esc(p.concept)}">${esc(conceptLabel(p.concept))}</small></span>
        <span class="lv-stars" aria-label="${L(`${stars[p.id] || 0} ดาว`, `${stars[p.id] || 0} stars`)}">${starRow(stars[p.id] || 0)}</span>
      </a>`).join("")}</div>`);
}

const progOf = (s, p) => state.code.prog[key(s.id, p.id)]
  || (state.code.prog[key(s.id, p.id)] = { items: p.starter ? JSON.parse(JSON.stringify(p.starter)) : [], open: null });

async function renderPuzzle(s, pid) {
  const headFor = (p) => topbar(s, esc(codeHash(s.id)), p ? `${L("ด่าน", "Level")} ${p.level} · ${tx(p, "title")}` : L("ช้างหาทาง", "Elephant coding"));
  const puzzles = await loadPuzzles(headFor(null));
  if (!puzzles) return;
  const p = puzzles.find((x) => x.id === pid);
  if (!p) return go(codeHash(s.id));
  const prog = progOf(s, p);
  const run = state.code.run[key(s.id, p.id)];
  const busy = !!(run && !run.done);
  const moves = expand(prog.items);
  const nextP = puzzles[puzzles.indexOf(p) + 1];
  const d = run && run.done && run.data;
  let panel = "";
  if (run && run.err) {
    panel = `<div class="error-card">${esc(run.err)}</div>`;
  } else if (d && d.success) {
    const better = d.stars < 3 ? L(` ลองให้เหลือ ${p.best} ก้าวดูไหม`, ` Can you do it in ${p.best}?`) : "";
    panel = `<div class="code-win"><div class="big-stars" aria-label="${L(`${d.stars} ดาว`, `${d.stars} stars`)}">${starRow(d.stars, 38)}</div>
      <div class="cheer">${ele(d.mood || "happy", 86)}<div class="bub">${L(`ช้างได้กินกล้วยแล้ว! ใช้ ${d.moves} ก้าว`, `The elephant reached the bananas in ${d.moves} steps!`)}${esc(better)}${playRow(d.audio_url)}</div></div></div>`;
  } else if (d) {
    // "short" = the program ended early: no single step is wrong, so no "step N" label
    const stepLabel = d.fail && d.fail.reason !== "short" && d.fail.reason !== "too_long" ? L(`ก้าวที่ ${d.fail.step}`, `Step ${d.fail.step}`)
      : d.fail && d.fail.reason === "short" ? L("ยังไม่ถึงกล้วย", "Not there yet") : "";
    panel = `<div class="cheer code-hint">${ele(d.mood || "encouraging", 72)}<div class="bub"><b class="hint-step">${stepLabel}</b>${esc(tx(d, "hint"))}${playRow(d.audio_url)}</div></div>`;
  }
  const editing = !busy && !d;
  show(`${headFor(p)}
    <div class="cheer code-story">${ele(busy ? "thinking" : "idle", 56)}<div class="bub">${esc(tx(p, "story"))}
      <small class="concept ${esc(p.concept)}">${esc(conceptLabel(p.concept))} · ${L(`ทางที่สั้นที่สุด ${p.best} ก้าว`, `shortest: ${p.best} steps`)}</small></div></div>
    <div class="board-wrap">${board(p, run)}</div>
    ${panel}
    ${editing ? programEditor(p, prog, moves) : `<div class="prog-head"><b>${L("โปรแกรมของหนู", "Your program")}</b><small>${L(`${moves.length} ก้าว`, `${moves.length} steps`)}</small></div>
      <div class="prog">${progChips(prog, false)}</div>`}
    <div class="dock">${d && d.success
      ? `${nextP ? `<a class="bigbtn go" href="${esc(puzzleHash(s.id, nextP.id))}">${L("ด่านต่อไป", "Next level")}</a>`
          : `<a class="bigbtn go" href="${esc(codeHash(s.id))}">${L("กลับไปเลือกด่าน", "Back to the levels")}</a>`}
         <div class="row-btns"><button class="ghost warm" data-act="code-again">${L("เล่นด่านนี้อีกครั้ง", "Play this level again")}</button></div>`
      : (d || (run && run.err)) ? `<button class="bigbtn" data-act="code-again">${L("ลองใหม่ (แก้โปรแกรม)", "Try again (fix the program)")}</button>`
      : `<button class="bigbtn go" data-act="code-run" ${moves.length && !busy ? "" : "disabled"}>${busy
          ? `${L("ช้างกำลังเดิน", "The elephant is walking")}<span class="thinking-dots"><i></i><i></i><i></i></span>` : `${icon("play-w", 22)} ${L("ให้ช้างเดิน", "Run")}`}</button>`}</div>`);
}

// The grid: trees, bananas, the elephant (the shared #ele-* symbols), the trail and a failed square.
function board(p, run) {
  const W = p.width, H = p.height;
  const c = Math.floor(Math.min(58, 344 / W, 300 / H));
  const cells = [];
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++)
    cells.push(`<rect x="${x * c}" y="${y * c}" width="${c}" height="${c}" fill="${(x + y) % 2 ? "#fbf2dc" : "#fff8ea"}" stroke="var(--line)" stroke-width="1"/>`);
  const tree = ([x, y]) => `<g transform="translate(${x * c},${y * c})">
    <rect x="${c * .44}" y="${c * .55}" width="${c * .12}" height="${c * .3}" rx="2" fill="#8a5a2b" stroke="var(--ink)" stroke-width="1.6"/>
    <circle cx="${c * .5}" cy="${c * .42}" r="${c * .3}" fill="var(--leaf)" stroke="var(--ink)" stroke-width="2"/>
    <circle cx="${c * .4}" cy="${c * .33}" r="${c * .08}" fill="#fff" opacity=".3"/></g>`;
  const [gx, gy] = p.goal;
  const bananas = `<g transform="translate(${gx * c},${gy * c}) scale(${c / 100})">
    <path d="M22 30c4 34 40 50 64 26-28 10-52-2-64-26z" fill="var(--turmeric)" stroke="var(--ink)" stroke-width="5" stroke-linejoin="round"/>
    <path d="M30 22c8 32 42 42 60 16-28 8-50-2-60-16z" fill="#f2c14e" stroke="var(--ink)" stroke-width="5" stroke-linejoin="round"/>
    <path d="M24 26l-6-8" stroke="var(--ink)" stroke-width="5" stroke-linecap="round"/></g>`;
  const path = (run && run.data && run.data.path) || [p.start];
  const step = run && run.data ? Math.min(run.step ?? path.length - 1, path.length - 1) : 0;
  const [ex, ey] = path[step] || p.start;
  const trail = path.slice(1, step + 1).map(dot(c)).join("");
  let bad = "";
  const d = run && run.done && run.data;
  if (d && d.fail && (d.fail.reason === "tree" || d.fail.reason === "edge") && run.moves) {
    const m = run.moves[d.fail.step - 1], last = path[path.length - 1];
    if (m && last) {
      const bx = last[0] + MOVE[m][0], by = last[1] + MOVE[m][1];
      if (bx >= 0 && by >= 0 && bx < W && by < H) {
        bad = `<rect x="${bx * c + 3}" y="${by * c + 3}" width="${c - 6}" height="${c - 6}" rx="8" fill="rgba(185,87,58,.14)" stroke="var(--terracotta)" stroke-width="4" stroke-dasharray="7 5"/>`;
      } else { // walked off the grid: a red bar on that edge of the last square
        const [lx, ly] = last;
        const bar = { U: [lx * c, ly * c, c, 6], D: [lx * c, (ly + 1) * c - 6, c, 6], L: [lx * c, ly * c, 6, c], R: [(lx + 1) * c - 6, ly * c, 6, c] }[m];
        bad = `<rect x="${bar[0]}" y="${bar[1]}" width="${bar[2]}" height="${bar[3]}" rx="3" fill="var(--terracotta)"/>`;
      }
    }
  }
  const mood = d ? (d.success ? (d.mood || "happy") : "encouraging") : (run && !run.done ? "listening" : "idle");
  const e = c * .96;
  return `<svg class="board" width="${W * c}" height="${H * c}" viewBox="0 0 ${W * c} ${H * c}" role="img"
      aria-label="${L(`ตาราง ${W}×${H}`, `A ${W} by ${H} grid`)}">
    ${cells.join("")}${(p.trees || []).map(tree).join("")}${bananas}<g class="trail">${trail}</g>${bad}
    <g class="walker" style="transform:translate(${ex * c + (c - e) / 2}px,${ey * c + (c - e) * .7}px)">
      <svg width="${e}" height="${e * 112 / 120}"><use href="#ele-${mood}"/></svg></g></svg>`;
}
const dot = (c) => ([x, y]) => `<circle cx="${(x + .5) * c}" cy="${(y + .5) * c}" r="${c * .09}" fill="var(--turmeric)" stroke="var(--ink)" stroke-width="1.2"/>`;

function progChips(prog, live) {
  if (!prog.items.length) return `<span class="prog-empty">${L("แตะลูกศรเพื่อวางก้าวแรก", "Tap an arrow to add the first step")}</span>`;
  const chip = (m, id) => live
    ? `<button type="button" class="mv" data-chip="${id}" aria-label="${L(`ลบ ${MOVE_NAME[m][0]}`, `Remove ${MOVE_NAME[m][1]}`)}">${arrow(m, 22)}</button>`
    : `<span class="mv">${arrow(m, 22)}</span>`;
  return prog.items.map((t, i) => typeof t === "string" ? chip(t, i) : `
    <span class="rep${live && prog.open === i ? " open" : ""}">
      <span class="rep-h">${L("ทำซ้ำ", "Repeat")}${live ? ` <button type="button" data-rep="dec" data-i="${i}" aria-label="${L("ลดจำนวนครั้ง", "Fewer times")}">−</button>` : ""}
        <b>${t.repeat}</b>${live ? `<button type="button" data-rep="inc" data-i="${i}" aria-label="${L("เพิ่มจำนวนครั้ง", "More times")}">+</button>` : ""} ${L("ครั้ง", "times")}</span>
      <span class="rep-body">${t.do.length ? t.do.map((m, j) => chip(m, `${i}.${j}`)).join("")
        : `<small>${L("แตะลูกศรใส่ในวงนี้", "Tap arrows to fill it")}</small>`}</span></span>`).join("");
}

function programEditor(p, prog, moves) {
  const full = prog.items.length >= MAX_ITEMS || moves.length >= MAX_MOVES;
  return `<div class="prog-head"><b>${L("โปรแกรมของหนู", "Your program")}</b><small>${L(`${moves.length} ก้าว · แตะเพื่อลบ`, `${moves.length} steps · tap one to remove it`)}</small></div>
    <div class="prog">${progChips(prog, true)}</div>
    <div class="dpad" role="group" aria-label="${L("ลูกศร", "Arrows")}">${["U", "L", "D", "R"].map((m) => `
      <button type="button" class="${m.toLowerCase()}" data-move="${m}" aria-label="${L(MOVE_NAME[m][0], MOVE_NAME[m][1])}" ${full ? "disabled" : ""}>${arrow(m, 34)}</button>`).join("")}</div>
    <div class="code-tools">
      ${p.allow_loops ? `<button type="button" class="ghost${prog.open != null ? " on" : ""}" data-act="code-repeat">${prog.open != null ? L("ปิดวงทำซ้ำ", "Close the repeat") : L("+ ทำซ้ำ", "+ Repeat")}</button>` : ""}
      ${p.starter ? `<button type="button" class="ghost" data-act="code-starter">${L("เริ่มใหม่จากโจทย์", "Reset to the start")}</button>` : ""}
      <button type="button" class="ghost" data-act="code-clear" ${prog.items.length ? "" : "disabled"}>${L("ล้าง", "Clear")}</button>
    </div>`;
}

function codeEdit(s, p, fn) {
  const prog = progOf(s, p);
  fn(prog);
  if (prog.open != null && !prog.items[prog.open]) prog.open = null;
  delete state.code.run[key(s.id, p.id)];
  renderPuzzle(s, p.id);
}
function addMove(prog, m) {
  if (prog.items.length >= MAX_ITEMS || expand(prog.items).length >= MAX_MOVES) return;
  const block = prog.open != null ? prog.items[prog.open] : null;
  if (block) { if (block.do.length < MAX_IN_BLOCK) block.do.push(m); }
  else prog.items.push(m);
}
function removeChip(prog, id) {
  const [i, j] = String(id).split(".").map(Number);
  if (Number.isNaN(j) || j === undefined) {
    prog.items.splice(i, 1);
    if (prog.open != null && i < prog.open) prog.open -= 1;
  } else if (prog.items[i]) prog.items[i].do.splice(j, 1);
}
function toggleRepeat(prog) {
  if (prog.open == null) {
    if (prog.items.length >= MAX_ITEMS) return;
    prog.items.push({ repeat: 2, do: [] });
    prog.open = prog.items.length - 1;
  } else {
    const b = prog.items[prog.open];
    if (b && !b.do.length) prog.items.splice(prog.open, 1); // an empty loop does nothing: drop it
    prog.open = null;
  }
}

async function runProgram(s, p) {
  const k = key(s.id, p.id);
  if (state.code.run[k] && !state.code.run[k].done) return;
  const prog = progOf(s, p);
  if (prog.open != null) toggleRepeat(prog);
  const items = prog.items.filter((t) => typeof t === "string" || t.do.length);
  const run = state.code.run[k] = { done: false, moves: expand(items) };
  const here = puzzleHash(s.id, p.id);
  renderPuzzle(s, p.id);
  try {
    run.data = await api("/api/coding/run", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ student_id: s.id, puzzle_id: p.id, program: items }),
    });
  } catch (e) {
    run.err = thaiError(e); run.done = true;
    if (location.hash === here) renderPuzzle(s, p.id);
    return;
  }
  run.step = 0;
  if (location.hash === here) renderPuzzle(s, p.id);
  const path = run.data.path || [];
  const finish = () => {
    run.done = true; run.step = path.length - 1;
    freshUrl = run.data.audio_url; // no autoplay: the ▶ pulses once
    if (run.data.success) saveStars(s.id, p.id, run.data.stars || 1);
    if (location.hash !== here) return;
    renderPuzzle(s, p.id);
    const panel = app.querySelector(".code-win, .code-hint");
    if (panel) panel.scrollIntoView({ behavior: "smooth", block: "center" });
    if (run.data.success && run.data.stars === 3) celebrate(L(`${run.data.moves} ก้าว เท่ากับทางที่สั้นที่สุด`, `${run.data.moves} steps: the shortest way`), L("เก่งมาก! ได้ 3 ดาว", "Brilliant! 3 stars"));
  };
  const tick = () => {
    if (state.code.run[k] !== run) return;
    if (location.hash !== here || run.step >= path.length - 1) return finish();
    run.step += 1;
    walkTo(p, path[run.step]);
    setTimeout(tick, STEP_MS);
  };
  setTimeout(tick, STEP_MS);
}
// Move the elephant one square without re-rendering the screen (the CSS transition does the walk).
function walkTo(p, pos) {
  const svg = app.querySelector(".board"), g = svg && svg.querySelector(".walker"), trail = svg && svg.querySelector(".trail");
  if (!g || !pos) return;
  const c = svg.viewBox.baseVal.width / p.width, e = c * .96;
  g.style.transform = `translate(${pos[0] * c + (c - e) / 2}px,${pos[1] * c + (c - e) * .7}px)`;
  const NS = "http://www.w3.org/2000/svg", circle = document.createElementNS(NS, "circle");
  for (const [k, v] of Object.entries({ cx: (pos[0] + .5) * c, cy: (pos[1] + .5) * c, r: c * .09, fill: "var(--turmeric)", stroke: "var(--ink)", "stroke-width": 1.2 }))
    circle.setAttribute(k, v);
  trail.appendChild(circle);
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
  else if (t.dataset.act === "photo") { photoInput.value = ""; photoInput.click(); }
  else if (t.dataset.act === "practice" || t.dataset.act === "practice-again") { KCPopup.askMotion(); startPractice(s, lessonId); }
  else if (t.dataset.act === "minus") {
    const inp = t.parentElement.querySelector("input");
    inp.value = inp.value.startsWith("-") ? inp.value.slice(1) : "-" + inp.value;
    inp.dispatchEvent(new Event("input", { bubbles: true })); // D14: keep the typed answer
    inp.focus();
  }
  else if (t.dataset.act === "more") { t.closest(".lesson").classList.remove("clamped"); t.remove(); }
  // D14: answer in the app
  else if (t.dataset.opt) {
    const picks = state.answers[key(s.id, lessonId)] || (state.answers[key(s.id, lessonId)] = {});
    picks[t.dataset.q] = picks[t.dataset.q] === t.dataset.opt ? null : t.dataset.opt; // tap again to undo
    t.closest(".opts").querySelectorAll(".opt").forEach((b) => b.setAttribute("aria-pressed", String(picks[t.dataset.q] === b.dataset.opt)));
    updateSend(state.lesson[lessonId].worksheet, picks);
  }
  else if (t.dataset.act === "send-answers") { KCPopup.askMotion(); submitAnswers(s, lessonId); }
  // D13: coding game
  else if (t.dataset.move || t.dataset.chip !== undefined || t.dataset.rep || /^code-/.test(t.dataset.act || "")) {
    const pid = decodeURIComponent(location.hash.replace(/^#\/?/, "").split("/")[3] || "");
    const p = (state.code.puzzles || []).find((x) => x.id === pid);
    if (!s || !p) return;
    if (t.dataset.act === "code-run") { KCPopup.askMotion(); runProgram(s, p); }
    else if (t.dataset.act === "code-again") { delete state.code.run[key(s.id, p.id)]; renderPuzzle(s, p.id); }
    else codeEdit(s, p, (prog) => {
      if (t.dataset.move) addMove(prog, t.dataset.move);
      else if (t.dataset.chip !== undefined) removeChip(prog, t.dataset.chip);
      else if (t.dataset.rep) {
        const b = prog.items[+t.dataset.i];
        if (b) b.repeat = Math.max(2, Math.min(9, b.repeat + (t.dataset.rep === "inc" ? 1 : -1)));
      }
      else if (t.dataset.act === "code-repeat") toggleRepeat(prog);
      else if (t.dataset.act === "code-clear") { prog.items = []; prog.open = null; }
      else if (t.dataset.act === "code-starter") { prog.items = JSON.parse(JSON.stringify(p.starter || [])); prog.open = null; }
    });
  }
});

// D14: typed answers are kept as the child types (no re-render, so the keyboard stays up).
app.addEventListener("input", (ev) => {
  const inp = ev.target;
  if (inp.tagName !== "INPUT" || inp.dataset.q === undefined) return;
  const { s, lessonId } = current();
  const l = s && state.lesson[lessonId];
  if (!l || !l.worksheet) return;
  const picks = state.answers[key(s.id, lessonId)] || (state.answers[key(s.id, lessonId)] = {});
  picks[inp.dataset.q] = inp.value;
  updateSend(l.worksheet, picks);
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
