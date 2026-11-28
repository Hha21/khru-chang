# FloodTower: an offline AI co-pilot for the village headman

**TSIN × OpenAI Codex Hackathon** · Sat 28 Nov 2026 · Skempton 164, Imperial College London
**Track:** Smart Cities and Global Connectivity, under the Smart Urban Services sub-challenge
**Team:** Harry + friend (2 people)

> **Pitch line:** "In Hat Yai, the flood flag stayed green and the phones went dead. Our tower keeps watching, and keeps talking."
>
> **One sentence:** An offline AI co-pilot for the village headman that watches the river, warns everyone in their own language and organises the response, even when the power and phone networks are down. Everything runs on one ~$249 box with a small local LLM.

---

## 1. Event essentials

| | |
|---|---|
| Kick-off | Fri 27 Nov, 15:00–16:30, online. Track Q&As with Techsauce and SEA Bridge. Attend. |
| Check-in | Sat 09:30 |
| Track briefings | 10:45–11:00. The judging booklet is released at the 10:00 opening. |
| Hacking | 11:00–17:30. Lunch is brought to the tables. |
| Mentor drop-ins | 13:30–15:30, online, 15 min per team. **Book early.** |
| Pitch workshop | 15:30–16:00 |
| **Code freeze** | **17:30: deck + repository submitted** |
| First-round judging | Judges read decks and pick the **top 5 per track** |
| Pitches | 18:15–19:30. 3 min pitch + 2 min Q&A |
| Rules | Work must happen during the event. Any language, framework or dataset. |

**Judging:** five criteria, each worth 20% and marked 1–10.

| Criterion | How FloodTower scores |
|---|---|
| Real-world impact | A recent disaster with deaths. 75,000 existing village towers to deploy on. Clear users: headman, villagers, migrants, tourists. |
| Innovation | Offline, multilingual, on-device LLM. Reads the existing painted gauges, so no new sensors. Keeps a human in the loop. |
| Use of Codex | Claude Code orchestrates the Codex CLI for implementation and tests, with a full log (section 9). |
| Technical implementation | Vision → deterministic rules → LLM with fact checks → TTS, OLED and WiFi hotspot, all on edge hardware. Plus a model benchmark. |
| Pitch and communication | Emotional hook, live demo, and judges can join the hotspot from their own phones. |

**The submission must cover:** problem statement, target users, proposed solution, working prototype, use of Codex, potential impact, scalability.

---

## 2. The problem

- **Hat Yai, November 2025.** About 630 mm of rain fell in three days. A colour-coded flood flag on a bridge stayed green, officials said the city would be fine, and many people did not evacuate. At least 162 people died across nine provinces.
- **The networks failed first.** Electricity and water were cut, taking down communication services that depend on power. Mobile signals were "very weak" across flooded areas, which hampered rescues.
- **Who was left out:**
  - Migrant workers and renters, since compensation went only to registered residents.
  - Around 4,000 Malaysian tourists stranded in Songkhla hotels.
  - People whose documents were lost in the flood. To claim compensation they needed a letter from the village headman.
- **Rumours spread.** Hat Yai hospital had to publicly address online rumours about the death toll.
- **The infrastructure already exists.** Thailand is relaying government emergency alerts through **75,000 village broadcast towers**. But each tower depends on a person seeing the danger and deciding to speak.
- **It's happening now.** The disaster agency has 14 southern provinces on flood alert for **27–30 Nov**, the hackathon weekend.

---

## 3. The solution: Watch → Warn → Coordinate → (Recover)

A Jetson box at the village broadcast tower. It needs **no internet** to work.

### Watch
- A camera reads the **painted water-level gauge that already exists** on the bridge or canal wall. OpenCV finds the waterline. There's nothing new to install beyond a camera.
- It tracks the water level (cm) and how fast it's rising (cm/hour) around the clock.

### Warn
- **Deterministic rules decide the alert level:** GREEN, AMBER or RED, based on level and rate thresholds. The LLM never makes the safety decision.
- **Human in the loop:**
  - At **AMBER**, it alerts the headman and waits for him to confirm an announcement.
  - At **RED**, or if the headman hasn't responded within *N* minutes, it **announces automatically**, because the headman may be asleep, stranded or out of signal.
- The **local LLM writes the announcement** for the actual situation: "Water rose 30 cm in the last hour. Move to the temple hall now."
- **TTS speaks it over the tower loudspeaker** in **Thai → Burmese → Malay** (English for the demo subtitles).
- **The OLED on the box** shows the alert level and the water reading.

### Coordinate
- **"FloodTower" WiFi hotspot.** Phones still have battery when the mobile network is dead. The Jetson runs a local WiFi network with no internet behind it and serves a chat page. Villagers can ask "Is the road to the hospital passable?" or "Where's the nearest shelter?" and get answers from the live readings and the village information sheet, in their own language.
- **Door-knock list.** At AMBER, the LLM ranks the households known to have bedridden elderly people, babies or disabled residents. The list goes to volunteers' phones over the local WiFi and **never over the loudspeaker**, for privacy.
- **Verified status only.** Announcements and chat answers use only the tower's own readings, which counters rumours.
- **Short status report.** The LLM keeps a log and turns it into a very short summary for rescue teams, small enough for SMS or radio when a connection briefly returns. *(Stretch goal.)*

### Recover (roadmap only, not built)
- After the flood, the same box interviews residents by voice and drafts the headman's letters of support for compensation claims.

### Why a small local LLM is the core of the design
1. **It works when everything else has failed.** Cloud AI is unreachable during a flood, so on-device is the only option.
2. **One model speaks everyone's language.** Thai villagers, migrant workers from Myanmar, Cambodia and Laos, and tourists. No translator is needed for every language and every situation.
3. **Sensitive data stays in the village.** The vulnerable-household list never leaves the box.
4. **It's cheap and low-power.** About a $249 dev kit drawing about 25 W, and it could run from a battery or solar.

### Making the multilingual output trustworthy
- **Fact slots.** Level, rate, action and shelter name are fixed values filled in by code. The LLM only writes the sentence around them.
- **Back-translation check.** The model translates its announcement back to English, and code checks the key facts survived (numbers, place names, action).
- **Template fallback.** If the check fails or the LLM errors, a pre-written template goes out instead. **A warning always goes out.**
- **Weak languages.** If TTS for a language is poor, show it as text on the hotspot page instead of speaking it.

---

## 4. Demo plan

**The setup:** the webcam points at a laptop or monitor playing footage or an animation of a river rising past a painted gauge. The vision pipeline runs for real on that video. A video file can also be fed straight into OpenCV as a backup.

**The live sequence (about 90 s):**
1. The river starts calm. The OLED shows **GREEN · 40 cm · +2 cm/h**.
2. The water rises and the OLED shows **AMBER**. The headman dashboard shows "Confirm announcement?" plus the door-knock list. Nobody confirms.
3. The level hits **RED** and the system escalates automatically. The speaker announces in **Thai, then Burmese, then Malay**, with English subtitles on screen.
4. **Pull the network cable.** "We've just cut the internet." The water rises again and the tower still speaks.
5. **A judge joins "FloodTower" WiFi on their phone**, picks a language and asks "Where should I go?" The local LLM answers.
6. Optional: a **Hat Yai replay**, run on a reconstructed November 2025 timeline: "it would have warned residents X hours before the water arrived."

**Be upfront:** say in the pitch that the river is recorded footage. Everything after the camera is live.

---

## 5. Architecture

```
            ┌─────────────────────── Jetson Orin Nano Super (offline) ───────────────────────┐
 Webcam ──▶ │ vision.py        waterline detection (OpenCV) → level_cm, rate_cm_h            │
 (or video) │     │                                                                          │
            │     ▼                                                                          │
            │ rules.py         GREEN / AMBER / RED state machine + headman escalation timer  │
            │     │                                                                          │
            │     ▼                                                                          │
            │ announcer.py     fact slots → local LLM (Ollama / llama.cpp) → back-translation │
            │     │            check → fallback templates                                    │
            │     ├──▶ tts.py ──▶ Bluetooth speaker (USB sound card backup)                   │
            │     └──▶ oled.py ─▶ SSD1306 OLED (I2C, 40-pin header)                           │
            │                                                                                │
            │ api.py (FastAPI) ◀── chat page + headman dashboard (served over the Jetson's   │
            │                      own WiFi hotspot "FloodTower")                            │
            │ village.json     shelters, contacts, routes, vulnerable households (made up)   │
            └────────────────────────────────────────────────────────────────────────────────┘
   Ethernet ── Harry's laptop (SSH / VS Code Remote; shares internet for development only)
```

### API contract (agree on this at 11:00, so both sides build against fake versions)
| Endpoint | Request | Response |
|---|---|---|
| `GET /status` | – | `{level_cm, rate_cm_h, alert, updated_at}` |
| `POST /ask` | `{question, lang}` | `{answer}` |
| `GET /announcements` | – | `[{time, lang, text, source: "llm"/"template"}]` |
| `GET /doorknock` | – | `[{household, reason, priority}]` |
| `POST /confirm` | `{announcement_id}` | `{ok}` (headman approves) |

### Software stack (pick on Friday)
- **LLM runtime:** Ollama or llama.cpp, with a 4-bit quantised model of roughly 2–4B parameters. The Jetson has 8 GB of memory shared between CPU and GPU.
- **Candidate models:** Gemma 4 E2B/E4B, a small Qwen, and a small Typhoon (Thai-specialised) if one fits.
- **Vision:** OpenCV. Waterline found by colour/edge detection against a high-contrast gauge.
- **TTS:** test Meta MMS-TTS (Thai, Burmese, Malay voices) on the Jetson. Fallback: pre-recorded template audio.
- **Web:** FastAPI plus a single mobile-friendly HTML page.
- **OLED:** `luma.oled` over I2C.
- **Hotspot:** NetworkManager hotspot on the Jetson's built-in WiFi card.

### Model benchmark (written on Saturday; Friday is informal testing only)
- **Test set:** 10 alert scenarios × {Thai, Burmese, Malay} × 2–3 candidate models.
- **Metric:** % of safety facts (numbers, place, action) kept after back-translation.
- **Also record:** response time on the Jetson.
- **The resulting slide:** "We tested 3 edge models and chose X because it kept N% of safety facts in Burmese at Y s per announcement."

---

## 6. Work split

| Harry: the box and the AI | Friend: what people use, and the story |
|---|---|
| Waterline detection (`vision.py`) | WiFi chat page (language picker → `/ask`) |
| Alert rules + escalation timer (`rules.py`) | Headman dashboard (status, confirm button, door-knock list) |
| Local LLM announcer: fact slots, back-translation check, templates | Made-up village data (`village.json`): shelters, contacts, routes, households |
| TTS + speaker, OLED | Rising-river video/animation for the demo |
| Model benchmark script + results | Deck, demo video, pitch script |
| Jetson integration, hotspot, API (`api.py`) | **Codex log** (screenshots, tasks, tests, fixes) |

**Codex workflow:** Claude Code orchestrates and calls the **Codex CLI** (non-interactive `codex exec`) to implement each module and write its tests. Keep evidence of this:
- `CODEX_LOG.md` in the repo: task given, what Codex produced, what was fixed.
- Commits attributing Codex's work.
- Screenshots of Codex runs.
- Tests written by Codex.

---

## 7. Saturday timeline

| Time | Harry | Friend |
|---|---|---|
| 10:00–11:00 | Opening, booklet, briefings. Check the booklet for anything that changes scope. | Same |
| 11:00–11:30 | Repo + AGENTS.md, agree the API, confirm Jetson SSH + models at the venue | Repo, mock API, book a **mentor slot** |
| 11:30–13:30 | Vision + rules + announcer on video input | Chat page + dashboard against the mock API, village data |
| 13:30 | **Mentor (Thai speaker): judge the Thai announcements** | Same |
| 13:30–15:30 | Run the whole pipeline on the Jetson: TTS, OLED, hotspot, benchmark | Point the frontend at the real API; demo video footage |
| 15:30–16:00 | Pitch workshop | Pitch workshop |
| 16:00–17:00 | **No new features.** Fix bugs, rehearse the demo | Record the demo video, build the deck |
| 17:00–17:30 | README, final push | Final deck, **submit by 17:30** |
| 18:15+ | Pitch (if top 5): 3 min + 2 min Q&A | |

---

## 8. Hardware

### Already have
- [x] **NVIDIA Jetson Orin Nano Super Developer Kit** + its **19V power adapter** (mains power for the demo)
- [x] Bluetooth speaker (has auto-sleep: see checklist)
- [x] Laptop (ASUS G14, Ubuntu) + charger
- [x] Phone (hotspot backup)

### Ordered
- [ ] **NVMe SSD** (M.2 2280; slots run at PCIe Gen3). If it isn't set up by Friday, run from the SD card and migrate later.
- [ ] **ELEGOO 0.96" SSD1306 OLED, 128×64, I2C, 3-pack** (includes jumper wires)
- [ ] **USB external sound card** (3.5 mm adapter), backup audio path

### Still to buy (if not done)
- [ ] **USB webcam** (1080p UVC; wide-angle is a bonus). **Essential.**
- [ ] Short **ethernet cable** (development link + the cable-pull moment)
- [ ] Aux cable (speaker → USB sound card), if the speaker has aux-in

### Bring on the day
- [ ] Jetson + 19V adapter + SD card (+ SSD installed)
- [ ] Webcam + something to hold it steady (phone tripod, clamp or tape)
- [ ] OLED (+ a spare) + jumper wires, already wired and tested
- [ ] Bluetooth speaker (fully charged) + USB sound card + aux cable
- [ ] Ethernet cable
- [ ] Laptop + charger (SSH, VS Code Remote, plays the river video)
- [ ] Extension lead
- [ ] USB hub (optional; the Jetson has 4× USB-A)
- [ ] Phone (hotspot + demo of the "FloodTower" WiFi page)

**OLED wiring** (the 40-pin header uses the Raspberry Pi layout; wire by the labels on the board):

| OLED | Jetson header |
|---|---|
| GND | Pin 6 |
| VCC | Pin 1 (3.3V) |
| SCL | Pin 5 |
| SDA | Pin 3 |

**No monitor:** the Jetson only outputs DisplayPort, so work headless over SSH.

---

## 9. Pre-event checklist (Thu/Fri): environment only, no project code

**Jetson access**
- [ ] Laptop wired connection → IPv4 → **"Shared to other computers"**; `ssh <user>@<jetson>.local` (or find the `10.42.0.x` address with `ip neigh`)
- [ ] Backup: USB-C link at `ssh <user>@192.168.55.1`. Test it.
- [ ] VS Code Remote-SSH works; `tmux` installed

**Software environment**
- [ ] JetPack up to date; Super mode (25 W) power profile enabled
- [ ] Ollama or llama.cpp installed; **2–3 candidate models downloaded**
- [ ] Informally try each model's Thai, Burmese and Malay output
- [ ] Thai/Burmese/Malay **TTS** runs on the Jetson (MMS-TTS or another option); note which voices are usable
- [ ] OpenCV reads the webcam (`cv2.VideoCapture(0)`)
- [ ] Python packages installed: FastAPI, uvicorn, luma.oled, opencv

**Hardware checks**
- [ ] OLED: `i2cdetect` shows it (usually `0x3C`); a "hello" test displays
- [ ] Bluetooth speaker paired with `bluetoothctl` and marked **trusted** (auto-reconnects after reboot)
- [ ] Speaker auto-sleep: disable it, or plan a quiet keep-alive sound every few minutes
- [ ] USB sound card plays audio (backup)
- [ ] The Jetson's WiFi can run a **hotspot** while ethernet is connected to the laptop

**Tools and accounts**
- [ ] Claude Code + Codex CLI installed and logged in on the laptop; credits activated
- [ ] Both teammates **registered individually on Luma** (required for Codex credits)
- [ ] GitHub repo created (empty) and both have access

**Research (allowed in advance)**
- [ ] Hat Yai Nov 2025 timeline (rain, water levels, when warnings were issued) for the replay
- [ ] Find or plan rising-river gauge footage (check you're allowed to use it) or plan an animation
- [ ] Notes on real Thai flood procedures (DDPM hotline 1784, LINE @1784DDPM) for the village data
- [ ] Attend the **Friday 15:00 online kick-off**

---

## 10. Deck outline (covers all seven required items)

1. **Hook:** "The flag stayed green." Hat Yai, Nov 2025: deaths, and power and phones down.
2. **Problem:** warnings depend on one person deciding, and fail when networks fail. Migrants and tourists are left out.
3. **Target users:** the village headman, villagers, migrant workers, tourists, volunteers, rescue teams.
4. **Solution:** Watch → Warn → Coordinate (→ Recover). An offline AI co-pilot at the existing tower.
5. **Why a local LLM:** works offline, speaks every language, data stays local, ~$249 at ~25 W.
6. **Demo:** live or recorded video.
7. **How it works:** architecture diagram, deterministic rules, fact slots + back-translation check.
8. **Model benchmark:** facts kept per language per model, plus response time.
9. **Use of Codex:** Claude Code → Codex CLI workflow, tasks, tests, bugs fixed (from `CODEX_LOG.md`).
10. **Impact and scale:** 75,000 existing towers, the cheapest version is camera-only, possible partnerships with the DDPM and the PRD village broadcasting network. The roadmap: radio links between upstream gauges and the tower, Recover mode.
11. **Ask / close:** "Our tower keeps watching, and keeps talking."

**Framing note:** AIS (a mobile operator) is a partner in this track. Present the tower as *complementing* mobile networks, not replacing them.

**Pitch-day caveat:** Hat Yai is a city, while village towers are mostly rural. Frame Hat Yai as showing the failure, and rural flood-prone areas (like the provinces on alert this weekend) as where it gets deployed.

---

## 11. Demo video storyboard (~2 min, recorded 16:00–17:00)

| Time | Shot |
|---|---|
| 0:00–0:15 | Title card: "Hat Yai, November 2025. The flood flag stayed green." Key facts on screen. |
| 0:15–0:30 | The problem: power and phones down; warnings depend on one person. |
| 0:30–0:45 | The box: Jetson, camera, OLED, speaker. "Everything runs locally." |
| 0:45–1:15 | River rises → OLED goes AMBER → dashboard shows the confirm request + door-knock list → RED → automatic announcement in Thai, Burmese and Malay (subtitled). |
| 1:15–1:30 | Ethernet pulled → still works. |
| 1:30–1:45 | Phone joins "FloodTower" WiFi, asks a question in Burmese, gets an answer. |
| 1:45–2:00 | Benchmark slide, Codex workflow, "75,000 towers" scale line, close. |

---

## 12. Risks and fallbacks

| Risk | Fallback |
|---|---|
| Jetson won't connect at the venue | USB-C link (`192.168.55.1`); phone hotspot; worst case, run the whole pipeline on the laptop |
| Local LLM too slow or poor in Burmese | Smaller model; show Burmese as text only; templates for audio |
| Thai/Burmese TTS unusable on the Jetson | Pre-recorded template audio clips; text on the hotspot page |
| Waterline detection unreliable | High-contrast gauge in the video; feed the video file directly; a manual level slider as a last resort (declared) |
| Bluetooth speaker drops or sleeps | USB sound card + aux cable |
| Hotspot mode fails | Serve the chat page over the ethernet link or phone hotspot; explain the hotspot design on a slide |
| Running out of time | Cut the door-knock list and the status report first. **Keep: vision → rules → LLM → speaker/OLED + cable pull.** |

---

## Sources
- [Mongabay: Hat Yai picks up the pieces (Feb 2026)](https://news.mongabay.com/2026/02/thailands-hat-yai-picks-up-the-pieces-in-wake-of-devastating-floods-analysis/)
- [Khaosod English: Hat Yai flood, a flood of failures](https://www.khaosodenglish.com/featured/2025/11/30/hat-yai-flood-a-flood-of-failures-and-irresponsibilities/)
- [True Blog: connectivity during the Hat Yai flooding](https://www.true.th/blog/en/hat-yai-flood-2025/)
- [The Vibes: Hatyai lies in darkness](https://www.thevibes.com/articles/world/116285/hatyai-lies-in-darkness)
- [Nation: Hat Yai flood crisis, how to seek help (signal issues)](https://www.nationthailand.com/news/general/40058824)
- [Nation: Hat Yai hospital addresses death toll rumours](https://www.nationthailand.com/news/general/40058796)
- [Malay Mail: Malaysian tourists stranded in Hat Yai](https://malaymail.com/news/malaysia/2025/11/22/sos-need-food-milk-and-nappies-malaysian-family-call-for-help-on-social-media-as-flood-traps-hundreds-in-hatyai-hotels-video/199345)
- [Pattaya Mail: nationwide village broadcast system (75,000 towers)](https://www.pattayamail.com/thailandnews/thai-government-launches-nationwide-village-broadcast-system-489366)
- [Nation: DDPM flood alert for 27–30 Nov 2026](https://www.nationthailand.com/news/general/40073922)
- [NVIDIA: Jetson Orin Nano dev kit hardware layout](https://docs.nvidia.com/jetson/orin-nano-devkit/user-guide/hardware_layout.html)
- [SparkFun: Jetson Orin Nano Super Developer Kit ($249)](https://www.sparkfun.com/nvidia-jetson-orin-nano-developer-kit.html)
- [Typhoon models (SCB 10X, Thai LLMs)](https://huggingface.co/collections/scb10x/typhoon-ocr)
