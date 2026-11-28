// Khru Chang teacher dashboard. Polls /api/dashboard and /api/box every 2 s (API.md §3).
// Rendering compares HTML strings per section/row and only touches the DOM when something changed.
(() => {
  "use strict";
  const POLL_MS = 2000;
  const ACTIVE_MS = 15 * 60 * 1000;
  const $ = (id) => document.getElementById(id);

  const store = {
    get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private mode: fine */ } },
  };

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const gradeTh = (g) => (g <= 6 ? `ป.${g}` : `ม.${g - 6}`);
  const gradeEn = (g) => (g <= 6 ? `P.${g}` : `M.${g - 6}`); // same ป./ม. convention as the kids app
  const hhmm = (iso) => new Date(iso).toLocaleTimeString("th-TH", { hour: "2-digit", minute: "2-digit", hour12: false });

  function ago(iso, now) {
    if (!iso) return { th: "ยังไม่เข้า", en: "not yet" };
    const m = Math.floor((now - Date.parse(iso)) / 60000);
    if (m < 1) return { th: "เมื่อกี้", en: "just now" };
    if (m < 60) return { th: `${m} นาทีก่อน`, en: `${m} min ago` };
    return { th: hhmm(iso), en: `at ${hhmm(iso)}` };
  }

  // Roster avatars arrive as emoji (API.md); draw them as picture-book SVGs instead (avatars.js).
  const avatar = (emoji, name, size) => window.KCAvatars ? KCAvatars.svg(emoji, size, name) : "";
  const STAR = `<svg class="star" width="15" height="15" fill="var(--turmeric)" aria-hidden="true"><use href="#star"/></svg>`;

  // English for the box's OLED lines, which the backend sends in Thai only.
  const SUBJ_EN = { "คณิต": "math", "วิทย์": "science", "ไทย": "Thai", "อังกฤษ": "English" };
  const LINE2_EN = { "กำลังคิด...": "thinking…", "ตอบแล้ว!": "answered!", "ถามครูนะ": "ask your teacher",
    "กำลังตรวจ...": "marking the worksheet…", "ถ่ายใหม่นะ": "take the photo again", "ครูตอบแล้ว!": "teacher replied!", "สวัสดี": "hello" };
  const LINE1_EN = { "ครูช้าง": "Khru Chang" };
  const hasThai = (t) => /[\u0E00-\u0E7F]/.test(t);
  function boxEn(l1, l2) {
    const out = [];
    const m = /^(ป|ม)\.(\d+)\s*(.*)$/.exec(l1 || "");
    if (m) out.push(`${m[1] === "ป" ? "P." : "M."}${m[2]}${m[3] ? " " + (SUBJ_EN[m[3]] || m[3]) : ""}`);
    else if (LINE1_EN[l1]) out.push(LINE1_EN[l1]);
    else if (l1 && !hasThai(l1)) out.push(l1);
    const t = String(l2 || "").trim(), sc = /^\u2B50\uFE0F?\s*(\d+\/\d+)$/.exec(t);
    if (sc) out.push(`worksheet score ${sc[1]}`);
    else if (LINE2_EN[t]) out.push(LINE2_EN[t]);
    else if (t && !hasThai(t)) out.push(t);
    return out.join(" · ");
  }

  const MOODS = {
    idle: ["พักอยู่", "idle, waiting"],
    listening: ["กำลังฟัง", "listening"],
    thinking: ["กำลังคิด", "thinking"],
    happy: ["ดีใจ", "happy"],
    encouraging: ["ให้กำลังใจ", "encouraging"],
    celebrate: ["ฉลองกัน", "celebrating"], // D11: 5/5 or mastered; unknown moods fall back to idle
  };
  const KINDS = {
    ask: ["ถาม", "asked"],
    worksheet: ["ส่งใบงาน", "worksheet"],
    flagged: ["ถามนอกบทเรียน", "needs you"],
    practice: ["ฝึกซ้ำ", "practice"], // D9
    coding: ["ช้างหาทาง", "coding"], // D13
  };
  const WIKI = ["ถาม · วิกิพีเดีย", "asked · Wikipedia"]; // D7 ask entries answered from the encyclopedia
  const ico = (id) => `<svg class="ico" width="15" height="15" aria-hidden="true"><use href="#${id}"/></svg>`;
  // D8: home languages other than Thai get a small tag on the student.
  const HOME_LANG = { ms: ["พูดมลายู", "speaks Malay"], my: ["พูดพม่า", "speaks Burmese"], en: ["พูดอังกฤษ", "speaks English"] };
  let homeLang = {}; // student id -> home_lang, from /api/students (the dashboard doesn't carry it)
  let roster = {};   // student id -> {name, name_en, avatar}, for the briefing groups
  const ANSWERED = ["ตอบแล้ว", "answered"];

  // ---------- state ----------
  let seen = new Set(store.get("kc.seenFlags", []));
  let topics = {};           // grade -> [{th, en}] lesson titles, fetched once
  let last = { dash: null, box: null };
  const prevHtml = new Map(); // key -> last rendered html
  const prevStudent = new Map(); // student id -> attempts+last_active, for row flash
  let knownFeed = null;       // Set of feed ids seen, null before first render

  function setText(el, t) { if (el.textContent !== t) el.textContent = t; }

  function setHtml(el, key, html) {
    if (prevHtml.get(key) === html) return false;
    prevHtml.set(key, html);
    el.innerHTML = html;
    return true;
  }

  // ---------- subtitles toggle ----------
  // Every visible English string sits under this toggle: .en / .en-inline spans via CSS, the reply
  // placeholder here (an attribute, so CSS can't hide half of it).
  const subs = $("subs");
  const subsOn = () => subs.getAttribute("aria-pressed") === "true";
  const replyPh = () => (subsOn() ? "ตอบ… / Reply…" : "ตอบ…");
  function applySubs(on) {
    document.body.classList.toggle("no-en", !on);
    subs.setAttribute("aria-pressed", String(on));
    store.set("kc.subs", on);
    for (const inp of document.querySelectorAll(".reply-form input")) inp.placeholder = replyPh();
  }
  applySubs(store.get("kc.subs", true));
  subs.addEventListener("click", () => applySubs(subs.getAttribute("aria-pressed") !== "true"));

  // ---------- teacher key ----------
  // When the box sets KC_TEACHER_KEY, POST /api/teacher/reply and /api/reset need X-Teacher-Key and
  // answer 401 teacher_key_required otherwise. The key lives in localStorage "kc-teacher-key" (raw
  // string). On a 401 a small inline prompt asks for it, saves it and retries. With no key set on the
  // box nothing changes: no header is needed and no prompt appears.
  const KEY_LS = "kc-teacher-key";
  const getKey = () => { try { return localStorage.getItem(KEY_LS) || ""; } catch { return ""; } };
  const setKey = (k) => { try { localStorage.setItem(KEY_LS, k); } catch { /* private mode: kept for this call only */ } };
  let keyMemo = "";

  function askKey(parent, before, wrong) {
    return new Promise((resolve) => {
      for (const el of document.querySelectorAll(".key-prompt")) el.dispatchEvent(new Event("cancel-key"));
      const f = document.createElement("form");
      f.className = "key-prompt";
      f.innerHTML = `<label class="kl" for="key-in">รหัสครู<span class="en-inline">Teacher key</span></label>
<input id="key-in" type="password" autocomplete="off" required aria-describedby="key-why">
<button class="send" type="submit">ตกลง<span class="en-inline">OK</span></button>
<button class="ghost" type="button" data-cancel>ยกเลิก<span class="en-inline">cancel</span></button>
<span class="why" id="key-why">${wrong ? `รหัสไม่ถูกต้อง ลองอีกครั้ง<span class="en-inline">wrong key, try again</span>` : `กล่องนี้ต้องใช้รหัสครู<span class="en-inline">this box asks for the teacher key</span>`}</span>`;
      const done = (v) => { f.remove(); resolve(v); };
      f.addEventListener("submit", (e) => { e.preventDefault(); const v = f.querySelector("input").value.trim(); if (v) done(v); });
      f.querySelector("[data-cancel]").addEventListener("click", () => done(null));
      f.addEventListener("cancel-key", () => done(null));
      f.addEventListener("keydown", (e) => { if (e.key === "Escape") done(null); });
      parent.insertBefore(f, before || null);
      f.querySelector("input").focus();
    });
  }

  // POST with the teacher key; on 401 ask for it (inline, at parent/before) and retry. Returns the
  // last Response (still 401 if the teacher cancels).
  async function teacherPost(url, body, timeoutMs, parent, before) {
    for (;;) {
      const key = getKey() || keyMemo;
      const headers = {};
      if (body !== undefined) headers["Content-Type"] = "application/json";
      if (key) headers["X-Teacher-Key"] = key;
      const r = await fetch(url, { method: "POST", headers, body: body === undefined ? undefined : JSON.stringify(body),
        signal: AbortSignal.timeout(timeoutMs) });
      if (r.status !== 401) return r;
      const entered = await askKey(parent, before, !!key);
      if (entered === null) return r;
      keyMemo = entered; setKey(entered);
    }
  }

  // ---------- reset with confirm ----------
  const resetBtn = $("reset-btn"), confirmEl = document.querySelector("#reset .confirm");
  let resetTimer;
  function showConfirm(on) {
    resetBtn.style.visibility = on ? "hidden" : ""; confirmEl.hidden = !on; // overlay: header height stays put
    $("reset-err").hidden = true;
    clearTimeout(resetTimer);
    if (on) { $("reset-no").focus(); resetTimer = setTimeout(() => showConfirm(false), 8000); }
  }
  resetBtn.addEventListener("click", () => showConfirm(true));
  $("reset-no").addEventListener("click", () => { showConfirm(false); resetBtn.focus(); });
  $("reset-yes").addEventListener("click", async () => {
    const yes = $("reset-yes"), err = $("reset-err"); yes.disabled = true; err.hidden = true;
    try {
      clearTimeout(resetTimer); // the confirm stays open while a key prompt is up
      const r = await teacherPost("/api/reset", undefined, 5000, $("reset"), null);
      if (!r.ok) throw new Error(r.status);
      seen = new Set(); store.set("kc.seenFlags", []);
      knownFeed = null;
      showConfirm(false); poll();
    } catch (e) {
      showConfirm(true); err.hidden = false;
    } finally { yes.disabled = false; }
  });

  // ---------- header ----------
  function renderDate() {
    const d = new Date();
    setText($("date"), d.toLocaleDateString("th-TH", { weekday: "long", day: "numeric", month: "short" }));
    setText($("date-en"), d.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "short" }) + " · " + d.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }));
  }

  function setLive(state) {
    const el = $("live");
    if (el.className === "live " + state) return;
    el.className = "live " + state;
    const t = { ok: ["สด", "live"], down: ["ขาดการเชื่อมต่อ", "box not reachable, retrying"], wait: ["กำลังเชื่อมต่อ", "connecting"] }[state];
    $("live-th").textContent = t[0]; $("live-en").textContent = t[1];
  }

  // ---------- insight line ----------
  function renderInsight(students, flags) {
    const now = Date.now();
    const byGrade = groupByGrade(students);
    const lines = [];
    for (const [g, list] of byGrade) {
      const counts = new Map();
      for (const s of list) for (const k of s.stuck_on) {
        const c = counts.get(k.skill) || { k, n: 0 }; c.n++; counts.set(k.skill, c);
      }
      for (const { k, n } of counts.values()) lines.push({ g, n, of: list.length, k });
    }
    lines.sort((a, b) => b.n / b.of - a.n / a.of || b.n - a.n);
    const activeN = students.filter((s) => s.last_active && now - Date.parse(s.last_active) < ACTIVE_MS).length;
    setText($("active-count"), `${activeN} / ${students.length} คนเข้าเรียน`);

    const ask = flags ? `<div class="ask">${flags} คำถามรอครู<span class="en">${flags} question${flags > 1 ? "s" : ""} waiting for you</span></div>` : "";
    let html;
    if (!lines.length) {
      html = `<svg width="56" height="52" aria-hidden="true"><use href="#ele-happy"/></svg><div class="lines"><p class="lead">ยังไม่มีใครติดขัดตอนนี้<span class="en">Nobody is stuck right now. Khru Chang will flag a skill when a child gets it wrong.</span></p></div>${ask}`;
    } else {
      const [top, ...rest] = lines;
      const line = (l, cls) => `<p class="${cls}">${gradeTh(l.g)} · ${l.n} ใน ${l.of} คน ติดเรื่อง “${esc(l.k.label_th)}”<span class="en">${gradeEn(l.g)}: ${l.n} of ${l.of} stuck on ${esc(l.k.label_en)}</span></p>`;
      html = `<svg width="56" height="52" aria-hidden="true"><use href="#ele-happy"/></svg><div class="lines">${line(top, "lead")}${rest.slice(0, 3).map((l) => line(l, "more")).join("")}</div>${ask}`;
    }
    const el = $("insight");
    el.classList.toggle("calm", !lines.length);
    setHtml(el, "insight", html);
  }

  function groupByGrade(students) {
    const m = new Map();
    for (const s of [...students].sort((a, b) => a.grade - b.grade)) {
      if (!m.has(s.grade)) m.set(s.grade, []);
      m.get(s.grade).push(s);
    }
    return m;
  }

  // ---------- student tables ----------
  // Students with worksheets show their latest worksheet (or a count if it scrolled out of the
  // 50-item feed); only students without worksheets show their latest question.
  function studentRow(s, latestWs, latestAsk, now) {
    const a = ago(s.last_active, now);
    const n = num(s.attempts);
    const sum = (f) => `<span class="t">${esc(f.summary_th)}</span><span class="en">${esc(f.summary_en)}</span>`;
    const nowCell = n > 0
      ? (latestWs ? sum(latestWs) : `<span class="t">ส่งใบงาน ${n} ครั้ง</span><span class="en">${n} worksheet${n > 1 ? "s" : ""}</span>`)
      : latestAsk ? sum(latestAsk)
      : s.last_active ? `<span class="muted">อ่านบทเรียน</span><span class="en">reading the lesson</span>`
      : `<span class="muted">ยังไม่เริ่ม</span><span class="en">not started</span>`;
    let score = `<span class="muted">—</span>`;
    if (num(s.total) > 0) {
      const pct = Math.max(0, Math.min(100, Math.round((num(s.score) / num(s.total)) * 100)));
      score = `<span class="sc">${STAR}${num(s.score)}/${num(s.total)}<span class="bar"><i class="${pct < 60 ? "lo" : ""}" style="width:${pct}%"></i></span></span>`;
    }
    // D9: mastered skills are calm green chips, after (and distinct from) the terracotta stuck chips.
    const chips = s.stuck_on.map((k) => `<span class="stuck">${esc(k.label_th)}<span class="en">${esc(k.label_en)}</span></span>`)
      .concat(s.mastered.map((k) => `<span class="mast">${ico("ico-check")}<span>เก่งแล้ว: <span class="nw">${esc(k.label_th)}</span><span class="en">mastered: ${esc(k.label_en)}</span></span></span>`))
      // D13: coding puzzles solved (distinct levels)
      .concat(s.coding_solved > 0 ? [`<span class="codec">${ico("ico-route")}<span>ช้างหาทาง <span class="nw">${s.coding_solved} ด่าน</span><span class="en">coding: ${s.coding_solved} level${s.coding_solved === 1 ? "" : "s"}</span></span></span>`] : []);
    const stuck = chips.length ? `<div class="chips">${chips.join("")}</div>`
      : s.attempts ? `<span class="ok-chip">ไม่มี<span class="en-inline">none</span></span>` : `<span class="muted">—</span>`;
    const hl = HOME_LANG[s.home_lang];
    const tag = hl ? `<span class="hl">${hl[0]}<span class="en-inline">${hl[1]}</span></span>` : "";
    return `<td><div class="nm"><span class="av">${avatar(s.avatar, s.name, 40)}</span><span><b>${esc(s.name)}</b><span class="en">${esc(s.name_en)}</span>${tag}</span></div></td>
<td class="now">${nowCell}</td>
<td>${score}</td>
<td><span class="num">${n}</span></td>
<td>${esc(a.th)}<span class="en">${esc(a.en)}</span></td>
<td>${stuck}</td>`;
  }

  function renderGrades(students, feed) {
    const now = Date.now();
    const latestWs = new Map(), latestAsk = new Map();
    for (const f of feed) {
      const m = f.kind === "worksheet" || f.kind === "practice" ? latestWs : latestAsk;
      if (!m.has(f.student_id)) m.set(f.student_id, f);
    }
    const root = $("grades");
    const byGrade = groupByGrade(students);
    const wanted = [...byGrade.keys()].map((g) => "g" + g);

    // Build/keep one <section> per grade, in order.
    for (const el of [...root.children]) if (!wanted.includes(el.id)) {
      prevHtml.delete("gh" + el.id.slice(1));
      for (const tr of el.querySelectorAll("tbody tr")) { prevHtml.delete(tr.id); prevStudent.delete(tr.id.slice(1)); }
      el.remove();
    }
    let prevEl = null;
    for (const [g, list] of byGrade) {
      let sec = $("g" + g);
      if (!sec) {
        sec = document.createElement("section");
        sec.className = "grade"; sec.id = "g" + g; prevHtml.delete("gh" + g);
        sec.innerHTML = `<div class="grade-h"></div><table><colgroup><col class="c-name"><col class="c-now"><col class="c-score"><col class="c-att"><col class="c-last"><col class="c-stuck"></colgroup>
<thead><tr><th>นักเรียน<span class="en-inline">student</span></th><th>ล่าสุด<span class="en-inline">latest</span></th><th>คะแนน<span class="en-inline">score</span></th><th>ใบงาน<span class="en-inline">sent</span></th><th>เห็นล่าสุด<span class="en-inline">seen</span></th><th>ติด · เก่งแล้ว<span class="en-inline">stuck · mastered</span></th></tr></thead><tbody></tbody></table>`;
      }
      if (prevEl ? prevEl.nextSibling !== sec : root.firstChild !== sec) root.insertBefore(sec, prevEl ? prevEl.nextSibling : root.firstChild);
      prevEl = sec;

      const t = topics[g] || [];
      const topic = t.length ? `<span class="topic">${esc(t[0].th)}<span class="en-inline">${esc(t[0].en)}</span>${t.length > 1 ? ` <span class="muted">+${t.length - 1}</span>` : ""}</span>` : "";
      setHtml(sec.querySelector(".grade-h"), "gh" + g,
        `<h3>${gradeTh(g)}<span class="en-inline">${gradeEn(g)}</span></h3>${topic}<span class="cnt">${list.length} คน<span class="en-inline">${list.length === 1 ? "child" : "children"}</span></span>`);

      const tbody = sec.querySelector("tbody");
      const ids = list.map((s) => "r" + s.id);
      for (const tr of [...tbody.children]) if (!ids.includes(tr.id)) { prevHtml.delete(tr.id); prevStudent.delete(tr.id.slice(1)); tr.remove(); }
      list.forEach((s, i) => {
        let tr = $("r" + s.id);
        if (!tr) { tr = document.createElement("tr"); tr.id = "r" + s.id; prevHtml.delete("r" + s.id); }
        if (tbody.children[i] !== tr) tbody.insertBefore(tr, tbody.children[i] || null);
        setHtml(tr, "r" + s.id, studentRow(s, latestWs.get(s.id), latestAsk.get(s.id), now));
        const sig = s.attempts + "|" + s.last_active;
        if (prevStudent.has(s.id) && prevStudent.get(s.id) !== sig) {
          tr.classList.remove("flash"); void tr.offsetWidth; tr.classList.add("flash");
        }
        prevStudent.set(s.id, sig);
      });
    }
  }

  // ---------- feed ----------
  // D5: a flagged question gets a reply box; once answered it unpins and shows the reply.
  const drafts = new Map(); // feed id -> unsent reply text, survives re-renders
  const replyForm = (f) => `<form class="reply-form" data-reply="${esc(f.id)}">
      <input name="answer" type="text" autocomplete="off" required placeholder="${replyPh()}" aria-label="คำตอบของครู (teacher's reply)">
      <button class="send" type="submit">ส่ง<span class="en-inline">Send</span></button>
      <span class="err" role="alert" hidden>ส่งไม่สำเร็จ<span class="en-inline">not sent, try again</span></span></form>`;
  const replyShown = (f) => `<div class="reply-done"><span class="rl">ครูตอบแล้ว<span class="en-inline">you replied</span></span>${esc(f.reply_th)}${f.reply_en && f.reply_en !== f.reply_th ? `<span class="en">${esc(f.reply_en)}</span>` : ""}</div>`;

  function feedItem(f, av, pinned) {
    const done = f.kind === "flagged" && f.answered;
    const k = done ? ANSWERED : f.wiki != null ? WIKI : KINDS[f.kind] || [f.kind, f.kind];
    const icon = f.wiki != null ? ico("ico-book") : f.kind === "practice" ? ico("ico-target") : f.kind === "coding" ? ico("ico-route") : "";
    const star = f.star ? STAR : "";
    const src = f.wiki ? `<span class="src">${ico("ico-book")}<span>${esc(f.wiki)}<span class="en-inline">Wikipedia article</span></span></span>` : "";
    const open = f.kind === "flagged" && !f.answered;
    const body = pinned
      ? `<div class="flagbox"><div class="qt">${esc(f.summary_th)}</div><span class="en">${esc(f.summary_en)}</span>
         ${open ? replyForm(f) : ""}<button class="seen" type="button" data-seen="${esc(f.id)}">รับทราบ<span class="en-inline">got it</span></button></div>`
      : `<div class="sum">${esc(f.summary_th)}${star}<span class="en">${esc(f.summary_en)}</span>${src}</div>${f.answered ? replyShown(f) : open ? replyForm(f) : ""}`;
    return `<time datetime="${esc(f.time)}">${hhmm(f.time)}</time><span class="av">${avatar(av, f.student_name, 32)}</span>
<div><span class="who">${esc(f.student_name)}</span> <span class="kind${done ? " calm" : ""}${icon ? " k-" + (f.wiki != null ? "wiki" : f.kind) : ""}">${icon}${k[0]}<span class="en-inline">${k[1]}</span></span>${body}</div>`;
  }

  function renderFeed(feed, students) {
    const avatars = new Map(students.map((s) => [s.id, s.avatar]));
    const pinned = feed.filter((f) => f.needs_teacher && !seen.has(f.id));
    const rest = feed.filter((f) => !(f.needs_teacher && !seen.has(f.id)));
    const ordered = [...pinned, ...rest];
    const ol = $("feed");

    const badge = $("flag-count");
    if (badge.hidden !== !pinned.length) badge.hidden = !pinned.length;
    setHtml(badge, "badge", `${pinned.length} รอครู<span class="en-inline">waiting</span>`);

    if (!ordered.length) {
      for (const li of ol.children) if (li.id) prevHtml.delete(li.id);
      setHtml(ol, "feed-empty", `<li class="empty"><svg width="64" height="60" aria-hidden="true"><use href="#ele-happy"/></svg>ยังไม่มีความเคลื่อนไหว<span class="en">No activity yet. Questions and worksheets from the children show up here as they happen.</span></li>`);
      knownFeed = new Set();
      return;
    }
    prevHtml.delete("feed-empty");
    const empty = ol.querySelector(".empty"); if (empty) empty.remove();

    const ids = ordered.map((f) => "f" + f.id);
    for (const li of [...ol.children]) if (!ids.includes(li.id)) { prevHtml.delete(li.id); li.remove(); }
    const firstRender = knownFeed === null;
    ordered.forEach((f, i) => {
      const isPinned = i < pinned.length;
      let li = $("f" + f.id);
      if (!li) {
        li = document.createElement("li"); li.id = "f" + f.id; prevHtml.delete("f" + f.id);
        if (!firstRender && !knownFeed.has(f.id)) li.classList.add("new");
      }
      li.classList.toggle("flag", isPinned);
      if (ol.children[i] !== li) ol.insertBefore(li, ol.children[i] || null);
      if (setHtml(li, "f" + f.id, feedItem(f, avatars.get(f.student_id), isPinned))) {
        const inp = li.querySelector(".reply-form input");
        if (inp && drafts.has(f.id)) inp.value = drafts.get(f.id);
      }
    });
    knownFeed = new Set(feed.map((f) => f.id));
  }

  $("feed").addEventListener("click", (e) => {
    const b = e.target.closest("[data-seen]");
    if (!b) return;
    seen.add(b.dataset.seen);
    store.set("kc.seenFlags", [...seen].slice(-200));
    if (last.dash) render();
  });

  $("feed").addEventListener("input", (e) => {
    const form = e.target.closest("[data-reply]");
    if (form) drafts.set(form.dataset.reply, e.target.value);
  });
  $("feed").addEventListener("submit", async (e) => {
    const form = e.target.closest("[data-reply]");
    if (!form) return;
    e.preventDefault();
    const text = form.elements.answer.value.trim(), btn = form.querySelector(".send"), err = form.querySelector(".err");
    if (!text) return;
    // D5: Thai or English, no translation. Thai goes as answer_th (spoken on the phone); English-only
    // text goes as both, so the child sees it as typed (and the box makes no audio for it).
    const body = /[฀-๿]/.test(text) ? { question_id: form.dataset.reply, answer_th: text }
      : { question_id: form.dataset.reply, answer_th: text, answer_en: text };
    btn.disabled = true; err.hidden = true;
    try {
      const r = await teacherPost("/api/teacher/reply", body, 10000, $("feed").parentNode, $("feed"));
      if (!r.ok) throw new Error(r.status);
      drafts.delete(form.dataset.reply);
      poll();
    } catch { err.hidden = false; btn.disabled = false; }
  });

  // ---------- teacher's briefing (D10) ----------
  // GET /api/briefing takes 3–6 s on the box (the small model writes it), so it loads once on open
  // and on Refresh only. A failed refresh keeps the last good briefing and says so.
  let lastBrief = null, briefBusy = false;
  const BRIEF_SRC = {
    llm: ["เขียนโดยโมเดลในกล่อง ตรวจชื่อและตัวเลขด้วยโค้ดแล้ว", "written by the box's model, names and numbers checked by code"],
    template: ["สรุปจากแบบฟอร์มสำเร็จรูป", "template, filled in by code"],
  };
  const thinkingEle = `<span class="brief-think" aria-hidden="true"><svg width="54" height="50"><use href="#ele-happy"/></svg><i></i><i></i><i></i></span>`;

  function personOf(id) {
    const fromDash = last.dash && last.dash.students.find((s) => s.id === id);
    return fromDash || roster[id] || { name: id, name_en: "", avatar: "" };
  }

  function renderBrief(b, note) {
    const src = BRIEF_SRC[b.source] || BRIEF_SRC.template;
    const at = b.generated_at && !Number.isNaN(Date.parse(b.generated_at)) ? hhmm(b.generated_at) : "";
    setHtml($("brief-meta"), "brief-meta", `${esc(src[0])}${at ? ` · ${at}` : ""}<span class="en">${esc(src[1])}${at ? ` · at ${at}` : ""}</span>`);
    const groups = (Array.isArray(b.groups) ? b.groups : []).filter(Boolean).map((g) => {
      const kids = (Array.isArray(g.students) ? g.students : []).map((id) => {
        const p = personOf(str(id));
        return `<span class="bkid"><span class="av">${avatar(p.avatar, p.name, 28)}</span><span>${esc(p.name)}<span class="en">${esc(p.name_en)}</span></span></span>`;
      }).join("");
      return `<li class="bgroup"><div class="bskill"><span class="stuck">${esc(g.label_th)}<span class="en">${esc(g.label_en)}</span></span><span class="bn">${(g.students || []).length} คน<span class="en-inline">${(g.students || []).length === 1 ? "child" : "children"}</span></span></div>
<div class="bkids">${kids}</div><p class="bsug">${esc(g.suggestion_th)}<span class="en">${esc(g.suggestion_en)}</span></p></li>`;
    }).join("");
    const q = num(b.questions_waiting);
    const qLine = q ? `<p class="bq">${q} คำถามรอครูตอบ<span class="en-inline">${q} question${q > 1 ? "s" : ""} waiting for you, in the activity feed</span></p>` : "";
    const err = note ? `<p class="berr" role="alert">${note}</p>` : "";
    setHtml($("brief-body"), "brief-body", `${err}<p class="btext">${esc(b.text_th)}<span class="en">${esc(b.text_en)}</span></p>${qLine}${groups ? `<ul class="bgroups">${groups}</ul>` : ""}`);
  }

  async function loadBrief() {
    if (briefBusy) return;
    briefBusy = true;
    const btn = $("brief-btn"); btn.disabled = true;
    $("brief").classList.add("busy");
    setHtml($("brief-body"), "brief-body", `<div class="brief-wait">${thinkingEle}<span>ครูช้างกำลังคิดสรุปให้ครู…<span class="en">Khru Chang is writing your briefing. This takes a few seconds.</span></span></div>`);
    try {
      const r = await fetch("/api/briefing", { cache: "no-store", signal: AbortSignal.timeout(30000) });
      if (!r.ok) throw new Error(r.status);
      const b = await r.json();
      if (!b || typeof b.text_th !== "string") throw new Error("bad briefing");
      lastBrief = b; renderBrief(b);
    } catch {
      const msg = `ทำสรุปไม่สำเร็จ ลองกด “ทำสรุปใหม่” อีกครั้ง<span class="en">Couldn't make the briefing. Try Refresh again.</span>`;
      if (lastBrief) renderBrief(lastBrief, msg + `<span class="en">Showing the last briefing.</span>`);
      else { setHtml($("brief-meta"), "brief-meta", ""); setHtml($("brief-body"), "brief-body", `<p class="berr" role="alert">${msg}</p>`); }
    } finally {
      briefBusy = false; btn.disabled = false; $("brief").classList.remove("busy");
    }
  }
  $("brief-btn").addEventListener("click", loadBrief);

  // ---------- box mirror ----------
  function renderBox(b) {
    const mood = MOODS[b.mood] ? b.mood : "idle";
    const use = $("oled-use");
    if (use.getAttribute("href") !== "#oled-" + mood) use.setAttribute("href", "#oled-" + mood);
    const put = (id, v) => { const el = $(id); const t = v || " "; if (el.textContent !== t) el.textContent = t; };
    put("l1", b.line1);
    // The OLED draws a star glyph; the mirror swaps the emoji for the drawn star.
    const l2 = String(b.line2 || "");
    setHtml($("l2"), "l2", l2 ? esc(l2).replace(/\u2B50\uFE0F?\s*/g, STAR.replace("var(--turmeric)", "#dfe9ff")) : "&nbsp;");
    put("box-en", boxEn(b.line1, b.line2)); put("wifi", b.wifi && !String(b.line2 || "").includes(b.wifi) ? "WiFi: " + b.wifi : "");
    put("mood-th", MOODS[mood][0]); put("mood-en", MOODS[mood][1]);
    // Live 3D box (box3d.js, loads as a module after this script); the 2D mirror above stays current as its fallback.
    window.KCBoxState = b;
    if (window.KCBox3D) window.KCBox3D.update(b);
  }

  // ---------- poll ----------
  function render() {
    const d = last.dash;
    const flags = d.feed.filter((f) => f.needs_teacher && !seen.has(f.id)).length;
    renderInsight(d.students, flags);
    renderGrades(d.students, d.feed);
    renderFeed(d.feed, d.students);
  }

  // Coerce API data so a missing or null field can't break rendering.
  function num(v) { const n = Number(v); return Number.isFinite(n) ? n : 0; }
  const str = (v) => (v == null ? "" : String(v));
  function normalize(d) {
    const students = (Array.isArray(d && d.students) ? d.students : []).filter(Boolean).map((s) => ({
      id: str(s.id), name: str(s.name), name_en: str(s.name_en), avatar: str(s.avatar),
      grade: num(s.grade) || 1, attempts: num(s.attempts), score: num(s.score), total: num(s.total),
      last_active: s.last_active || null,
      home_lang: str(s.home_lang || homeLang[str(s.id)] || "th"),
      coding_solved: num(s.coding_solved), // D13
      mastered: (Array.isArray(s.mastered) ? s.mastered : []).filter(Boolean)
        .map((k) => ({ skill: str(k.skill), label_th: str(k.label_th), label_en: str(k.label_en) })),
      stuck_on: (Array.isArray(s.stuck_on) ? s.stuck_on : []).filter(Boolean)
        .map((k) => ({ skill: str(k.skill), label_th: str(k.label_th), label_en: str(k.label_en) })),
    }));
    const feed = (Array.isArray(d && d.feed) ? d.feed : []).filter((f) => f && f.id != null).map((f) => ({
      id: str(f.id), time: f.time || new Date().toISOString(), student_id: str(f.student_id),
      student_name: str(f.student_name), kind: str(f.kind), summary_th: str(f.summary_th),
      summary_en: str(f.summary_en), needs_teacher: !!f.needs_teacher,
      answered: !!f.answered, reply_th: str(f.reply_th), reply_en: str(f.reply_en),
    }));
    // Once answered, the backend's "Needs you: …" summary is stale (feed and the "latest" column).
    for (const f of feed) if (f.answered) f.summary_en = f.summary_en.replace(/^Needs you:\s*/, "");
    const rawFeed = new Map((Array.isArray(d && d.feed) ? d.feed : []).filter(Boolean).map((x) => [str(x.id), x]));
    for (const f of feed) {
      // D7: encyclopedia answers. Use source/source_title if the feed ever carries them; today the
      // backend appends "(ตอบจากวิกิพีเดีย: …)" / ", answered from Wikipedia: …" to the summaries.
      const raw = rawFeed.get(f.id) || {};
      const mEn = /,\s*answered from Wikipedia:\s*(.*)$/.exec(f.summary_en);
      const mTh = /\s*\(ตอบจากวิกิพีเดีย:\s*(.*)\)$/.exec(f.summary_th);
      f.wiki = raw.source === "encyclopedia" ? str(raw.source_title) : mEn ? mEn[1] : mTh ? mTh[1] : null;
      if (mEn) f.summary_en = f.summary_en.slice(0, mEn.index);
      if (mTh) f.summary_th = f.summary_th.slice(0, mTh.index);
      // No emoji on the dashboard: the practice "mastered" star is drawn as SVG instead.
      f.star = /\u2B50/.test(f.summary_th + f.summary_en);
      f.summary_th = f.summary_th.replace(/\s*\u2B50\uFE0F?/g, "");
      f.summary_en = f.summary_en.replace(/\s*\u2B50\uFE0F?/g, "");
    }
    return { students, feed };
  }

  async function getJson(url) {
    const r = await fetch(url, { cache: "no-store", signal: AbortSignal.timeout(5000) });
    if (!r.ok) throw new Error(url + " " + r.status);
    return r.json();
  }

  let timer, inflight = false;
  async function poll() {
    clearTimeout(timer);
    if (inflight) return;
    inflight = true;
    let data = null;
    try {
      data = await Promise.all([getJson("/api/dashboard"), getJson("/api/box")]);
      setLive("ok");
    } catch (e) {
      setLive("down"); // network error, HTTP error, or the 5 s timeout
    }
    inflight = false;
    if (data) {
      last = { dash: normalize(data[0]), box: data[1] || {} };
      try { render(); } catch (e) { console.error("dashboard render failed", e); }
      try { renderBox(last.box); } catch (e) { console.error("box render failed", e); }
    }
    renderDate();
    timer = setTimeout(poll, POLL_MS);
  }

  async function loadTopics() {
    try {
      const lessons = await getJson("/api/lessons");
      topics = {};
      for (const l of lessons) (topics[l.grade] ||= []).push({ th: l.title_th, en: l.title_en });
      if (last.dash) render();
    } catch { setTimeout(loadTopics, 5000); }
  }
  async function loadStudents() { // D8 home_lang; normalize() picks it up on the next poll
    try {
      for (const s of await getJson("/api/students")) {
        homeLang[str(s.id)] = str(s.home_lang || "th");
        roster[str(s.id)] = { name: str(s.name), name_en: str(s.name_en), avatar: str(s.avatar) };
      }
      if (lastBrief) renderBrief(lastBrief);
    } catch { setTimeout(loadStudents, 5000); }
  }

  // ---------- D15 family codes ----------
  // GET /api/family/codes is teacher-only: same X-Teacher-Key + inline 401 prompt as reply/reset.
  async function teacherGet(url, timeoutMs, parent, before) {
    for (;;) {
      const key = getKey() || keyMemo;
      const r = await fetch(url, { headers: key ? { "X-Teacher-Key": key } : {}, signal: AbortSignal.timeout(timeoutMs) });
      if (r.status !== 401) return r;
      const entered = await askKey(parent, before, !!key);
      if (entered === null) return r;
      keyMemo = entered; setKey(entered);
    }
  }
  // The QR comes from the box as an SVG string: keep only the <svg> element, drop scripts/handlers.
  function safeSvg(s) {
    const m = /<svg[\s\S]*<\/svg>/i.exec(String(s || ""));
    if (!m) return "";
    return m[0].replace(/<script[\s\S]*?<\/script>/gi, "").replace(/\son\w+\s*=\s*("[^"]*"|'[^']*')/gi, "");
  }
  const fam = $("fam"), famBody = $("fam-body"), famBig = $("fam-big");
  let famCodes = null;
  function famClose() { fam.hidden = true; famBig.hidden = true; document.body.classList.remove("fam-on"); $("fam-btn").focus(); }
  function famRender() {
    if (!famCodes) return;
    const byGrade = new Map();
    for (const c of famCodes) (byGrade.get(c.grade) || byGrade.set(c.grade, []).get(c.grade)).push(c);
    famBody.innerHTML = [...byGrade.keys()].sort((a, b) => a - b).map((g) => `
      <section class="fam-grade"><h3>${gradeTh(g)}<span class="en-inline">${gradeEn(g)}</span></h3>
        <div class="fam-grid">${byGrade.get(g).map((c) => {
          const r = roster[str(c.student_id)] || {};
          return `<div class="fam-kid">
            <div class="fk-who">${avatar(r.avatar, c.name, 36)}<b>${esc(c.name)}</b><span class="en">${esc(c.name_en)}</span></div>
            <div class="fk-qr">${safeSvg(c.qr_svg)}</div>
            <div class="fk-code" aria-label="code">${esc(c.code)}</div>
            <button class="ghost fk-big" type="button" data-big="${esc(c.student_id)}">ขยาย<span class="en-inline">show big</span></button>
          </div>`; }).join("")}</div></section>`).join("");
  }
  function famShowBig(id) {
    const c = (famCodes || []).find((x) => str(x.student_id) === id);
    if (!c) return;
    const r = roster[str(c.student_id)] || {};
    famBig.innerHTML = `<div class="fb-card">
      <div class="fb-who">${avatar(r.avatar, c.name, 56)}<div><b>${esc(c.name)}</b><span class="en">${esc(c.name_en)} · ${gradeEn(c.grade)}</span></div></div>
      <div class="fb-qr">${safeSvg(c.qr_svg)}</div>
      <div class="fb-code">รหัสครอบครัว<b>${esc(c.code)}</b><span class="en">family code</span></div>
      <div class="fb-url">${esc(c.url)}</div>
      <button class="send" type="button" id="fb-close">กลับ<span class="en-inline">back</span></button></div>`;
    famBig.hidden = false;
    $("fb-close").focus();
  }
  async function famOpen() {
    fam.hidden = false; document.body.classList.add("fam-on");
    famBody.innerHTML = `<p class="fam-wait">กำลังโหลด…<span class="en-inline">loading…</span></p>`;
    $("fam-close").focus();
    try {
      const r = await teacherGet("/api/family/codes", 10000, famBody, null);
      if (r.status === 401) { famBody.innerHTML = `<p class="fam-wait">ต้องใช้รหัสครู<span class="en-inline">teacher key needed</span></p>`; return; }
      if (!r.ok) throw new Error(r.status);
      famCodes = await r.json();
      famRender();
    } catch {
      famBody.innerHTML = `<p class="fam-wait err">โหลดรหัสไม่สำเร็จ ลองใหม่<span class="en-inline">couldn't load the codes, try again</span></p>`;
    }
  }
  $("fam-btn").addEventListener("click", famOpen);
  $("fam-close").addEventListener("click", famClose);
  $("fam-print").addEventListener("click", () => window.print());
  fam.addEventListener("click", (e) => {
    const big = e.target.closest("[data-big]");
    if (big) famShowBig(big.dataset.big);
    else if (e.target.closest("#fb-close")) { famBig.hidden = true; famBody.querySelector(`[data-big]`)?.focus(); }
    else if (e.target === fam) famClose();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || fam.hidden) return;
    if (!famBig.hidden) famBig.hidden = true; else famClose();
  });

  setLive("wait");
  renderDate();
  loadTopics();
  loadStudents();
  poll();
  loadBrief();
})();
