# Khru Chang (ครูช้าง): pitch script and Q&A prep

3:00 pitch: about 285 spoken words plus a 60-second live demo on slide 6. This file is the current text. The deck's speaker notes (and slides 5 and 10) are an older draft that differs in these places: slide 5's "$249" (on the slide and in its notes) and "a few seconds per answer" (speed is not measured; the box is built on a $249 dev kit plus storage and OLEDs), slide 10's "$249 per school" and "Subjects beyond maths" tile (worksheets in science, Thai and English are already marked, D6), the slide 6 notes' demo question, slide 8's "no numbers yet" (there is now one synthetic run, below), slide 9's "AI code review" (the review ran in the agent session; the notes are not on GitHub), and the close slide's Q&A answers 4, 7, 9 and 10. Where they differ, this file is right.
Slide 8 now gives one scoped result: synthetic photos only, one run on the Jetson (commit f4ba629); real children's handwriting is not yet measured. The Thai has not yet been reviewed by a native speaker.

| # | Slide | Time | Length |
|---|---|---|---|
| 1 | One teacher, six grades | 0:00–0:12 | 12 s |
| 2 | The problem | 0:12–0:32 | 20 s |
| 3 | Target users | 0:32–0:42 | 10 s |
| 4 | The solution | 0:42–0:57 | 15 s |
| 5 | Why a box at the school | 0:57–1:12 | 15 s |
| 6 | **Live demo** | 1:12–2:12 | 60 s |
| 7 | How it works | 2:12–2:20 | 8 s |
| 8 | Benchmark: in progress | 2:20–2:32 | 12 s |
| 9 | Use of AI to build it | 2:32–2:40 | 8 s |
| 10 | Impact and scale | 2:40–2:54 | 14 s |
| 11 | Close | 2:54–3:00 | 6 s |

## Script

**1. One teacher, six grades (0:00–0:12)**
In Bangkok, parents pay for cram school. In a small school in Isan, one teacher teaches six grades in one room. We built that teacher an assistant: Khru Chang.

**2. The problem (0:12–0:32)**
Thailand has about fifteen thousand schools with fewer than 120 pupils, and in 2016 the World Bank found sixty-four percent of primary schools critically short of teachers. Their pupils score lower on O-NET in every subject. About fifteen hundred stand-alone schools can't be merged, so those children need help where they are.

**3. Target users (0:32–0:42)**
Our users are children from Grade 1 to Grade 9 in these schools, and the multi-grade teacher, who stays in charge.

**4. The solution (0:42–0:57)**
A child asks about today's lesson or photographs a worksheet, and Khru Chang explains in spoken Thai. The teacher sees who is stuck on what. It supports the teacher; it never replaces them.

**5. Why a box at the school (0:57–1:12)**
It's a box built on a 249-dollar Jetson dev kit, with its own WiFi. Children's data never leaves the school, there are no age-limited accounts, one box serves every cheap phone, and it works where the internet doesn't.

**6. Live demo (1:12–2:12): cue sheet, not a script**
1. A judge joins the WiFi "KhruChang" on their phone and picks Fah, ป.2 maths.
2. The judge taps a suggested question. Khru Chang answers; tap play to hear it.
3. The judge photographs the paper worksheet with one deliberate mistake. Result 4/5, the carrying mistake explained aloud. Point at the dashboard: "stuck on: carrying".
4. Say "We've just cut the internet." Disconnect and run one more question: it still works.
5. The judge asks ช้างสูบบุหรี่ได้ไหม ("can elephants smoke?"). Khru Chang says ถามครูนะ and flags it, because the code blocklist sends any question about cigarettes to the teacher (on the real box and the mock alike; ช้างกินอะไร is not a good choice, as the real box answers it from Wikipedia). On the dashboard, the teacher replies; the reply appears on the child's phone. Rehearse this on the box before the pitch.

Backup: the recorded demo video.

**7. How it works (2:12–2:20)**
The model reads the photo; plain code marks it and builds the Thai explanation, so no free-text AI reaches a child for marking.

**8. Benchmark: in progress (2:20–2:32)**
One run on the box, synthetic photos only: 92 of 92 answers right, every blank caught, 3.3 seconds a sheet. Code finds the boxes and spots the blanks; the model only reads the handwriting. Real children's handwriting is not measured yet. And to be plain: the Thai hasn't yet been reviewed by a native speaker; that review is our next step.

**9. Use of AI to build it (2:32–2:40)**
Codex agents built the box's pipeline, Claude Code agents built the apps and lessons, and the box runs its own model.

On the slide: "Built with Codex: the box's AI pipeline (vision read → code marking → Thai explanation → TTS) was built by Codex agents, orchestrated by Claude." The kids' app, teacher dashboard and 18 lessons (ป.1–ม.3) were built with Claude Code agents working to a shared contract (API.md) through PRs (reviewed in the agent session before each PR was opened) and hand QC, with over 200 automated tests. The product runs an on-device model. Lesson packs are written centrally with AI help, to be reviewed by a teacher before use, then loaded onto the box to run offline (like DLTV: central production, local delivery; no affiliation with DLTV or OBEC).

**10. Impact and scale (2:40–2:54)**
Fifteen thousand small schools, including about fifteen hundred that can't be merged, a DLTV network that already reaches them, and a box of at most 25 watts that can run on solar. Next: voice questions, Isan and Patani Malay, and reading-aloud practice.

**11. Close (2:54–3:00)**
The satellite brings the lesson. Khru Chang lets the children ask it questions. Thank you.

## Q&A prep (2 minutes)

Not in the deck. An older version of this list is in the close slide's speaker notes; use this one. Keep each answer to one or two sentences.

1. **What if it misreads handwriting?**
   Worksheets have clear answer boxes. If the model is unsure it asks the child to retake the photo instead of guessing, and the teacher sees every mark and every child's question on the dashboard.
2. **Could the AI tell a child something wrong or harmful?**
   Marking and mistake explanations are plain code: Thai templates filled only with code-checked values, so no free-text AI output reaches a child for marking. Answers to questions are model text, constrained to the lesson first, then to an offline Thai encyclopedia with the source shown to the child and the teacher; anything else goes to the teacher, and there is no open web.
3. **Neither of you reads Thai. How do you know the Thai is good?**
   The Thai has not yet been reviewed by a native speaker. Review by a Thai-speaking mentor is the next step; the marking explanations are fixed templates, so they can be checked once.
4. **Why not a consumer chatbot on a tablet?**
   Remote schools have the weakest internet, consumer AI needs users aged 13+, children's photos would leave the school, and it costs per child. One box per school, built on a $249 Jetson dev kit plus storage and a small screen.
5. **Does it replace teachers?**
   No. In a multi-grade room the teacher can only work with one grade at a time. Khru Chang keeps the others practising and tells the teacher who is stuck. The teacher sees every conversation and answers the questions it can't.
6. **Who writes and updates the content?**
   Lesson packs are written centrally with AI help, to be reviewed by a teacher before use (these 18 have not been yet), and loaded onto the box to run offline, like DLTV (no affiliation): central production, local delivery. 18 lessons cover ป.1 addition up to ม.3 linear equations.
7. **What does it cost and what does it need?**
   An NVIDIA Jetson Orin Nano Super dev kit ($249, plus storage for the model and Wikipedia, and one or two small OLEDs), drawing 7–25 W, so it can run on solar. Children use whatever phones or tablets the school already has.
8. **What about licensing?**
   The Thai voice is CC-BY-NC, which is fine for a hackathon. A deployment would license a commercial Thai voice.
9. **How did you use AI to build it?**
   Codex agents, orchestrated by Claude, built the box's AI pipeline (vision read, code marking, Thai explanation, TTS). Claude Code agents built the kids' app, dashboard and 18 lessons to a shared contract (API.md), through PRs (reviewed in the agent session before each PR was opened) and hand QC, with over 200 automated tests.
10. **Other subjects and languages?**
    Lesson Q&A works for any lesson pack. Worksheets are marked by code in every subject we ship: maths by recomputing each answer, and science, Thai and English by code-checked multiple choice, where a wrong answer's explanation quotes the lesson's own evidence sentence. Isan and Patani Malay explanations are on the roadmap.

## Sources (cited on slides)

- World Bank (Oct 2016): Thailand's small school challenge and options for quality education. More than 31,000 schools; around 64% of primary schools critically short of teachers; 3,259 isolated small schools.
- World Bank (Jan 2017): Providing better education for children in Thailand's small schools. About 15,000 schools with fewer than 120 pupils.
- Thairath: small-school O-NET scores (2024 academic year, Grade 6)
- EEF (Nov 2024): 4 proposals for the future of small community schools. About 1,500 stand-alone schools that can't be merged.
- SparkFun: Jetson Orin Nano Super Developer Kit ($249)
