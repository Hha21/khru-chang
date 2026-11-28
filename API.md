# Khru Chang: API contract (Harry ↔ Patrick)

This file is the boundary between the two halves of the project. If something here is unclear, fix this file first and then the code.

## 1. Who owns what

| | Owner | Lives in |
|---|---|---|
| Backend: API, AI pipeline (vision, marking, LLM, TTS), OLED displays, storage, Jetson setup | **Harry** | `backend/`, `tools/` |
| Kids' app (mobile web) | **Patrick** | `frontend/kid/` |
| Teacher dashboard | **Patrick** | `frontend/teacher/` |
| Lesson packs + class roster (content, written with GPT) | **Patrick** writes, Harry's backend reads | `content/` |
| Paper worksheets (design, print or handwrite) | **Patrick**, following the rules in §6 | – |
| This contract, and the mock that follows it | **Both** agree on changes; **Harry** keeps the mock in sync | `API.md`, `backend/mock.py` |

**Change rule:** adding an optional field is fine at any time; just tell the other person. Renaming or removing a field, or changing its type, needs both of you to agree **before** the code changes.

## 2. Conventions

- **One origin.** The backend serves both frontends and the API, so the frontends use **relative URLs** (`/api/...`, `/audio/...`). No hostnames in frontend code.
  - `/` → `frontend/kid/index.html`
  - `/teacher/` → `frontend/teacher/index.html`
  - Plain HTML/CSS/JS, no build step needed. If you use a bundler, commit the built files into those folders.
- **Where it runs:**
  - Mock, on your own laptop: `http://localhost:8000` (see §8)
  - Jetson, from Harry's laptop over USB-C: `http://192.168.55.1:8000`
  - Jetson, from phones on the box's WiFi "KhruChang": `http://10.42.0.1:8000`
- **CORS** is open (`*`), so a frontend dev server on another port also works.
- **JSON** is UTF-8, and Thai text is sent as-is. IDs are strings. Times are ISO 8601 with a timezone, e.g. `2026-11-28T13:05:12+00:00`.
- **Grades** are integers 1–9: 1–6 mean ป.1–ป.6 (Prathom 1–6), 7–9 mean ม.1–ม.3 (Mattayom 1–3, taught at small "ขยายโอกาส" opportunity-expansion schools). See decision D1 in §9.
- **Every text the box writes comes in Thai and English** (`*_th`, `*_en`). Children see Thai. English is for the demo subtitles on the dashboard.
- **It's slow on purpose.** `/api/ask` takes about 2–5 s and `/api/worksheet` about 5–20 s on the Jetson. The mock waits for a similar time. Show a "thinking" state, ideally the elephant thinking, and use a **60 s** timeout.
- **Errors** use an HTTP 4xx/5xx status with this body:
  ```json
  {"detail": {"code": "student_not_found", "message_en": "Unknown student", "message_th": "ไม่พบชื่อนักเรียน"}}
  ```
  Requests that don't match the schema return FastAPI's standard 422 (`{"detail": [ ... ]}`).
- **`mood`** is always one of `idle | listening | thinking | happy | encouraging`. The box shows it on OLED A, and the frontend can show the same elephant.

## 3. Endpoints

| Method + path | Used by | Purpose |
|---|---|---|
| `GET /api/health` | both | Is the box up, and is it the mock? |
| `GET /api/students` | kid | Class roster for the "who are you?" screen |
| `GET /api/lessons?grade=2` | kid | Lessons for a grade (`grade` is optional) |
| `GET /api/lessons/{id}` | kid | One lesson: text, suggested questions, worksheet (without answers) |
| `POST /api/ask` | kid | Ask about the lesson |
| `POST /api/worksheet` | kid | Upload a worksheet photo and get it marked and explained |
| `GET /api/dashboard` | teacher | Students, what they're stuck on, activity feed. Poll every 2 s. |
| `GET /api/box` | teacher | What the two OLEDs show right now (an on-screen copy) |
| `POST /api/teacher/reply` | teacher | Answer a flagged (out-of-scope) question (D5) |
| `GET /api/replies?student_id=s01` | kid | The teacher's answers to this child's questions (D5). Poll every 4 s on a lesson screen. |
| `POST /api/reset` | teacher | Demo only: clear all attempts and the feed |
| `GET /audio/{id}.wav` | kid, teacher | Spoken Thai for an answer |

### `GET /api/health`
```json
{"ok": true, "mock": true, "model": "gemma4:e2b-it-qat", "tts": true, "version": "0.1.0"}
```

### `GET /api/students`
```json
[
  {"id": "s01", "name": "ฟ้า", "name_en": "Fah", "grade": 2, "avatar": "🐘"},
  {"id": "s02", "name": "ต้น", "name_en": "Ton", "grade": 2, "avatar": "🐯"}
]
```

### `GET /api/lessons?grade=2`
```json
[
  {"id": "p2-math-add-carry", "grade": 2, "subject": "math",
   "title_th": "การบวกเลขสองหลักที่มีการทด", "title_en": "Adding two-digit numbers with carrying",
   "has_worksheet": true}
]
```
`subject` is one of `math | science | thai | english`.

### `GET /api/lessons/{id}`
```json
{
  "id": "p2-math-add-carry", "grade": 2, "subject": "math",
  "title_th": "การบวกเลขสองหลักที่มีการทด", "title_en": "Adding two-digit numbers with carrying",
  "text_th": "…lesson text…", "text_en": "…",
  "suggested_questions": [{"th": "ทำไมต้องทด", "en": "Why do we carry?"}],
  "worksheet": {"id": "ws-p2-add-1", "title_th": "ใบงานที่ 1 การบวกมีทด", "title_en": "Worksheet 1: adding with carrying",
                "items": [{"n": 1, "question": "27 + 15"}, {"n": 2, "question": "38 + 24"}]}
}
```
`worksheet` is `null` if the lesson has none. **Answers are never sent to the kid app.**

Multiple-choice items (D6) have `"type": "choice"` (maths items may send `"type": "math"`, the default) and also carry the Thai question in `question`:
```json
{"n": 1, "type": "choice", "question": "พืชใช้ส่วนไหนดูดน้ำจากดิน",
 "question_th": "พืชใช้ส่วนไหนดูดน้ำจากดิน", "question_en": "Which part does a plant use to take up water from the soil?",
 "options": [{"key": "ก", "th": "ใบ", "en": "leaves"}, {"key": "ข", "th": "ราก", "en": "roots"}, {"key": "ค", "th": "ดอก", "en": "flowers"}]}
```

### `POST /api/ask`
Request (JSON):
```json
{"student_id": "s01", "lesson_id": "p2-math-add-carry", "question": "ทำไมต้องทด"}
```
Response:
```json
{
  "id": "a_7f3c", "in_scope": true,
  "answer_th": "เพราะหลักหน่วยใส่ได้แค่ 9 ถ้าบวกแล้วได้ 10 ขึ้นไป ต้องทด 1 ไปที่หลักสิบจ้ะ",
  "answer_en": "Because the ones place only holds up to 9. If the sum is 10 or more, we carry 1 to the tens place.",
  "audio_url": "/audio/a_7f3c.wav", "mood": "happy", "seconds": 2.4
}
```
- `in_scope: false` means the lesson doesn't cover the question. The answer is then a kind "ask your teacher" (ลองถามครูนะ), the `mood` is `encouraging`, and the question shows up in the teacher's feed with `needs_teacher: true`.
- `audio_url` can be `null` if text-to-speech is off or failed. In that case, hide the play button.

### `POST /api/worksheet`
Request (`multipart/form-data`):

| Field | Type | Notes |
|---|---|---|
| `student_id` | text | |
| `lesson_id` | text | The lesson whose worksheet this is |
| `photo` | file | JPEG or PNG. **Resize in the browser before uploading:** longest side ≤ 1280 px, JPEG quality about 0.85 (aim for under 1 MB). The server accepts up to 10 MB and resizes anyway, but smaller is faster and protects the Jetson's memory. |

Response:
```json
{
  "id": "w_19ab", "status": "ok",
  "items": [
    {"n": 1, "question": "27 + 15", "child_answer": "32", "correct_answer": "42", "correct": false,
     "error_type": "forgot_carry",
     "explanation_th": "7 บวก 5 ได้ 12 เขียน 2 แล้วทด 1 ไปหลักสิบ หลักสิบเป็น 2 + 1 + 1 = 4 คำตอบคือ 42 จ้ะ",
     "explanation_en": "7 plus 5 is 12: write 2 and carry 1 to the tens. Tens: 2 + 1 + 1 = 4. The answer is 42."},
    {"n": 2, "question": "38 + 24", "child_answer": "62", "correct_answer": "62", "correct": true,
     "error_type": "none", "explanation_th": null, "explanation_en": null}
  ],
  "score": 4, "total": 5,
  "feedback_th": "เก่งมาก ถูก 4 ข้อจาก 5 ข้อ ข้อ 1 ลืมทดนิดเดียว ลองดูอีกทีนะ",
  "feedback_en": "Great work, 4 out of 5! In question 1 you just forgot to carry. Have another look.",
  "audio_url": "/audio/w_19ab.wav", "mood": "encouraging", "seconds": 6.1
}
```
- `status` is `ok` or `unclear`. When it's `unclear` (blurry photo, wrong page), `items` may be empty, `score`/`total` are `0`, and `feedback_*` asks the child to take the photo again.
- `child_answer` is `null` if the box was left blank or can't be read.
- Multiple-choice items (D6) add `"type": "choice"` and `question_en` (`question` is the Thai question). `child_answer` is the option key the child marked (`"ก"`…`"ง"`, or `null` if none, more than one, or unreadable), `correct_answer` is the right key, and `error_type` is `none`, `blank` or `wrong_choice`. A wrong choice's explanation names the right option and quotes one sentence of the lesson, e.g. `คำตอบที่ถูกคือ ข) ราก บทเรียนบอกว่า “พืชใช้รากดูดน้ำจากดิน” จ้ะ`. Maths items send `"type": "math"`.
- `error_type` is one of `none | forgot_carry | forgot_borrow | off_by_one | swapped_digits | wrong_operation | times_table | sign_error | blank | other` (`times_table` and `sign_error` added by D2; `wrong_choice` added by D6).
- `explanation_*` is `null` for correct items.

### `GET /api/dashboard`
```json
{
  "students": [
    {"id": "s01", "name": "ฟ้า", "name_en": "Fah", "grade": 2, "avatar": "🐘",
     "attempts": 3, "score": 4, "total": 5,
     "stuck_on": [{"skill": "carrying", "label_th": "การทด", "label_en": "carrying in addition"}],
     "last_active": "2026-11-28T13:05:12+00:00"}
  ],
  "feed": [
    {"id": "w_19ab", "time": "2026-11-28T13:05:12+00:00", "student_id": "s01", "student_name": "ฟ้า",
     "kind": "worksheet", "summary_th": "ใบงานที่ 1: ถูก 4/5", "summary_en": "Worksheet 1: 4/5, forgot to carry in Q1",
     "needs_teacher": false}
  ]
}
```
- `attempts` is the number of worksheets the student has submitted (questions don't count).
- `score`/`total` are from the student's **latest** worksheet (`0`/`0` if there isn't one yet).
- `stuck_on` lists skills the student got wrong more than once, or in their latest worksheet.
- `feed` is newest first, at most 50 entries. `kind` is one of `ask | worksheet | flagged`. `flagged` means an out-of-scope question for the teacher, with `needs_teacher: true`.
- Optional (D5): `answered` (default `false`), `reply_th`, `reply_en` (`null` until answered). Once the teacher replies through `POST /api/teacher/reply`, the flagged item has `needs_teacher: false`, `answered: true` and the reply text.

### `POST /api/teacher/reply`
Request (JSON). `question_id` is the `id` from `/api/ask` (the same as the flagged feed item's `id`); `answer_en` is optional. The teacher may type in Thai **or** English (D5, no translation): the dashboard sends Thai text as `answer_th`, and English-only text as both `answer_th` and `answer_en`, so the child sees it as typed.
```json
{"question_id": "a_7f3c", "answer_th": "ช้างกินหญ้า ใบไม้ และผลไม้จ้ะ", "answer_en": "Elephants eat grass, leaves and fruit."}
```
Response: `{"ok": true}`. It marks the feed item answered, sets the box mood to `happy`, and makes spoken Thai for the reply (mock: the chime) **only if `answer_th` contains Thai characters** (U+0E00–U+0E7F); otherwise `audio_url` is `null` and the kid app hides ▶.
- `404` `question_not_found` if the id isn't a flagged question (unknown, in scope, or cleared by `/api/reset`). `400` `empty_answer` if `answer_th` is blank.
- Replying again to the same question replaces the earlier reply (new `time` and `audio_url`).

### `GET /api/replies?student_id=s01`
Newest first. Empty list if there are none; `404` `student_not_found` for an unknown student.
```json
[
  {"question_id": "a_7f3c", "question": "ช้างกินอะไร",
   "answer_th": "ช้างกินหญ้า ใบไม้ และผลไม้จ้ะ", "answer_en": "Elephants eat grass, leaves and fruit.",
   "audio_url": "/audio/a_91d0.wav", "time": "2026-11-28T13:07:40+00:00"}
]
```
- `answer_en` and `audio_url` can be `null`. The kid app shows `answer_th` as a "ครูตอบแล้ว" bubble under the original question, with a ▶ button for the audio (no autoplay).

### `GET /api/box`
```json
{"mood": "thinking", "line1": "ป.2 คณิต", "line2": "⭐ 4/5", "wifi": "KhruChang", "updated_at": "2026-11-28T13:05:12+00:00"}
```
This is exactly what OLED A (`mood`) and OLED B (`line1`, `line2`) show. The dashboard can show a copy, which is also the fallback if the displays fail.

### `POST /api/reset`
No body. Returns `{"ok": true}`. Clears attempts, the feed and teacher replies, but keeps the roster and lessons.

### `GET /audio/{id}.wav`
Mono 16-bit WAV. **Browser autoplay:** phones block `audio.play()` unless it follows a tap. Either play inside the tap handler (create and `play()` an `Audio` element on the first tap to unlock it), or show a big ▶ button.

## 4. Lesson pack format (`content/lessons/*.json`, written by Patrick)

One file per lesson. The backend loads every file at startup.
```json
{
  "id": "p2-math-add-carry",
  "grade": 2,
  "subject": "math",
  "title_th": "การบวกเลขสองหลักที่มีการทด",
  "title_en": "Adding two-digit numbers with carrying",
  "text_th": "The lesson text the tutor answers from: 300–800 Thai characters, written for the grade.",
  "text_en": "English version (for subtitles and the GPT judge).",
  "suggested_questions": [{"th": "ทำไมต้องทด", "en": "Why do we carry?"}],
  "skills": [{"id": "carrying", "label_th": "การทด", "label_en": "carrying in addition"}],
  "worksheet": {
    "id": "ws-p2-add-1",
    "title_th": "ใบงานที่ 1 การบวกมีทด",
    "title_en": "Worksheet 1: adding with carrying",
    "items": [
      {"n": 1, "question": "27 + 15", "answer": "42", "skill": "carrying"},
      {"n": 2, "question": "38 + 24", "answer": "62", "skill": "carrying"}
    ]
  }
}
```
- `id` must be unique and match the file name (`p2-math-add-carry.json`).
- Each worksheet `skill` must be one of the lesson's `skills[].id`.
- Maths questions use Arabic digits in one of these forms (D2). The backend recomputes the answers and refuses to start if an `answer` is wrong.
  - `a + b`, `a - b` (the result may be negative from ม.1 up)
  - `a × b` (also accept `a x b` and `a * b`)
  - `a ÷ b` (also accept `a / b`), exact division only, so `answer` is a whole number
  - a linear equation in `x` with whole-number coefficients, e.g. `2x + 3 = 11` or `5x - 7 = 3x + 1`; `answer` is the value of `x` (here `"4"`), and the child may write `4` or `x = 4`
- **Multiple-choice items (D6)**, for science, Thai and English (maths items are unchanged; `type` defaults to `"math"`):
  ```json
  {"n": 1, "type": "choice",
   "question_th": "พืชใช้ส่วนไหนดูดน้ำจากดิน", "question_en": "Which part does a plant use to take up water from the soil?",
   "options": [{"key": "ก", "th": "ใบ", "en": "leaves"}, {"key": "ข", "th": "ราก", "en": "roots"}, {"key": "ค", "th": "ดอก", "en": "flowers"}],
   "answer": "ข", "skill": "plant-needs",
   "evidence_th": "พืชใช้รากดูดน้ำจากดิน", "evidence_en": "Plants take up water from the soil through their roots."}
  ```
  2–4 options keyed `ก ข ค ง` in that order; `answer` is one of the keys. `evidence_th` / `evidence_en` are copied word for word from `text_th` / `text_en`: the backend quotes them when a child picks the wrong option, so the explanation never says anything the lesson doesn't. The backend refuses to start if any of this doesn't hold.

## 5. Class roster (`content/students.json`, written by Patrick)
```json
[{"id": "s01", "name": "ฟ้า", "name_en": "Fah", "grade": 2, "avatar": "🐘"}]
```
Use made-up names only. Mix grades (e.g. ป.2, ป.4, ป.5) so the demo shows a multi-grade room.

## 6. Paper worksheet rules (so the model can read them)

- The worksheet `id` printed at the top right, e.g. `ws-p2-add-1`.
- One numbered question per line, large print: `1)  27 + 15 = [      ]`.
- At most 6 questions, a clear box for each answer, black on white, Arabic digits.
- Leave margins so a slightly crooked phone photo still contains the whole page.
- Multiple choice (D6): the question, then its options printed as `ก)` `ข)` `ค)` `ง)`, each with an empty circle in front. The child colours in (or marks) the circle of one option. `content/worksheets/build.py` prints both kinds.

## 7. Milestones

| By | Who | What |
|---|---|---|
| 12:20 | Harry | Mock running (`backend/`, `KC_MOCK=1`) and pushed; example content in `content/` |
| 13:30 | Harry | Real `/api/ask` and `/api/worksheet` on the Jetson; same contract, `"mock": false` |
| 13:30 | Patrick | Kids' app does the full flow against the mock: name → lesson → ask → photo → result + audio |
| 14:30 | Patrick | Dashboard working; both frontends tested against the Jetson |
| 15:00 | Both | Full demo run on the Jetson over the hotspot |

## 8. Running the mock (Patrick)

Needs Python 3.10+. From the repo root:
```bash
pip install -r requirements.txt          # or: uv pip install -r requirements.txt
KC_MOCK=1 uvicorn backend.app:app --reload --port 8000
```
Then open:
- `http://localhost:8000/`: the kids' app
- `http://localhost:8000/teacher/`: the dashboard
- `http://localhost:8000/docs`: interactive API docs generated from the code
- `http://localhost:8000/dev/`: a bare reference client that calls every endpoint. Copy the photo-resize and audio-unlock code from it.

The mock follows this contract exactly. It waits about 2 s for `/api/ask` and 4 s for `/api/worksheet` (set `KC_MOCK_DELAY=0.1` to speed it up), and the audio is a chime standing in for Thai speech. To exercise every path:
- **Out-of-scope question:** include "ช้าง" or "elephant" in the question.
- **Unclear photo:** upload any file under 10 KB.
- **Normal worksheet:** any larger photo. Question 1 comes back as a carrying (or borrowing) mistake (on a multiple-choice worksheet: the wrong option) and the rest correct. Submit twice for the same student and "stuck on" appears on the dashboard.

Run the tests with `pytest` (they cover the marking rules and the lesson-pack checks).

## 9. Decision log

| # | Date | Decided by | Decision | Status |
|---|---|---|---|---|
| D1 | 2026-11-28 | Patrick | Grades run 1–9 (ป.1–ม.3), not 1–6. Many small schools are opportunity-expansion schools that teach up to ม.3; pre-calculus is out of scope because these schools don't teach upper secondary. Content: at least 10 lessons over about 5 topics, maths from ป.1 adding up to ม.3 linear equations. | **Needs Harry's OK** (type unchanged, range widened) |
| D2 | 2026-11-28 | Patrick | Worksheet marking grows from `a ± b` to `×`, `÷` and linear equations in `x` (§4). New `error_type` values `times_table` (wrong product or quotient) and `sign_error` (sign slip when moving a term, or a negative result). Patrick's side opens the `backend/marking.py` + tests PR for Harry to review; until it merges, higher-grade worksheets keep to `a ± b`. | **Needs Harry's OK**; PR to follow |
| D3 | 2026-11-28 | Patrick | Frontend visual direction: "Picture book" (cream paper, indigo ink outlines, turmeric / terracotta / leaf green, a hand-drawn elephant). Reference: `design/mockups/a-picture-book.html`. Frontends ship with no external URLs (offline box): fonts self-hosted or from the system. | Decided |
| D4 | 2026-11-28 | Patrick | Patrick's work lands through PRs. After testing and Patrick's QC, either side may merge. | Decided |
| D5 | 2026-11-28 | Patrick | Teacher replies to flagged questions: the dashboard sends `POST /api/teacher/reply`, the kid app polls `GET /api/replies` and shows the answer under the question with ▶ audio (no autoplay). Additive only: two new endpoints and optional feed fields `answered`, `reply_th`, `reply_en`; nothing renamed or removed. Lives in `app.py`/`store.py` so mock and real mode share it. | Decided by Patrick; **Harry to review** (PR) |
| D6 | 2026-11-28 | Patrick | Marked worksheets for science, Thai and English through **multiple choice**, keeping "code marks, never the LLM": the reader reports which option key the child marked, `marking.py` compares it with `answer`, and a wrong choice's explanation names the right option and quotes the item's `evidence_*` sentence from the lesson. Additive only: optional item fields `type`, `question_th`, `question_en`, `options` (§3, §4), new `error_type` `wrong_choice`, paper rule in §6. | Decided by Patrick; **Harry to review** (PR) |
