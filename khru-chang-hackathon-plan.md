# Khru Chang (ครูช้าง): an offline AI teaching assistant for Thailand's small schools

> **This is the morning plan, kept for history.** [`README.md`](README.md) and [`API.md`](API.md) describe what shipped. Lines below that no longer match the code have been corrected or marked; where they differ, the README and API.md win.

**TSIN × OpenAI Codex Hackathon** · Sat 28 Nov 2026 · Skempton 164, Imperial College London
**Track:** Smart Cities and Global Connectivity, under the Smart Urban Services sub-challenge
**Team:** Harry + Patrick (2 people)

> **Pitch line:** "In Bangkok, parents pay for cram school. In a small school in Isan, one teacher teaches six grades. Khru Chang is a teaching assistant in a small box that runs without the internet."
>
> **One sentence:** A small box at the school runs its own WiFi. Children use any cheap phone or tablet to ask about today's lesson and to photograph their worksheets. A small AI model on the box marks the work and explains mistakes in simple spoken Thai, and the teacher sees who is stuck on what. Nothing leaves the school.

---

## 1. Event essentials

| | |
|---|---|
| Check-in | Sat 09:30 |
| Track briefings | 10:45–11:00. The judging booklet is released at the 10:00 opening. |
| Hacking | 11:00–17:30. Lunch is brought to the tables. |
| Mentor drop-ins | 13:30–15:30, online, 15 min per team. **Book a Thai speaker to check the Thai output.** |
| Pitch workshop | 15:30–16:00 |
| **Code freeze** | **17:30: deck + repository submitted** |
| First-round judging | Judges read decks and pick the **top 5 per track** |
| Pitches | 18:15–19:30. 3 min pitch + 2 min Q&A |
| Rules | Work must happen during the event. Any language, framework or dataset. |

**Judging:** five criteria, each worth 20% and marked 1–10.

| Criterion | How Khru Chang scores |
|---|---|
| Real-world impact | About 15,000 schools with fewer than 120 pupils (World Bank, 2017); around 64% of primary schools critically short of teachers (World Bank, 2016). About 1,500 stand-alone schools can't be merged (EEF, 2024), so they need help where they are. |
| Innovation | Turns Thailand's one-way satellite lessons (DLTV) into two-way ones. A small multimodal model on a box serves a whole classroom of cheap devices. Code does the marking; the model reads and explains. |
| Use of AI to build | The organisers changed this criterion from "use of Codex" to how AI was used to build the project. Harry's box and AI pipeline was built in a Claude Code session that also ran Claude subagents in parallel (each in its own git worktree and PR; no Codex was used); Patrick's apps, lessons and deck were built with Claude Code agents. Both worked through a written contract (`API.md`), PRs, AI-assisted review and QC, and over 200 automated tests. Evidence: [`docs/ai-build.md`](docs/ai-build.md). The product itself runs on AI: a small on-device model reads worksheets and answers questions. |
| Technical implementation | Photo → vision model reads the worksheet → code marks it and classifies the error → code-built Thai explanation (fixed templates) → Thai TTS, OLED face, teacher dashboard. All on edge hardware, plus a model benchmark. |
| Pitch and communication | An emotional hook, a live demo judges join from their own phones, and a character (an elephant face on the box). |

**The submission must cover:** problem statement, target users, proposed solution, working prototype, use of AI, potential impact, scalability.

---

## 2. The problem

- **Thailand has a small-schools crisis.** About 15,000 Thai schools have fewer than 120 pupils (World Bank, 2017). In 2016 the World Bank counted more than 31,000 schools nationwide, including 3,259 isolated small schools.
- **There aren't enough teachers.** The World Bank (2016) estimates around 64% of Thai primary schools are critically short of teachers, meaning fewer than one teacher per classroom. Some schools have one teacher for every subject, Grades 1–6. Teachers end up teaching several grades in one room (multi-grade teaching).
- **The results show it.** Grade 6 pupils at small schools scored lower on the national O-NET exams in every subject in the 2024 academic year (Thairath).
- **The government's answer is merging them.** The 2016 plan was to consolidate to about 15,854 schools (World Bank, 2016), but about 1,500 stand-alone schools, on islands or in highlands with no other school within 6 km, can't be merged (EEF, 2024). Those children need help in place.
- **Thailand already sends lessons by satellite, but only one way.** DLTV has broadcast lessons from Wang Klai Kangwon School in Hua Hin to rural classrooms since 1995, as a royal initiative. Children can watch, but they can't ask the lesson anything.
- **The inequality is stark.** Bangkok parents pay for cram schools (กวดวิชา) around Siam Square. Rural children get a stretched teacher, and most consumer AI requires users to be 13 or older anyway.

---

## 3. The solution

A Jetson box in the classroom. It runs its own WiFi, called "KhruChang", and needs **no internet**.

### For children (the kids' app)
The app is a web page the box serves over its WiFi, so there's nothing to install and any cheap phone or tablet works. A child picks their name and grade, then:
1. **Asks about today's lesson.** The answer comes back in simple Thai, as text and speech. Answers are **grounded in the lesson text** (from the lesson pack). If the question is outside the lesson, the answer is "ถามครูนะ" (ask your teacher) and the question is flagged to the teacher.
2. **Checks their worksheet.** The child photographs a maths worksheet. The upload uses `<input type="file" accept="image/*" capture>`, which works over plain HTTP, so no camera hardware is needed on the box.
   - The **vision model reads** each question and the child's answer.
   - **Code marks it.** It recomputes the correct answer and classifies the error, e.g. "27 + 15 = 32 → forgot to carry the ten".
   - **Code explains** each mistake in 1–2 encouraging Thai sentences, from fixed templates filled with code-computed values. (The morning plan had a small LLM reword these; that is not wired in, and the templates are what children hear.)
   - The explanation is **spoken aloud** with Thai text-to-speech.

### For the teacher (dashboard)
- Every child in the room across all grades, with their scores and what each is **stuck on** (e.g. "carrying in addition").
- A feed of questions the box couldn't answer, for the teacher to pick up.
- English subtitles for everything (used in the demo so judges can follow).

### On the box
- **Display A: Khru Chang's face**, an elephant (ช้าง) with moods: idle, listening, thinking, happy, encouraging.
- **Display B: status.** The WiFi name to join, the current grade and subject, and a star score such as "⭐ 4/5".

### Why it has to be a box at the school (the edge argument)
1. **Children's data stays in the school.** Photos, questions and learning records never leave the building.
2. **No age-limited accounts.** Primary-school children (ages 6–12) are below most chatbots' minimum age. The school owns the box, and the teacher is in charge.
3. **One box per school, not one subscription per child.** One GPU box serves every cheap device in the room. Phones only capable of a web browser get the same AI.
4. **It works in schools too remote to merge,** which are also where connectivity is weakest.
5. **It runs vision, language and speech at the same time,** locally on the box (speed not yet measured). A Raspberry Pi can't do this; a Jetson can, at 7–25 W.

### Content: the DLTV model, central production with local delivery
- **Lesson packs** (lesson text, suggested questions, worksheets) are written centrally, with AI help, and are to be reviewed by a teacher before use (the current ones have not been). They are loaded onto the box whenever there's a connection; after that the box runs offline. Today: 18 lessons from ป.1 adding to ม.3 equations, written by Patrick with AI assistance.

### Child safety
- Marking is done by code, never by the LLM; no free-text AI output reaches a child for marking.
- Answers come from the lesson text first, then an offline Thai encyclopedia with the source named (D7); anything else goes to the teacher.
- No open web access, and the teacher can see every conversation.
- A worksheet photo that's unclear gets a "please take the photo again" rather than a guess.

---

## 4. Demo plan (about 90 s, live)

1. The box is on the table. Khru Chang's face is idle and display B shows "WiFi: KhruChang". The teacher dashboard is on the laptop, showing three grades in one room.
2. **A judge joins the WiFi on their phone,** picks "ป.2 คณิต" (Grade 2 maths) and asks a question about today's lesson. The face switches to thinking, then the answer appears and is spoken through the laptop speakers or headphones (via the aux cable). English subtitles appear on the dashboard.
3. **The judge fills in a paper worksheet with a pen,** making one deliberate mistake, and photographs it. The face thinks, display B shows "⭐ 4/5", and the face turns encouraging. Khru Chang explains the carrying mistake aloud in Thai, and the dashboard updates: "stuck on: carrying in addition".
4. **"We've just cut the internet."** Disconnect the laptop's internet and run another worksheet. It still works.
5. Close on the benchmark slide and the scale story.

**Backup:** a pre-recorded demo video, made 16:00–17:00.

---

## 5. Architecture

```
            ┌──────────────── Jetson Orin Nano Super (offline, own WiFi "KhruChang") ────────────────┐
 Kids'      │ app.py (FastAPI)   serves the kids' app + teacher dashboard, JSON API                  │
 phones ──▶ │   ├── tutor.py      lesson Q&A grounded in the lesson pack text                         │
 (WiFi,     │   ├── reader.py     photo → vision model reads only the child's answers                 │
 photo      │   ├── marking.py    code recomputes, marks, classifies the error, template explanation  │
 upload)    │   ├── llm.py        Ollama client: gemma4:e2b-it-qat (vision + Thai), :11435            │
            │   ├── tts.py        Thai TTS (sherpa-onnx + MMS Thai voice) → WAV                       │
            │   ├── display.py    OLED A = elephant face (bus 7), OLED B = status (bus 1) via oledkit │
            │   └── store.py      in memory: attempts, feed, flagged questions, replies (lost on restart)│
            │ content/lessons/*.json   lesson packs (text, questions, worksheets), AI-assisted       │
            └─────────────────────────────────────────────────────────────────────────────────────────┘
   USB-C ── Harry's laptop: teacher dashboard in a browser; audio out to speakers / aux headphones
```

The Jetson has no audio jack. Audio is generated on the box as WAV and **played by the browser**, on the child's phone or on the laptop (speakers, or headphones via the aux cable).

### API contract

**[`API.md`](API.md) is the contract and the Harry ↔ Patrick work boundary.** It covers who owns what, every endpoint with example JSON, the lesson-pack and roster formats, the paper worksheet rules, the milestones, and how to run the mock. Endpoints:
- `GET /api/health`, `GET /api/students`, `GET /api/lessons`, `GET /api/lessons/{id}`
- `POST /api/ask`, `POST /api/worksheet`
- `GET /api/dashboard`, `GET /api/box`, `POST /api/reset`, `GET /audio/{id}.wav`

The mock (`KC_MOCK=1`) follows it exactly, so the frontend doesn't wait for the Jetson.

### Repository layout
```
backend/            runs on the Jetson (Python 3.10, FastAPI)
content/lessons/    lesson packs (JSON)
frontend/kid/       kids' app (mobile web, served by the backend)
frontend/teacher/   teacher dashboard
tools/              synthetic worksheet photos, reading benchmark
```

### Software stack
- **LLM + vision:** Ollama 0.40.19 running `gemma4:e2b-it-qat` (4.3 GB, vision + audio + text).
- **Marking:** plain Python. It recomputes arithmetic and classifies errors (forgot to carry, off by one, swapped digits, wrong operation).
- **TTS:** sherpa-onnx (has an aarch64 wheel for Python 3.10) with the prebuilt `vits-mms-tha` Thai voice. Licence CC-BY-NC-4.0, so fine for the hackathon but noted for scaling.
- **Web:** FastAPI + uvicorn (installed). Plain HTML/JS, mobile-first.
- **OLED:** `~/jetson-lab/oledkit` (already written and tested, including faces with moods).
- **Hotspot:** NetworkManager hotspot on the Jetson's WiFi card (rtl88x2ce supports AP mode).

### What we measured this morning (on the Jetson)
| Test | Result |
|---|---|
| gemma4:e2b-it-qat, short announcement in Thai, Burmese or Malay | 1.2–2.9 s, all facts kept, clean script (best of the 4 models tested) |
| qwen3.5:4b / qwen3.5:2b / gemma3:4b | Slower or broken in Burmese; gemma3 mixed in other scripts |
| gemma4 vision reading a photo of a Thai document | Numbers read correctly; **Thai labels misread**; its own arithmetic was wrong |
| Memory | Model + vision ≈ 6.2 GB of 7.4 GB. The first image request ran out of memory when the page cache was full. |

**Lesson for the design:** the model reads, code does the maths, and the model explains using values supplied by code. A different model checks the meaning, because a model is too lenient when it checks its own output. (Not built: the code checks numbers and names instead; see `backend/briefing.py` and `backend/translate.py`.)

### Model benchmark (afternoon)
- **Test set:** about 20 worksheet photos (handwritten, some deliberately messy) plus about 20 lesson questions.
- **Metrics:** % of answers read correctly; % of marks correct; quality of the Thai explanations (checked by the Thai-speaking mentor); seconds per worksheet on the Jetson.
- **Status:** not run yet; no accuracy or speed numbers exist (README, "Limits and roadmap").

---

## 6. Work split

| Harry (+ Claude): the box and the AI | Patrick: what people use, and the story |
|---|---|
| Backend API + mock mode (`app.py`) | Kids' app (pick name → lesson → ask / photo upload → answer + audio) |
| Worksheet pipeline: read → mark → explain | Teacher dashboard (students, stuck-on, feed, English subtitles) |
| Lesson Q&A grounded in packs | Lesson packs + worksheets content (AI-assisted), printed or handwritten worksheets |
| Thai TTS, OLED face + status | Elephant face design for the OLED (64 px, one-bit) |
| Jetson setup: Ollama service, hotspot | Deck, demo video, pitch script |
| Model benchmark | Book the Thai-speaking mentor; collect the mentor's feedback |

---

## 7. Timeline (from 11:50)

| Time | Harry (+ Claude) | Patrick |
|---|---|---|
| 11:50–12:30 | Repo scaffold + mock API. Jetson: DNS, Ollama, sherpa-onnx + Thai voice. Handwriting test. | Read this plan. Kids' app skeleton against the mock API. **Book the mentor.** |
| 12:30–13:30 | Worksheet pipeline + lesson Q&A + TTS working on the Jetson. OLED face + status. | Kids' app: upload, answer, audio. Teacher dashboard. Write 2–3 worksheets. |
| 13:30–15:30 | **Mentor (Thai speaker): check the Thai explanations and TTS.** Integration, hotspot, benchmark. | Point the frontend at the real API. Elephant face. Deck draft. |
| 15:30–16:00 | Pitch workshop | Pitch workshop |
| 16:00–17:00 | **No new features.** Fix bugs, rehearse the demo. | Record the demo video, finish the deck. |
| 17:00–17:30 | README, final push | Final deck, **submit by 17:30** |
| 18:15+ | Pitch (if top 5): 3 min + 2 min Q&A | |

---

## 8. Hardware

**What we have**
- [x] NVIDIA Jetson Orin Nano Super Developer Kit + 19V adapter, NVMe SSD
- [x] 2× SSD1306 OLED (128×64, I2C) + jumper wires
- [x] Laptop (dashboard; audio out through speakers, or headphones via the aux cable) + USB-C cable to the Jetson
- [x] Phones (the kids' app, and the camera via photo upload)
- [ ] Paper + pens for worksheets (a printer if the venue has one; otherwise handwrite them)

**Not needed:** webcam, speaker.

**OLED wiring** (40-pin header, Raspberry Pi layout; go by the labels on the module). See `~/jetson-lab/PINOUT.md`.

| OLED | Display A: face (bus 7) | Display B: status (bus 1) |
|---|---|---|
| GND | Pin 6 | Pin 30 |
| VCC (3.3 V) | Pin 1 | Pin 17 |
| SCL | Pin 5 | Pin 28 |
| SDA | Pin 3 | Pin 27 |

Check: `i2cdetect -y -r 7` and `i2cdetect -y -r 1` should each show `3c`.

---

## 9. Jetson setup status

- [x] Power mode MAXN_SUPER
- [x] Ollama 0.40.19 in user space (`~/ollama-v40`, port 11435, models in `~/ollama/models`): `gemma4:e2b-it-qat`, `qwen3.5:4b`, `qwen3.5:2b`
- [x] FastAPI + uvicorn installed (user site-packages)
- [x] Internet through the laptop: laptop iptables NAT (lost when the **laptop** reboots) + Jetson DNS via `resolvectl` (lost when the **Jetson** reboots)
- [ ] Ollama 0.40.19 starts at boot (user systemd service, or upgrade the system install with sudo)
- [ ] sherpa-onnx + `vits-mms-tha`
- [ ] Both OLEDs wired and detected
- [ ] Thai font for the OLEDs (or keep them to English and numbers)
- [ ] Hotspot "KhruChang" (`nmcli dev wifi hotspot`, may need sudo)

---

## 10. Deck outline (covers all seven required items)

1. **Hook:** "One teacher, six grades." A photo or illustration of a multi-grade classroom; Bangkok cram schools vs a small school in Isan.
2. **Problem:** about 15,000 small schools (2017), 64% of primary schools short of teachers (2016), the O-NET gap, mergers, and the about 1,500 stand-alone schools that can't be merged (2024).
3. **Target users:** children in Grades 1–6 at small schools, multi-grade teachers, school directors, the education area offices.
4. **Solution:** Khru Chang. Ask about today's lesson, check your worksheet, and the teacher sees who's stuck.
5. **Why a box at the school:** children's data stays local, no age-limited accounts, one box per school, works where connectivity is worst.
6. **Demo:** live or recorded.
7. **How it works:** architecture; the model reads, code marks, code explains; Thai TTS; the face.
8. **Model benchmark:** reading accuracy, marking accuracy, explanation quality (mentor-checked), seconds per worksheet.
9. **How we used AI to build it:** two people, each with an AI coding agent, working to a shared contract (`API.md`) with PRs, reviews and over 200 tests (see `docs/ai-build.md`); plus the on-device model in the product.
10. **Impact and scale:** about 15,000 small schools; DLTV classrooms as a ready-made distribution network; hardware built on a $249 Jetson Orin Nano Super dev kit (plus storage and one or two small OLEDs), roughly 7–25 W (could run on solar). Roadmap: voice questions, Isan and Patani Malay explanations for children whose home language isn't Central Thai, reading-aloud practice.
11. **Close:** "The satellite brings the lesson. Khru Chang lets the children ask it questions."

**Framing note:** present Khru Chang as **supporting** the teacher (a teaching assistant), never replacing them.

---

## 11. Risks and fallbacks

| Risk | Fallback |
|---|---|
| Handwriting misread | Worksheet with clear answer boxes; the model says "unclear" → "please retake the photo"; the teacher sees every mark in the dashboard |
| Vision request runs out of memory | Resize photos to ≤1024 px; keep one model loaded; `sudo sysctl -w vm.drop_caches=3` before the demo |
| Thai explanations wrong or unnatural | Code-supplied values + template fallback; native-speaker (mentor) review not yet done, next step |
| Thai TTS poor | Show text only; pre-generate audio for fixed phrases |
| Hotspot fails | `ssh -L 0.0.0.0:8000:localhost:8000 jetson` on the laptop so phones on the venue WiFi can reach the box through the laptop; or run the kids' app in the laptop browser |
| OLED wiring problems | Show the face and status in the dashboard as on-screen copies of the displays |
| Running out of time | Cut lesson Q&A detail and the benchmark first. **Keep: photo → marked → spoken Thai explanation + face + dashboard.** |

---

## Sources
- [World Bank (2016): Thailand's small school challenge and options for quality education](https://blogs.worldbank.org/en/eastasiapacific/thailand-s-small-school-challenge-and-options-quality-education)
- [World Bank (2017): Providing better education for children in Thailand's small schools](https://blogs.worldbank.org/en/eastasiapacific/providing-better-education-children-thailand-s-small-schools)
- [Bangkok Post: Small schools to shut to 'solve' teacher shortage](https://www.bangkokpost.com/thailand/general/1548638/small-schools-to-shut-to-solve-teacher-shortage)
- [Thairath: small-school O-NET scores (2024)](https://en.thairath.co.th/scoop/infographic/2907838)
- [EEF (2024): 4 proposals for the future of small community schools](https://en.eef.or.th/2024/11/15/4-proposals-for-the-future-of-small-community-schools/)
- [The Thaiger: student enrolment drop, small schools struggle](https://thethaiger.com/news/national/thailand-faces-student-enrolment-drop-small-schools-struggle)
- [IRRODL: DLTV satellite distance learning in Thailand](https://erudit.org/en/journals/irrodl/2008-v9-n3-irrodl05521/1071660ar.pdf)
- [ICCE: eDLTV offline e-learning system](https://library.apsce.net/index.php/ICCE/article/download/2676/2552/3640)
- [k2-fsa/sherpa-onnx TTS models (vits-mms-tha)](https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models)
- [Hugging Face: facebook/mms-tts-tha](https://huggingface.co/facebook/mms-tts-tha)
- [SparkFun: Jetson Orin Nano Super Developer Kit ($249)](https://www.sparkfun.com/nvidia-jetson-orin-nano-developer-kit.html)
