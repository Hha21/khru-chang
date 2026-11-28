# Khru Chang (ครูช้าง): pitch script and Q&A prep

3:00 pitch: about 285 spoken words plus a 60-second live demo on slide 6. The same text is in each slide's speaker notes.
Bracketed values on slide 8 are placeholders until Harry's benchmark numbers are in.

| # | Slide | Time | Length |
|---|---|---|---|
| 1 | One teacher, six grades | 0:00–0:12 | 12 s |
| 2 | The problem | 0:12–0:32 | 20 s |
| 3 | Target users | 0:32–0:42 | 10 s |
| 4 | The solution | 0:42–0:57 | 15 s |
| 5 | Why a box at the school | 0:57–1:12 | 15 s |
| 6 | **Live demo** | 1:12–2:12 | 60 s |
| 7 | How it works | 2:12–2:20 | 8 s |
| 8 | Benchmark | 2:20–2:32 | 12 s |
| 9 | Use of OpenAI models and Codex | 2:32–2:40 | 8 s |
| 10 | Impact and scale | 2:40–2:54 | 14 s |
| 11 | Close | 2:54–3:00 | 6 s |

## Script

**1. One teacher, six grades (0:00–0:12)**
In Bangkok, parents pay for cram school. In a small school in Isan, one teacher teaches six grades in one room. We built that teacher an assistant: Khru Chang.

**2. The problem (0:12–0:32)**
Thailand has about fifteen thousand small schools, and the World Bank says sixty-four percent of primary schools are critically short of teachers. Their pupils score lower on O-NET in every subject. About 2,700 are too remote to merge, so those children need help where they are.

**3. Target users (0:32–0:42)**
Our users are children from Grade 1 to Grade 9 in these schools, and the multi-grade teacher, who stays in charge.

**4. The solution (0:42–0:57)**
A child asks about today's lesson or photographs a worksheet, and Khru Chang explains in spoken Thai. The teacher sees who is stuck on what. It supports the teacher; it never replaces them.

**5. Why a box at the school (0:57–1:12)**
It's a 249-dollar box with its own WiFi. Children's data never leaves the school, there are no age-limited accounts, one box serves every cheap phone, and it works where the internet doesn't.

**6. Live demo (1:12–2:12): cue sheet, not a script**
1. A judge joins the WiFi "KhruChang" on their phone and picks Fah, ป.2 maths.
2. The judge taps a suggested question. Khru Chang answers; tap play to hear it.
3. The judge photographs the paper worksheet with one deliberate mistake. Result 4/5, the carrying mistake explained aloud. Point at the dashboard: "stuck on: carrying".
4. Say "We've just cut the internet." Disconnect and run one more question: it still works.
5. On the dashboard, the teacher replies to a flagged out-of-lesson question (for example ช้างกินอะไร). The reply appears on the child's phone.

Backup: the recorded demo video.

**7. How it works (2:12–2:20)**
Under the hood, the model reads the photo, plain code marks it, and the model explains using only the numbers code gives it.

**8. Benchmark (2:20–2:32)** *(placeholders)*
We benchmarked [N] edge models: the best read [X] percent of handwritten answers, marked a worksheet in [Y] seconds, and GPT judged its Thai [Z] out of ten.

**9. Use of OpenAI models and Codex (2:32–2:40)**
GPT writes our lesson packs centrally, like DLTV, and judges our Thai; the box's pipeline itself was built by Codex agents, orchestrated by Claude.

**10. Impact and scale (2:40–2:54)**
Fifteen thousand small schools, a DLTV network that already reaches them, and a box of at most 25 watts that can run on solar. Next: voice questions, Isan and Patani Malay, and reading-aloud practice.

**11. Close (2:54–3:00)**
The satellite brings the lesson. Khru Chang lets the children ask it questions. Thank you.

## Q&A prep (2 minutes)

Not in the deck. The same list is in the close slide's speaker notes. Keep each answer to one or two sentences.

1. **What if it misreads handwriting?**
   Worksheets have clear answer boxes. If the model is unsure it asks the child to retake the photo instead of guessing, and the teacher can override any mark on the dashboard.
2. **Could the AI tell a child something wrong or harmful?**
   Marking is plain code, never the LLM. The model only explains using numbers code gives it, a check runs, and a fixed Thai template is the fallback. Lesson answers come only from the lesson text, anything else goes to the teacher, and there is no open web.
3. **Neither of you reads Thai. How do you know the Thai is good?**
   A Thai-speaking mentor reviewed the explanations and the voice today, and GPT judges every explanation for correctness and age-appropriateness.
4. **Why not ChatGPT on a tablet?**
   Remote schools have the weakest internet, consumer AI needs users aged 13+, children's photos would leave the school, and it costs per child. One box is $249 per school.
5. **Does it replace teachers?**
   No. In a multi-grade room the teacher can only work with one grade at a time. Khru Chang keeps the others practising and tells the teacher who is stuck. The teacher sees every conversation and answers the questions it can't.
6. **Who writes and updates the content?**
   GPT writes lesson packs centrally, a teacher reviews them, and they load whenever the box is online, the same central-production, local-delivery model as DLTV. Maths covers ป.1 addition up to ม.3 linear equations.
7. **What does it cost and what does it need?**
   An NVIDIA Jetson Orin Nano Super, $249, drawing 7–25 W, so it can run on solar. Children use whatever phones or tablets the school already has.
8. **What about licensing?**
   The Thai voice is CC-BY-NC, which is fine for a hackathon. A deployment would license a commercial Thai voice.
9. **How did you use Codex?**
   The box's AI pipeline (vision read, code marking, Thai explanation, TTS) was built by Codex agents, orchestrated by Claude. GPT models write the lesson packs and judge the benchmark.
10. **Other subjects and languages?**
    Lesson Q&A works for any lesson pack. Worksheet marking is maths for now. Isan and Patani Malay explanations are on the roadmap.

## Sources (cited on slides)

- World Bank: Thailand's small school challenge and options for quality education
- World Bank: Providing better education for children in Thailand's small schools
- Bangkok Post: Small schools to shut to "solve" teacher shortage
- Thairath: small-school O-NET scores (2024)
- EEF: 4 proposals for the future of small community schools
- SparkFun: Jetson Orin Nano Super Developer Kit ($249)
