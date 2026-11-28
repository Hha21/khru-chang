# Khru Chang (ครูช้าง)

[![tests](https://github.com/Hha21/TSIN_Codex_Hack_FLOODTOWER/actions/workflows/test.yml/badge.svg)](https://github.com/Hha21/TSIN_Codex_Hack_FLOODTOWER/actions/workflows/test.yml)

**An offline AI teaching assistant for Thailand's small schools, built on a $249 Jetson Orin Nano Super dev kit (plus storage and one or two small OLEDs). It runs offline once lesson packs are loaded.**

<img src="docs/renders/hero-elephant-1920x1080.jpg" width="900" alt="Concept render (Blender) of the Khru Chang device: a pale-blue elephant-shaped shell with a small OLED face, on a classroom desk next to a phone running the kids' app and a marked maths worksheet">

*Concept render. The prototype is a bare Jetson dev kit with one OLED and any phone on its WiFi: [photo](docs/photos/real-setup.jpg), [how it goes together](docs/renders/assembly/exploded-deck.png) (see [Hardware](#hardware)).*

### Video

[![Khru Chang in 93 seconds: click to watch](docs/video/preview.gif)](docs/video/khru-chang.mp4)

**[Watch the video (MP4, 93 s)](docs/video/khru-chang.mp4).** Everything in it comes from the project: the box's real OLED frames, the Blender assembly, real photos of the prototype, a real hand-drawn worksheet marked on the Jetson with the box's own Thai voice, the coding game, offline Wikipedia, the teacher dashboard and the family view. Built with [Remotion](https://www.remotion.dev/) in [`video/`](video/).

A Jetson box at the school runs its own WiFi. Children use any cheap phone to ask about today's lesson, to photograph their paper maths worksheets and to tap their answers to multiple-choice ones; the box marks the work and explains mistakes in simple spoken Thai, and the teacher sees who is stuck on what. Nothing leaves the school.

TSIN x OpenAI Codex Hackathon, 28 Nov 2026 · Track: Smart Cities and Global Connectivity (Smart Urban Services sub-challenge) · Team: Harry + Patrick

| Kids' app (phone) | Teacher dashboard (laptop) |
|---|---|
| <img src="docs/screenshots/kid-3-maths-result.jpg" width="260" alt="Kids' app: worksheet marked 4/5 with the carrying mistake explained"> | <img src="docs/screenshots/teacher-dashboard.jpg" width="560" alt="Teacher dashboard: the teacher's briefing grouping children by what they are stuck on, the box's screen mirrored, and the activity feed with a flagged question"> |

## TL;DR

- **Who**: children in Thailand's small rural schools, where one teacher often teaches several grades in one room.
- **What**: a box at the school with its own WiFi. Children ask about today's lesson and get a short spoken Thai answer; they photograph maths worksheets, and code marks them and explains each mistake; the teacher sees who is stuck on what.
- **How AI is bounded**: the on-device model is instructed to answer only from the lesson (or an offline Thai Wikipedia article it names), and code checks the answer is marked in scope and in Thai and only *copies* handwriting from cut-out answer boxes; code finds the boxes, marks, explains and generates practice.
- **Runs on**: a Jetson Orin Nano Super, fully offline, with no cloud model at runtime.
- **Evidence and limits**: over 200 tests; benchmark runs on synthetic and rendered maths photos and one real hand-drawn sheet (see Limits); not yet tried with real children or reviewed by a Thai speaker.

| Part | Status |
|---|---|
| Ask, maths photo marking, practice, teacher dashboard, Thai voice, OLED face | **Real**: runs on the Jetson with the on-device model |
| Multiple-choice worksheets (science, Thai, English) | **Real, answered by tapping** in the app; reading coloured-in circles from a photo was not reliable, so the photo endpoint refuses multiple-choice sheets (`400 use_tap_answers`) |
| Screenshots in this README | **Mock** backend (`KC_MOCK=1`): placeholder answers, real marking code |
| Elephant-shaped shell (renders) | **Concept**; the prototype is a bare dev kit with two small OLEDs |
| Elephant coding game ([API.md D13](API.md#9-decision-log)) | **Real**: code simulates the route and gives step-exact hints; no model involved |

## The problem

- **About 15,000 Thai schools have fewer than 120 pupils** ([World Bank, 2017](https://blogs.worldbank.org/en/eastasiapacific/providing-better-education-children-thailand-s-small-schools)).
- **Around 64% of Thai primary schools are critically short of teachers**, so one teacher often teaches several grades in one room. The same post counts more than 31,000 schools nationwide, including 3,259 isolated small schools ([World Bank, 2016](https://blogs.worldbank.org/en/eastasiapacific/thailand-s-small-school-challenge-and-options-quality-education)).
- **Grade 6 pupils at small schools scored lower on O-NET in every subject in the 2024 academic year** ([Thairath](https://en.thairath.co.th/scoop/infographic/2907838)).
- **The answer has been to merge small schools, but about 1,500 stand-alone schools can't be merged** (on islands or in highlands, with no other school within 6 km), so those children need help where they are ([EEF, 2024](https://en.eef.or.th/2024/11/15/4-proposals-for-the-future-of-small-community-schools/)).

Thailand already beams lessons to these classrooms by satellite (DLTV, since 1995; we have no affiliation with DLTV, OBEC or the World Bank), but only one way: children can watch, not ask. And most consumer AI needs users aged 13+.

## What it does

- **Kids' app** (a web page the box serves; nothing to install). A child picks their name, then:
  - **asks about today's lesson** and gets a short Thai answer, as text and speech. It answers from the lesson text first; if the lesson doesn't cover it, from an offline copy of Thai Wikipedia on the box, with the article named to the child (a "จากสารานุกรม: <title>" chip under the answer) and in the teacher's feed ([ask anything](API.md#9-decision-log)). Anything else gets a kind "ask your teacher" (ถามครูนะ) and is flagged to the teacher;
  - **photographs a paper maths worksheet**. The box reads it, marks every item, explains each mistake ("forgot to carry the ten") and speaks the feedback. If it can't find the sheet's answer boxes or read anything, the child is asked to take the photo again rather than given a guessed mark (the sheet is taken to be the one for the lesson the child opened; see Limits);
  - **answers a multiple-choice worksheet** (science, Thai, English) by tapping ก ข ค ง in the app; the same code marks it and quotes the lesson sentence that gives the right answer;
  - **practises to mastery** after a maths mistake: three new questions aimed at that mistake, generated and marked by code (never by the model); three right in a row counts as mastered ([practice to mastery](API.md#9-decision-log)). Multiple-choice subjects don't have practice yet;
  - switches between Thai and English with one tap.
- **Teacher dashboard**. Every child in the room across grades ป.1 to ม.3, their latest score, what each is **stuck on**, and a live activity feed. Flagged questions can be **answered from the dashboard** ([teacher replies](API.md#9-decision-log)): the reply appears under the child's question as a "ครูตอบแล้ว" (teacher answered) bubble, with spoken Thai. English subtitles throughout. A **teacher's briefing** at the top groups children who are stuck on the same skill and suggests a short activity for each group: the small model writes the wording, code checks that every name and number in it comes from the box's data, and a code template is used otherwise ([teacher's briefing](API.md#9-decision-log)).
- **The box**. An SSD1306 OLED shows Khru Chang's elephant face with moods (idle, listening, thinking, happy, encouraging) plus a status line (grade and subject, star score such as "4/5", the WiFi name), and rotates through QR codes to join the WiFi and open the app. One screen or two; the dashboard mirrors it, as a live 3D model of the box (three.js) that falls back to a flat 2D mirror if WebGL is missing.
- **Offline**. The model, the voice, the lessons and the children's data all live on the box. The frontends load nothing from the internet.

## How it works

**The model reads, code marks, code explains.** The LLM never decides whether an answer is right, and worksheet explanations are code-built templates.

```mermaid
flowchart LR
  P["Children's phones<br/>(any browser)"] -- "WiFi hotspot 'KhruChang'" --> A
  T["Teacher's laptop<br/>(dashboard)"] -- "WiFi or USB-C" --> A
  subgraph BOX["Jetson Orin Nano Super (offline)"]
    A["FastAPI app.py<br/>serves both frontends + JSON API"]
    subgraph ASK["Ask path: POST /api/ask"]
      Q1["tutor.py: gemma answers from the lesson text first<br/>(JSON: in_scope, answer_th, answer_en)"] --> Q2{"in scope and Thai script?"}
      Q2 -- yes --> Q3["answer (source: lesson)"]
      Q2 -- no --> QE["encyclopedia.py: offline Thai Wikipedia (Kiwix ZIM)"]
      QE -- found --> Q3E["answer grounded in the article<br/>(source: encyclopedia, title shown to child and teacher)"]
      QE -- not found --> Q4["'ask your teacher' + flagged in feed"]
      Q4 --> Q5["teacher replies: POST /api/teacher/reply<br/>child sees it via GET /api/replies"]
    end
    subgraph WS["Worksheet path: POST /api/worksheet"]
      W0["photo, resized in the browser"] --> WB["boxes.py: CODE (OpenCV) finds the answer boxes,<br/>decides blank vs written, cuts them out"]
      WB --> W1["reader.py: gemma vision READS only the<br/>cut-out handwriting (no boxes found: retake)"]
      W1 --> W2["marking.py: CODE recomputes the answer,<br/>marks it, classifies the error"]
      W2 --> W3["Thai + English explanation built from<br/>code-supplied values (fixed templates)"]
    end
    A --> ASK
    A --> WS
    Q3 & Q3E & Q4 & W3 --> S["tts.py: sherpa-onnx + MMS Thai voice -> WAV"]
    A --> ST["store.py: attempts, stuck-on skills, feed, replies, box state"]
    ST --> D["display.py: OLED face + status"]
    O["Ollama :11435<br/>gemma4:e2b-it-qat"]
    Q1 -.-> O
    W1 -.-> O
  end
  ST -- "dashboard polls GET /api/dashboard every 2 s" --> T
```

- **Ask path** (`backend/tutor.py`): the system prompt carries the lesson text and tells the model to answer only from it; a JSON schema forces `in_scope`. If the lesson doesn't cover the question, `backend/encyclopedia.py` searches an offline Thai Wikipedia (`wikipedia_th_all_mini`, on the box) and the model answers from the article found, with `source: "encyclopedia"` and the article title shown to the child (a "จากสารานุกรม: <title>" chip) and in the teacher's feed. Otherwise, or if the answer is empty or not mostly Thai script, the child gets the fixed "ask your teacher" reply and the question is flagged.
- **Worksheet path**: the browser resizes the photo (longest side 1280 px), the server downscales again to 1024 px for the Jetson's memory, and on maths sheets `boxes.py` (OpenCV) finds the answer boxes in reading order and decides blank vs written by measuring ink, so code, not the model, decides a box is empty. `reader.py` then gives the vision model one strip of the cut-out written boxes, each with its question number and no question text, so there is nothing for it to solve; it only *copies* the handwriting. If the box count doesn't match the sheet, the child is asked to take the photo again; there is no whole-page fallback for maths, because that reader was the one that invented answers (below). Multiple-choice sheets are not photographed: the child taps the answers and the app sends them to `POST /api/worksheet/answers`, because reading coloured-in circles from photos was not reliable ([API.md D14](API.md#d14-answer-a-worksheet-in-the-app)). This change came from a finding: the whole-page reader filled empty boxes with the correct answer on 4 of 6 sheet types, because it could see the printed question ([f4ba629](https://github.com/Hha21/TSIN_Codex_Hack_FLOODTOWER/commit/f4ba629)). `marking.py` parses the printed question (`a + b`, `a - b`, `a × b`, `a ÷ b`, linear equations in x), recomputes the answer and classifies the error: `forgot_carry`, `forgot_borrow`, `off_by_one`, `swapped_digits`, `wrong_operation`, `times_table`, `sign_error`, `blank`, `other`; multiple-choice items get `wrong_choice` and an explanation that quotes the lesson's own evidence sentence.
- **Explanations**: on `main` the shipped explanations are code-built Thai/English templates filled with code-computed values (the column walk, the carry, the right answer). The plan's step of letting the small LLM reword them, with a fact check and the template as fallback, is not wired into the request path; the templates are what children hear. Because the sentences are known in advance, `tts.py` pre-synthesises them at startup so spoken feedback is instant.
- **Speech**: `thai_speech.py` turns digits and maths symbols into Thai words (the MMS voice only knows Thai letters), then sherpa-onnx synthesises on the CPU. Audio is played by the browser (the Jetson has no audio jack).
- **State**: `store.py` keeps attempts, the feed, teacher replies and the OLED state **in memory** (lost on restart, fine for a demo). Worksheet photos are marked in memory and not saved; with `KC_KEEP_PHOTOS=1` they are kept in `runtime/photos/` as benchmark data (off by default, because a worksheet carries the child's written name; [hardening](API.md#9-decision-log)).
- The contract between the two halves is [`API.md`](API.md): the endpoints with example JSON, the lesson-pack format, the paper-worksheet rules and the [decision log](API.md#9-decision-log). No cloud model is used at runtime.

## Tech stack

| Part | What | Notes |
|---|---|---|
| Hardware | NVIDIA Jetson Orin Nano Super Developer Kit ($249), 1-2 SSD1306 128x64 I2C OLEDs | 7-25 W; no camera or speaker needed |
| Model runtime | Ollama 0.40.19 on port 11435 | `KC_OLLAMA`, default `http://127.0.0.1:11435` |
| Model | `gemma4:e2b-it-qat` (4.3 GB; vision + text, Thai) | `KC_MODEL`; chosen over qwen3.5:4b/2b and gemma3:4b in on-box tests (plan §5) |
| Backend | Python 3.10 on the Jetson, FastAPI + uvicorn, python-multipart, Pillow, qrcode, numpy + OpenCV (answer-box finder, imported lazily so the mock runs without them) | `requirements.txt`; Ollama client is stdlib only (`backend/llm.py`) |
| Speech | sherpa-onnx (CPU) + prebuilt `vits-mms-tha` Thai voice (Meta MMS) | voice licence **CC-BY-NC-4.0**: fine for a hackathon, not for a commercial deployment |
| OLED driver | SSD1306 driver from `~/jetson-lab/oledkit` (not in this repo) | `KC_OLEDKIT`; skipped quietly if no screens |
| Frontends | Plain HTML/CSS/JS, no build step, no external URLs, system fonts | served by the backend at `/` and `/teacher/`; the dashboard's 3D box uses three.js r179 (MIT), vendored under `frontend/teacher/vendor/three/`, no CDN |
| Tests | pytest (+ httpx for the FastAPI test client) | `requirements-dev.txt`; over 200 tests |

## Hardware

| The real prototype | How it goes together (render) | Assembled (render) |
|---|---|---|
| <img src="docs/photos/real-setup.jpg" width="280" alt="Photo: a Jetson Orin Nano Super dev kit on a table, wired with four jumper wires to a small OLED, next to a phone showing the Khru Chang app"> | <img src="docs/renders/assembly/exploded.jpg" width="280" alt="Render: the printed elephant shell, ears and window frame lifted off a Jetson dev kit wired to one OLED, above a round base plate and two screws"> | <img src="docs/renders/assembly/assembled.jpg" width="280" alt="Render: the assembled elephant box, its OLED showing a 5/5 celebration"> |

The prototype runs on a bare Jetson Orin Nano Super dev kit with one 0.96-inch SSD1306 OLED on four jumper wires (I²C); the shell has room for a second screen. The printable parts (STL), parts list and print settings are in [`hardware/`](hardware/README.md); they have not yet been test-printed. Screenshots of the app running live on the box are in [`docs/screens/`](docs/screens/).

## Screenshots

All captured from `main` against the mock (`KC_MOCK=1`), so ask answers are placeholder text (the "(คำตอบตัวอย่าง)" in *Lesson + answer* marks a mock answer, not a real model answer) and audio is a chime; marking, explanations and the dashboard are the real code.

| Pick your name | Lesson + answer (mock) | Maths worksheet marked |
|---|---|---|
| <img src="docs/screenshots/kid-1-picker.jpg" width="240" alt="Name picker"> | <img src="docs/screenshots/kid-2-lesson-answer.jpg" width="240" alt="Lesson and a mock answer (คำตอบตัวอย่าง)"> | <img src="docs/screenshots/kid-3-maths-result.jpg" width="240" alt="Maths result 4/5"> |
| **Multiple choice marked (earlier build: its bottom button is from the old photo flow; answers are now tapped)** | **English mode** | **Teacher's reply** |
| <img src="docs/screenshots/kid-4-choice-result.jpg" width="240" alt="Science multiple-choice result 5/6"> | <img src="docs/screenshots/kid-5-english-mode.jpg" width="240" alt="English mode"> | <img src="docs/screenshots/kid-6-teacher-reply.jpg" width="240" alt="Teacher reply bubble under a flagged question"> |

| Teacher dashboard (1440x900) | Printable worksheet (A4) |
|---|---|
| <img src="docs/screenshots/teacher-dashboard.jpg" width="560" alt="Teacher dashboard with the teacher's briefing, stuck-on groups and activity feed"> | <img src="docs/screenshots/worksheet-ws-p2-add-1.jpg" width="260" alt="Printable worksheet ws-p2-add-1"> |

## Lessons and content

18 lesson packs in `content/lessons/`, ป.1 to ม.3 (grades 1-9), each with a marked worksheet. The roster (`content/students.json`) has 19 made-up children across all nine grades.

| Grade | Maths (arithmetic / equations, marked by code) | Science (multiple choice) | Thai / English (multiple choice) |
|---|---|---|---|
| ป.1 | Adding up to 20 | | Thai: vowels sara aa, ii, uu |
| ป.2 | Adding with carrying; subtracting with borrowing | What plants need | |
| ป.3 | 3-digit add and subtract | The water cycle | English: animal words |
| ป.4 | Times tables | Parts of a plant | |
| ป.5 | Long division | Thai elephants | |
| ป.6 | Long multiplication; word problems | | |
| ม.1 | Integers (negatives); one-step equations | | |
| ม.2 | Two-step equations | | |
| ม.3 | Equations with x on both sides | | |

- Maths worksheets (11) are 5-6 sums or equations whose answers the backend **recomputes at startup**; it refuses to start if a pack's answer is wrong. Science, Thai and English worksheets (7) are multiple choice: options ก ข ค ง, answered by tapping in the app, and each item carries an evidence sentence copied word for word from the lesson, which is what a wrong answer's explanation quotes.
- **Print worksheets**: open `content/worksheets/index.html` (or any `ws-*.html`) in a browser and print at 100% on A4. After editing lessons, rebuild with `python content/worksheets/build.py`. The worksheet id is printed top right for the teacher; the box does not read it. It takes the sheet to be the one for the lesson the child opened and checks only that the number of answer boxes matches.
- Lesson packs were written by Patrick with AI assistance, in the DLTV model (our idea of it; no affiliation with DLTV): produced centrally, loaded onto the box, run offline. In a deployment they would be reviewed by a teacher before use; these 18 have not been.

## Run it

**Mock on any laptop** (no Jetson, no model; Python 3.10+):

```bash
pip install -r requirements.txt
KC_MOCK=1 KC_MOCK_DELAY=0.3 uvicorn backend.app:app --port 8000
```

Open `http://localhost:8000/` (kids' app), `/teacher/` (dashboard), `/docs` (API docs), `/dev/` (bare reference client). Mock rules: a question containing "ช้าง" or "elephant" is out of scope; a photo under 10 KB is "unclear"; any larger photo comes back with question 1 wrong (carrying/borrowing, or the wrong option) and the rest right; tapped answers are marked as given. `KC_MOCK_DELAY` scales the fake 2 s / 4 s model delays.

**On the Jetson** (real model, voice and OLEDs):

```bash
# 1. Ollama on port 11435 with the model
OLLAMA_HOST=127.0.0.1:11435 ollama serve &
OLLAMA_HOST=127.0.0.1:11435 ollama pull gemma4:e2b-it-qat
# 2. Thai voice: sherpa-onnx + vits-mms-tha (from the sherpa-onnx tts-models release) in ~/khru-models/vits-mms-tha
pip install -r requirements.txt numpy opencv-python-headless sherpa-onnx libzim
# 2b. Offline Thai Wikipedia: wikipedia_th_all_mini_2026-09.zim (599 MB) from the Kiwix library
#     (download.kiwix.org/zim/wikipedia/) into ~/khru-models/wiki/. Without it, /api/health shows
#     "wiki": false and every question the lesson doesn't cover goes to the teacher.
# 3. WiFi hotspot "KhruChang" (phones then use http://10.42.0.1:8000)
sudo nmcli dev wifi hotspot ssid KhruChang
# 4. The app (KC_MOCK defaults to 1, so set it to 0)
KC_MOCK=0 uvicorn backend.app:app --host 0.0.0.0 --port 8000
```

| Env var | Default | Meaning |
|---|---|---|
| `KC_MOCK` | `1` | `0` uses the real model and voice |
| `KC_MOCK_DELAY` | `1` | mock delay multiplier |
| `KC_OLLAMA` / `KC_MODEL` | `http://127.0.0.1:11435` / `gemma4:e2b-it-qat` | model server and model |
| `KC_TTS_DIR` / `KC_TTS_SPEED` | `~/khru-models/vits-mms-tha` / `0.9` | Thai voice files, speaking speed |
| `KC_DISPLAY` / `KC_OLEDKIT` | `1` / `~/jetson-lab` | OLEDs on/off, driver location |
| `KC_WIFI` / `KC_APP_URL` | `KhruChang` / `http://10.42.0.1:8000/` | names and URLs shown on the OLED and its QR codes |
| `KC_WIKI` | `~/khru-models/wiki/wikipedia_th_all_mini_2026-09.zim` | offline Thai Wikipedia ZIM; needs `libzim` |
| `KC_TEACHER_KEY` | unset | when set, teacher replies and reset need header `X-Teacher-Key` |
| `KC_KEEP_PHOTOS` | `0` | `1` keeps worksheet photos in `runtime/photos/` |

OLEDs: face on I2C bus 7, status on bus 1 (`i2cdetect -y -r 7` should show `3c`); with one screen, face and status share it. Preview the screens without hardware: `python -m backend.display preview out/`. Before a demo, `sudo sysctl -w vm.drop_caches=3` frees memory for the first vision request.

**Tests**: `pip install -r requirements-dev.txt && pytest` (over 200 tests: marking rules, error classification, lesson-pack validation, multiple choice, practice, teacher replies, hardening, and `tests/test_guards.py`, which feeds crafted model outputs to every code guard around the model). Benchmark tools (maths sheets only): `tools/make_test_worksheets.py` makes synthetic filled-in worksheet photos with ground truth, `tools/bench_reader.py` scores the reader against them:

```bash
python tools/make_test_worksheets.py out/ws --all-math        # or list lesson ids; 2 photos per lesson
# Not on Debian/Ubuntu? Point it at fonts you have, e.g. on a Mac:
#   KC_THAI_FONT=/System/Library/Fonts/Supplemental/Ayuthaya.ttf \
#   KC_HAND_FONT="/System/Library/Fonts/Supplemental/Comic Sans MS Bold.ttf" python tools/make_test_worksheets.py ...
KC_MOCK=0 KC_MODEL=gemma4:e2b-it-qat python tools/bench_reader.py out/ws   # needs the real model
```

## Repo layout

```
backend/            FastAPI app, runs on the Jetson
  app.py            endpoints, mock switch, static frontends
  tutor.py          lesson-grounded Q&A, then offline Wikipedia, then the teacher
  encyclopedia.py   offline Thai Wikipedia (Kiwix ZIM via libzim)
  practice.py       code-generated practice questions
  briefing.py       teacher's briefing, names and numbers checked by code
  translate.py      home-language copies, number-checked (parked)
  boxes.py          OpenCV: finds answer boxes, decides blank vs written, cuts them out
  reader.py         vision model reads the cut-out boxes (reading only); no boxes found = retake
  marking.py        deterministic marking, error types, explanations, speech text
  tts.py            sherpa-onnx Thai TTS, segment cache, precompute
  thai_speech.py    numbers and maths symbols -> Thai words for the voice
  llm.py            minimal Ollama client (stdlib), image downscaling
  display.py        OLED elephant face, status, WiFi/app QR pages
  store.py          in-memory attempts, feed, replies, box state
  content.py        loads and validates lesson packs and roster
  schemas.py        Pydantic models mirroring API.md
  mock.py           contract-exact mock AI + chime audio
frontend/kid/       kids' app (mobile web)
frontend/teacher/   teacher dashboard
frontend/dev/       bare reference client for every endpoint
content/lessons/    18 lesson packs (JSON)
content/students.json  made-up class roster
content/worksheets/ printable A4 worksheets + build.py
tools/              synthetic worksheet photos, reader benchmark, blank-box experiment
tests/              pytest suite
deck/               pitch deck (PDF, PPTX) and pitch script
design/             visual direction mockups and earlier screenshots
docs/screenshots/   README screenshots
API.md              the contract between the two halves + decision log
khru-chang-hackathon-plan.md  the morning plan, kept for history (README and API.md describe what shipped)
docs/ai-build.md    who built what, with which AI agents, and the commits and PRs
```

## How we built it with AI

Two people, each working with AI coding agents, split along a written contract.

- **Harry: the box and its AI pipeline** (backend API and mock, vision read, code marking, Thai TTS, OLED face, Jetson setup, benchmark tools), built in **Claude Code** (one session, Claude Opus 5.5), which wrote the core itself and ran **Claude subagents in parallel**, each in its own git worktree, branch and PR: practice/briefing/celebrate (PR #17), the coding game backend (PR #30), the kids' app screens for D13/D14 (PR #31) and photo-realistic Blender test renders. No Codex was used: the team had no Codex credits, and the organisers changed the criterion to how AI was used to build the project.
- **Patrick: what people use and the story** (kids' app, teacher dashboard, 18 lesson packs and printable worksheets, the deck), built with **Claude Code agents**.
- **The contract first**: [`API.md`](API.md) fixed the endpoints, JSON shapes and content format before code, and the mock implemented the built endpoints exactly, so the frontends were built in parallel without the Jetson. Changes to the contract were logged as decisions ([decision log](API.md#9-decision-log)), e.g. widening grades to ม.3, multiple-choice marking, teacher replies, the offline encyclopedia.
- **PRs, AI code review and QC**: Patrick's side landed through pull requests, reviewed by an AI agent in the session before each PR was opened and checked by hand before merging. The review notes are not on GitHub.
- **Tests**: over 200 automated pytest tests guard the marking rules, error classification, lesson-pack checks and the teacher-reply flow; the backend also refuses to start on an invalid lesson pack.
- **Pre-existing code**: the low-level SSD1306 OLED driver (`oledkit`, in `~/jetson-lab/oledkit`, not in this repo) is pre-existing personal code, written and tested before the hackathon. The elephant face, moods, status line and QR pages (`backend/display.py`) were written today.
- **Evidence**: [`docs/ai-build.md`](docs/ai-build.md) maps each part to its owner, the agents used, and the commits and PRs.
- **The product itself runs on AI**: an on-device multimodal model reads the worksheets and answers lesson questions, bounded by code.

## Child safety and privacy

- Marking is done by code, never by the LLM; the LLM is told to copy what the child wrote, not to solve.
- No free-text AI output reaches a child for marking: marks and mistake explanations are code templates filled with code-checked values.
- Answers to questions are model text, constrained to the lesson first, then to an offline Thai Wikipedia article (named to the child and in the teacher's feed); anything else goes to the teacher, who can reply.
- Before the model sees a question, code checks it (and later every encyclopedia article title found) against a short hand-written list of topics not for young children (drugs, weapons, sex, violence and similar); a match goes to the teacher instead. This is a first line, not a complete filter: see Limits.
- No open web access; the teacher sees every question and every mark in the dashboard.
- An unclear photo gets "please take the photo again", not a guess.
- Children's photos, questions and results stay on the box; no accounts, no age-limited services. Roster names are made up. Shared phones never remember the child (every page open starts at the name picker).

## Limits and roadmap

- **The Thai has not yet been reviewed by a native speaker.** Treat all Thai text (lessons, templates, answers, the voice) as unreviewed; review by a Thai-speaking mentor is the next step.
- **Benchmark: synthetic and rendered photos, plus one real hand-drawn sheet, on the Jetson; no real children's handwriting yet.** 12 photo-realistic Blender renders of our printed maths worksheets (`tools/render_worksheets_blender.py`): 70/70 answers correct, every blank caught, about 3.2 s a sheet. A real phone photo of a hand-drawn sheet with open boxes: every box found, the blank caught (kept as a regression test). Multiple choice read from photos was not reliable (the model answered the questions instead of reading the circles), so multiple choice is answered by tapping in the app (D14); multiple-choice sheets are not in the benchmark. Earlier: 16 synthetic photos over 6 sheet types (`tools/make_test_worksheets.py`, scored by `tools/bench_reader.py`): 92/92 answers correct (was 87/92 with the whole-page reader), every blank detected, 3.3 s per sheet (was 5.5 s); reported in [f4ba629](https://github.com/Hha21/TSIN_Codex_Hack_FLOODTOWER/commit/f4ba629). The raw run output and the exact lesson list for these runs are not in the repo; the commands above regenerate a comparable set.
- **Real children's handwriting is not yet measured.** Beyond the synthetic set, the reader has only been tried on a few real photos; accuracy on real children's handwriting is unmeasured. Earlier tests showed it misreads Thai labels, which is why printed questions come from the lesson pack, not the photo.
- **A photo where the boxes aren't found must be retaken.** If `boxes.py` doesn't find exactly the sheet's number of answer boxes (a crooked, cropped or shadowed photo), the child is asked to retake it; there is no whole-page fallback for maths, since that reader was measured filling blanks. How often this happens on real classroom photos is not measured, and the raw output of the f4ba629 benchmark is not in the repo, so which path each photo took is not on record (`tools/bench_reader.py` prints it per photo: `boxes` or `none`).
- **Multiple-choice photos are not read.** In an informal test (not recorded in the repo), the model found coloured-in circles in rendered photos no better than chance, and with the questions in view it answered them itself instead of reading the child's marks. So multiple choice is answered by tapping in the app; only maths is marked from a photo.
- **The printed worksheet id is not checked.** On the maths box path the sheet is the one for the lesson the child opened; the box finder checks only the number of answer boxes, so a different sheet with the same layout would be read and marked against the wrong lesson.
- **LLM-reworded explanations are not wired in**; children hear the code templates.
- **TTS licence**: the MMS Thai voice is CC-BY-NC-4.0; a deployment needs a commercially licensed Thai voice.
- **State is in memory**; a restart clears the day's attempts.
- **Encyclopedia answers are not age-filtered beyond a short keyword list.** A question that matches a Thai Wikipedia article gets a model-written answer from it. The article is named in the teacher's feed, but these answers are not held for review. A proper age filter (an allow-list of topics, or teacher review before answering) is future work.
- **The teacher key covers only replies and reset.** `GET /api/dashboard` and `GET /api/briefing` show children's names and results to any device on the box's WiFi; the data stays in the school, but not only with the teacher.
- Roadmap: voice questions, explanations in Isan and Patani Malay for children whose home language isn't Central Thai, reading-aloud practice, lesson packs distributed through the DLTV network (an idea; we have no affiliation with DLTV or OBEC).

## Team and licence

Harry and Patrick, for the TSIN x OpenAI Codex Hackathon at Imperial College London, 28 Nov 2026.

No licence has been chosen yet, so all rights are reserved by the authors for now. Third-party parts keep their own licences (notably the `vits-mms-tha` voice, CC-BY-NC-4.0).
