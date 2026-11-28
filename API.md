# Khru Chang: API contract (Harry ↔ Patrick)

This file is the boundary between the two halves of the project. If something here is unclear, fix this file first and then the code.

## 1. Who owns what

| | Owner | Lives in |
|---|---|---|
| Backend: API, AI pipeline (vision, marking, LLM, TTS), OLED displays, storage, Jetson setup | **Harry** | `backend/`, `tools/` |
| Kids' app (mobile web) | **Patrick** | `frontend/kid/` |
| Teacher dashboard | **Patrick** | `frontend/teacher/` |
| Lesson packs + class roster (content, written with Claude Code) | **Patrick** writes, Harry's backend reads | `content/` |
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
- **It's slow on purpose.** Design estimates for UI timeouts, not measurements: `/api/ask` about 2–5 s and `/api/worksheet` about 5–20 s on the Jetson (the only speed measurements: the morning one in the plan §5, and one synthetic-photo run of the box reader at 3.3 s per sheet, f4ba629). The mock waits for a similar time. Show a "thinking" state, ideally the elephant thinking, and use a **60 s** timeout.
- **Errors** use an HTTP 4xx/5xx status with this body:
  ```json
  {"detail": {"code": "student_not_found", "message_en": "Unknown student", "message_th": "ไม่พบชื่อนักเรียน"}}
  ```
  Requests that don't match the schema return FastAPI's standard 422 (`{"detail": [ ... ]}`).
- **Hardening (D12), env vars, both off by default so the demo is unchanged:**
  - `KC_TEACHER_KEY`: when set, `POST /api/teacher/reply` and `POST /api/reset` need header `X-Teacher-Key: <key>`, else 401 `teacher_key_required`. These two are the only key-protected endpoints. `GET /api/dashboard` and `GET /api/briefing` (children's names, questions, scores) are readable by any device on the box's WiFi; the key is off by default. Protecting them too is a known gap (README, "Limits and roadmap").
  - `KC_KEEP_PHOTOS=1`: keep worksheet photos in `runtime/photos/` (benchmark data). Off: photos are marked in memory and never written, since worksheets carry the child's name.
  - Always on: photos must be JPEG/PNG (else 415 `not_an_image`) and ≤ 10 MB (413); `question`, `answer_th`, `answer_en` ≤ 300 chars and practice `answer` ≤ 20 (422); model errors return a generic message.
- **`mood`** is always one of `idle | listening | thinking | happy | encouraging | celebrate` (`celebrate` added by D11). The box shows it on OLED A, and the frontend can show the same elephant.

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
{"ok": true, "mock": true, "model": "gemma4:e2b-it-qat", "tts": true, "wiki": false, "version": "0.1.0"}
```
`wiki` is whether the offline Thai Wikipedia (D7) is usable: `libzim` installed and the ZIM file at `KC_WIKI` present. When it is `false`, every question the lesson doesn't cover goes to the teacher.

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
- A lesson whose worksheet is all multiple choice returns `400 use_tap_answers` (Thai message asks the child to tap the answers in the app): circles are not read from photos (D14); send those answers to `POST /api/worksheet/answers`.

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
- `feed` is newest first, at most 50 entries. `kind` is one of `ask | worksheet | flagged | practice | coding`. `flagged` means an out-of-scope question for the teacher, with `needs_teacher: true`.
- Optional (D7): `source` (`lesson`, `encyclopedia` or `none`) and `source_title` (the Wikipedia article) on `ask` and `flagged` entries, so the dashboard needn't parse the summary text.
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

### Afternoon additions (D7–D11)

All additive: existing fields keep their meaning, so current frontends keep working.

#### D7 Ask anything: `POST /api/ask` answers from offline Thai Wikipedia
- `lesson_id` may be `null`: "ask anything", with no lesson.
- New response fields: `source` (`"lesson"`, `"encyclopedia"` or `"none"`) and `source_title` (the Wikipedia article title for `"encyclopedia"`, otherwise `null`).
- Order: the lesson first (`in_scope: true`, `source: "lesson"`). If the lesson doesn't cover it, the box looks it up in Thai Wikipedia (an offline copy on the box). If it finds it: `in_scope: false`, `source: "encyclopedia"`, the answer is grounded in the article, and the teacher feed gets a normal `ask` entry ("Answered from Wikipedia: …", `needs_teacher: false`). If neither has it: `source: "none"`, "ask your teacher", and a `flagged` feed entry, exactly as before (D5).
- The kid app can show a small "📖 วิกิพีเดีย: ช้างเอเชีย" chip under encyclopedia answers.
- Mock: a question containing "ไดโนเสาร์" or "dinosaur" is answered from the encyclopedia (title "ไดโนเสาร์"). Blocklisted questions (e.g. "บุหรี่") go to the teacher, as on the real box; "ช้าง"/"elephant" also stays out of scope in the mock only.

#### D8 Home language
- `content/students.json` entries may have `home_lang`: `"th"` (default), `"ms"` (Malay, for Patani-Malay-speaking children in the Deep South), `"my"` (Burmese, for migrant children) or `"en"`. `GET /api/students` returns it (default `"th"`).
- Every response written for a child whose `home_lang` isn't `"th"` adds `home_lang` and a home-language copy of each child-facing Thai text. The copy is `null` when `home_lang` is `"th"`, or when the translation failed its check (code verifies every number in the Thai survives the translation):
  - `/api/ask`: `answer_home`
  - `/api/worksheet`: `feedback_home`, and `explanation_home` on each item
  - practice (D9): `intro_home`, and `explanation_home` on each answer
- Audio stays Thai only. Show the home-language text under the Thai, e.g. with a small "မြန်မာ" or "Melayu" label.

#### D9 Practice to mastery
`POST /api/practice` with `{"student_id": "s01", "lesson_id": "p2-math-add-carry"}` (maths lessons only) returns 3 new questions aimed at the child's latest mistake in that lesson. If the child has no mistakes yet, it returns slightly harder questions on the lesson's first skill:
```json
{"id": "p_4c1a", "skill": "carrying", "label_th": "การทด", "label_en": "carrying in addition",
 "intro_th": "มาฝึกการทดกันอีก 3 ข้อนะ", "intro_en": "Let's practise carrying with 3 more.", "intro_home": null,
 "items": [{"n": 1, "question": "36 + 47"}, {"n": 2, "question": "58 + 25"}, {"n": 3, "question": "19 + 64"}],
 "audio_url": "/audio/p_4c1a.wav"}
```
`POST /api/practice/{id}/answer` with `{"n": 1, "answer": "83"}` (typed by the child) returns a marked item, like a `/api/worksheet` item, plus progress:
```json
{"n": 1, "question": "36 + 47", "child_answer": "83", "correct_answer": "83", "correct": true, "error_type": "none",
 "explanation_th": null, "explanation_en": null, "explanation_home": null,
 "streak": 1, "done": false, "mastered": false, "mood": "happy", "audio_url": null}
```
- `streak` counts correct answers in a row for that skill. `mastered` becomes `true` at 3 in a row, and then `mood` is `"celebrate"`. `done` is `true` after the third item.
- A wrong answer gets the usual explanation and its audio.
- Errors: `404 practice_not_found`, `400 not_maths` (a lesson without maths items), `400 bad_item`.
- `GET /api/dashboard` students gain `mastered`: a list of `{skill, label_th, label_en}`. When every item of a practice has been answered, the feed gets one entry with `kind: "practice"` (its `id` is the practice id, `needs_teacher: false`), e.g. "Practised carrying in addition: 3/3, mastered ⭐".

#### D10 Teacher's briefing: `GET /api/briefing`
A short note for the multi-grade teacher, written by the small model from the box's own data. Code checks that every name and number in it is real; if the check fails, a template is used instead.
```json
{"text_th": "…", "text_en": "Fah, Ton and Mew all forgot to carry: try a 10-minute group with bundles of sticks. One question about dinosaurs is waiting for you.",
 "groups": [{"skill": "carrying", "label_th": "การทด", "label_en": "carrying in addition", "students": ["s01", "s02", "s03"],
             "suggestion_th": "…", "suggestion_en": "A 10-minute group with bundles of ten sticks."}],
 "questions_waiting": 1, "source": "llm", "generated_at": "2026-11-28T14:40:00+00:00"}
```
`source` is `"llm"` or `"template"`. It takes a few seconds on the box (a design estimate, not measured), so show a spinner. The mock returns a canned briefing from the current dashboard data.

#### D11 Celebrate
`mood` gains `"celebrate"`: 5/5 on a worksheet, or `mastered` in practice. The box raises the elephant's trunk with stars. The kid app may play a cheer. Unknown moods should fall back to `idle`, as the kid app already does.

#### D13 Elephant coding game (วิทยาการคำนวณ, computing science)
Computing science has been compulsory from ป.1 since the 2017 curriculum, and teachers in small schools report the least confidence teaching it. In this game the child plans steps that walk the elephant to the bananas around the trees, presses Run, and **code** simulates the route and says exactly where it went wrong. No model is involved, so it is always right and behaves the same in the mock.

`GET /api/coding/puzzles`, sorted by `level`:
```json
[{"id": "c01", "level": 1, "concept": "sequence", "title_th": "ช้างหิวกล้วย", "title_en": "The hungry elephant",
  "story_th": "พาช้างไปกินกล้วย", "story_en": "Walk the elephant to the bananas.",
  "width": 5, "height": 4, "start": [0, 3], "goal": [4, 3], "trees": [[2, 3]],
  "starter": null, "allow_loops": false, "best": 6}]
```
- Grid: `x` grows to the right and `y` grows down; `[0, 0]` is the top-left square.
- `concept` is `sequence`, `debug` or `loop`. A `debug` puzzle comes with a `starter` program that has a bug for the child to fix.
- `best` is the fewest moves that reach the goal (found by the backend). `allow_loops` says whether repeat blocks may be used.

`POST /api/coding/run` with `{"student_id": "s01", "puzzle_id": "c01", "program": ["U", "R", "R", "R", "R", "D"]}`.
- A program is a list of moves `"U"`, `"D"`, `"L"`, `"R"` (one square each). On loop puzzles it may also contain `{"repeat": 3, "do": ["R"]}` blocks, which can't be nested. At most 30 items, and at most 60 moves once loops are expanded.

Response:
```json
{"id": "k_9a1b", "success": false, "moves": 2,
 "path": [[0, 3], [0, 2], [1, 2]],
 "fail": {"step": 3, "reason": "tree"},
 "hint_th": "ก้าวที่ 3 ช้างชนต้นไม้ ลองเลี้ยวก่อนถึงต้นไม้นะ", "hint_en": "At step 3 the elephant walked into a tree. Try turning before the tree.",
 "stars": 0, "mood": "encouraging", "audio_url": "/audio/k_9a1b.wav"}
```
- `path` is the start square, then the square after each move up to the failure.
- `fail.reason` is `"tree"` (walked into a tree), `"edge"` (walked off the grid), `"short"` (stopped before the bananas) or `"too_long"` (over the limits), or `fail` is `null` on success.
- Exact rules (clarified while building D13): `fail.step` is the 1-based number of the move that failed (`short`: moves + 1; `too_long`: 61), and `fail.item` is the program block that move came from (`null` for `short`). `path` holds the start plus each completed move and `moves` counts completed moves, so the example above should read `"moves": 2` with three squares in `path`. The elephant stops as soon as it reaches the bananas; later moves are ignored. More than 30 blocks is a `400 bad_program`; a well-formed program that expands past 60 moves without finishing is a run with `too_long`.
- `stars`: 3 if `moves == best`, 2 if within `best + 2`, 1 if solved in more moves, 0 if not solved.
- `mood` is `celebrate` on 3 stars, `happy` on 1–2, `encouraging` otherwise.
- While a run plays, the box's screen shows a small grid and animates the elephant walking `path`.
- The feed gets a `kind: "coding"` entry for each solve. Dashboard students gain `coding_solved` (the number of different puzzles solved).
- Errors: `404 puzzle_not_found`, `400 bad_program` (an unknown move, a loop where loops aren't allowed, or too long).

#### D14 Answer a worksheet in the app
`POST /api/worksheet/answers` with `{"student_id": "s04", "lesson_id": "p4-sci-plant-parts", "answers": {"1": "ข", "2": "ก", "3": null}}` returns exactly what `POST /api/worksheet` returns (`status: "ok"`), marked by the same code.
- For multiple-choice items the answer is the option key (`ก ข ค ง`); for maths items it's the typed answer (`"42"`, `"-5"`, `"x = 4"`). A missing or `null` item counts as blank.
- **Multiple-choice worksheets should be answered this way, by tapping, not from a photo.** On 16 rendered phone photos the model found the coloured-in circles no better than chance once it couldn't see the questions; with the questions in view it answered them itself instead of reading the child's marks. Maths worksheets stay photo-first, since box reading scored 70/70 on rendered sheets and read the hand-drawn ones it was tried on; typing maths answers is a fallback.
- The figures in this section (16 photos, 70/70, the hand-drawn tries) are from informal runs whose output is not in the repo; treat them as informal, not as a benchmark. The kids' app answers multiple-choice sheets this way (tap ก ข ค ง) and offers typed maths answers as a fallback to the photo.
- Errors: `400 no_worksheet`.

#### D15 Family view (โหมดครอบครัว)
About 21% of Thai children don't live with their parents, mostly because the parents migrated for work; in the Northeast it is nearly one in three, mostly raised by grandparents. The family view is written for a grandparent who may not read well (big text, read aloud) and for a parent far away (a short message to send on LINE when there's signal). Everything is built by **code** from the box's own data, so it's the same in the mock.

`GET /api/family/codes` (teacher only: needs `X-Teacher-Key` when `KC_TEACHER_KEY` is set) returns every child's family code and a QR code to print or show:
```json
[{"student_id": "s01", "name": "ฟ้า", "name_en": "Fah", "grade": 2, "code": "4821",
  "url": "http://10.42.0.1:8000/family/#/s01/4821", "qr_svg": "<svg …>…</svg>"}]
```
- Codes are 4 digits, stable across restarts (derived from a secret kept on the box in `runtime/`).
- The `url` uses `KC_APP_URL`'s host. `qr_svg` encodes the `url`.

`GET /api/family/{student_id}?code=4821`:
```json
{"student": {"id": "s01", "name": "ฟ้า", "name_en": "Fah", "grade": 2, "avatar": "🐘"},
 "summary_th": "สัปดาห์นี้ฟ้าทำใบงาน 3 ชุด เก่งเรื่องการทดแล้ว กำลังฝึกสูตรคูณอยู่ค่ะ",
 "summary_en": "This week Fah did 3 worksheets and has mastered carrying. She is still practising times tables.",
 "stats": {"worksheets": 3, "questions": 2, "coding_solved": 1, "mastered": 1},
 "latest_score": {"score": 4, "total": 5},
 "mastered": [{"skill": "carrying", "label_th": "การทด", "label_en": "carrying in addition"}],
 "stuck_on": [{"skill": "times-tables", "label_th": "สูตรคูณ", "label_en": "times tables"}],
 "home_activities": [{"skill": "times-tables", "th": "นับไข่ในแผงทีละ 2 ทีละ 5 ด้วยกัน", "en": "Count eggs in a tray in twos and fives together."}],
 "highlights": [{"time": "2026-11-28T13:05:12+00:00", "kind": "worksheet", "summary_th": "…", "summary_en": "…"}],
 "line_message_th": "ข่าวจากครูช้าง: ฟ้า …", "line_message_en": "News from Khru Chang: Fah …",
 "audio_url": "/audio/f_3c9d0a.wav", "generated_at": "2026-11-28T15:40:00+00:00"}
```
- `home_activities`: one per skill in `stuck_on` (at most 3), using everyday things at home, so a carer needs no maths. When nothing is stuck, it's one general activity (ask the child to explain today's lesson).
- `highlights`: the child's latest 5 feed entries.
- `line_message_*`: under 300 characters, for the teacher or carer to copy into LINE when there's signal. The box itself stays offline.
- `audio_url` reads `summary_th` and the first home activity aloud (Thai voice). Show a big ▶ listen button.
- Errors: `404 student_not_found`; `403 wrong_code`; `429 too_many_tries` after 10 wrong codes for a child within 10 minutes.
- The page is served at `/family/` (`frontend/family/`). A link opens `/family/#/s01/4821` directly; without a code in the link, ask for the 4 digits on a big keypad.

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
  "text_en": "English version (for subtitles and English-speaking judges).",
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

Optional `home_lang`: `"th"` (default), `"ms"`, `"my"` or `"en"` (D8, **parked**: no demo children use it).

## 6. Paper worksheet rules (so the model can read them)

- The worksheet `id` printed at the top right, e.g. `ws-p2-add-1` (for people: the box does not read it; it takes the sheet to be the lesson the child opened and checks only the box count).
- One numbered question per line, large print: `1)  27 + 15 = [      ]`.
- At most 6 questions, a clear box for each answer, black on white, Arabic digits.
- Leave margins so a slightly crooked phone photo still contains the whole page.
- Multiple choice (D6): the question, then its options printed as `ก)` `ข)` `ค)` `ง)`, each with an empty circle in front. The child colours in (or marks) the circle of one option. `content/worksheets/build.py` prints both kinds. Since D14 the child answers these in the app by tapping; the box does not mark multiple-choice photos in the kids' app.
- Why the boxes matter: on maths sheets `backend/boxes.py` (OpenCV) finds the same-size answer boxes in reading order and decides blank vs written by measuring ink, so code, not the model, decides a box is empty. `reader.py` sends the model only a strip of the cut-out written boxes with their question numbers (no question text). If the box count doesn't match, the photo is returned as `unclear` (retake); there is no whole-page fallback for maths, since that reader filled empty boxes. Keep the boxes the same size and clear of other marks (f4ba629).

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
- **Out-of-scope question:** ask about a blocklisted topic, e.g. the demo question ช้างสูบบุหรี่ได้ไหม ("can elephants smoke?"). The mock uses the real box's own blocklist (`tutor.blocked`), so this reaches the teacher on the mock and on a real box alike. The mock also still flags any question with "ช้าง" or "elephant" (older tests use it), but that part is a mock rule only: since D7, a real box with the Wikipedia ZIM answers "ช้าง" questions from the encyclopedia.
- **Unclear photo:** upload any JPEG or PNG under 10 KB.
- **Normal worksheet:** any larger photo. Question 1 comes back as a carrying (or borrowing) mistake (on a multiple-choice worksheet: the wrong option) and the rest correct. Submit twice for the same student and "stuck on" appears on the dashboard.

Run the tests with `pytest` (they cover the marking rules, the lesson-pack checks, and the code guards around the model in `tests/test_guards.py`).

## 9. Decision log

| # | Date | Decided by | Decision | Status |
|---|---|---|---|---|
| D1 | 2026-11-28 | Patrick | Grades run 1–9 (ป.1–ม.3), not 1–6. Many small schools are opportunity-expansion schools that teach up to ม.3; pre-calculus is out of scope because these schools don't teach upper secondary. Content: at least 10 lessons over about 5 topics, maths from ป.1 adding up to ม.3 linear equations. | Decided; merged (PR #1, integrated in PR #7) |
| D2 | 2026-11-28 | Patrick | Worksheet marking grows from `a ± b` to `×`, `÷` and linear equations in `x` (§4). New `error_type` values `times_table` (wrong product or quotient) and `sign_error` (sign slip when moving a term, or a negative result). Patrick's side opens the `backend/marking.py` + tests PR for Harry to review; until it merges, higher-grade worksheets keep to `a ± b`. | Decided; merged (PR #2, integrated in PR #7) |
| D3 | 2026-11-28 | Patrick | Frontend visual direction: "Picture book" (cream paper, indigo ink outlines, turmeric / terracotta / leaf green, a hand-drawn elephant). Reference: `design/mockups/a-picture-book.html`. Frontends ship with no external URLs (offline box): fonts self-hosted or from the system. | Decided |
| D4 | 2026-11-28 | Patrick | Patrick's work lands through PRs. After testing and Patrick's QC, either side may merge. | Decided |
| D5 | 2026-11-28 | Patrick | Teacher replies to flagged questions: the dashboard sends `POST /api/teacher/reply`, the kid app polls `GET /api/replies` and shows the answer under the question with ▶ audio (no autoplay). Additive only: two new endpoints and optional feed fields `answered`, `reply_th`, `reply_en`; nothing renamed or removed. Lives in `app.py`/`store.py` so mock and real mode share it. | Decided; merged (PR #6, integrated in PR #7) |
| D6 | 2026-11-28 | Patrick | Marked worksheets for science, Thai and English through **multiple choice**, keeping "code marks, never the LLM": the reader reports which option key the child marked, `marking.py` compares it with `answer`, and a wrong choice's explanation names the right option and quotes the item's `evidence_*` sentence from the lesson. Additive only: optional item fields `type`, `question_th`, `question_en`, `options` (§3, §4), new `error_type` `wrong_choice`, paper rule in §6. | Decided; merged (PR #9). Reading the marked option from a photo was later found unreliable; see D14 |
| D7 | 2026-11-28 | Harry | Ask anything: `/api/ask` falls back to an offline Thai Wikipedia (Kiwix `wikipedia_th_all_mini`, 599 MB, on the box) when the lesson doesn't cover a question; `lesson_id` may be `null`; new fields `source`, `source_title`. | Decided; UI merged (PR #21 kids' app, #20 dashboard) |
| D8 | 2026-11-28 | Harry | Home language: optional `home_lang` (`th`/`ms`/`my`/`en`) on students; responses add `*_home` copies of child-facing text, number-checked by code; audio stays Thai. | **Parked** (team decision, 13:55): the code stays and is tested, but no children in the roster use it, so the demo never translates; frontends don't need to build it. To bring it back, give a child `home_lang`. |
| D9 | 2026-11-28 | Harry | Practice to mastery: `POST /api/practice`, `POST /api/practice/{id}/answer`; 3 code-generated questions aimed at the child's latest mistake; mastered at 3 in a row; dashboard `mastered`. | Decided; UI merged (PR #20 dashboard, #21 kids' app) |
| D10 | 2026-11-28 | Harry | Teacher's briefing: `GET /api/briefing`, LLM-written, names and numbers checked by code, template fallback. | Decided; UI merged (PR #20 dashboard) |
| D11 | 2026-11-28 | Harry | `mood: "celebrate"` for 5/5 and mastery. | Decided; UI merged (PR #20 dashboard, #21 kids' app, #22 celebration) |
| D12 | 2026-11-28 | Patrick | Hardening: teacher key, upload limits, photo retention (`KC_TEACHER_KEY`, `KC_KEEP_PHOTOS`, §2). | Decided; merged (PR #18) |
| D13 | 2026-11-28 | Harry | Elephant coding game for computing science: `GET /api/coding/puzzles`, `POST /api/coding/run`; code simulates the route, gives step-exact hints and stars, animates on the box; feed `coding`, dashboard `coding_solved`. | Decided by Harry; backend merged (PR #30); kids' app game and dashboard coding progress merged (PR #31) |
| D14 | 2026-11-28 | Harry | `POST /api/worksheet/answers`: answer a worksheet in the app (multiple choice by tapping: photo reading of circles isn't reliable). | Decided by Harry; backend merged; kids' app answer screen built (tap for multiple choice, typed maths as a fallback) |
| D15 | 2026-11-28 | Harry | Family view: `GET /api/family/codes` (teacher), `GET /api/family/{id}?code=`; code-built summary read aloud, home activities with household things, a LINE message for parents far away; page at `/family/`. | Decided by Harry; UI by a subagent |
