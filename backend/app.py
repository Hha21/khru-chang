"""Khru Chang backend. Contract: API.md.

Run (mock):  KC_MOCK=1 uvicorn backend.app:app --reload --port 8000
"""
import asyncio
import hmac
import logging
import os
import re
import secrets
import threading
import time
from pathlib import Path
from typing import List, Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import (briefing, content, display, encyclopedia, llm, marking, mock, practice, reader, translate,
               tts, tutor)
from .schemas import (AskRequest, AskResponse, BoxState, Briefing, Dashboard, Health, Lesson, LessonSummary,
                      Ok, PracticeAnswer, PracticeAnswerRequest, PracticeRequest, PracticeStart, Reply, Student,
                      TeacherReplyRequest, WorksheetAnswersRequest, WorksheetResponse)
from .store import Store
from . import coding  # D13
from .schemas import CodingPuzzle, CodingRun, CodingRunRequest  # D13
from . import family  # D15
from .schemas import FamilyCode, FamilyView  # D15

VERSION = "0.1.0"
MOCK = os.environ.get("KC_MOCK", "1") == "1"
MOCK_DELAY = float(os.environ.get("KC_MOCK_DELAY", "1"))
MODEL = llm.MODEL
MAX_PHOTO_BYTES = 10 * 1024 * 1024
KEEP_PHOTOS = os.environ.get("KC_KEEP_PHOTOS", "0") == "1"  # D12: off = photos never touch disk
log = logging.getLogger("khru_chang")

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / "runtime"
AUDIO_DIR, PHOTO_DIR = RUNTIME / "audio", RUNTIME / "photos"
for d in (AUDIO_DIR, PHOTO_DIR):
    d.mkdir(parents=True, exist_ok=True)

STUDENTS = content.load_students()
LESSONS = content.load_lessons()
PUZZLES = coding.load()  # D13: refuses to start if a puzzle is broken
store = Store(STUDENTS, LESSONS, wifi=os.environ.get("KC_WIFI", "KhruChang"))
if os.environ.get("KC_DISPLAY", "1") == "1":
    display.Displays(store.box).start()  # OLED face + status; skipped quietly if there are no screens

app = FastAPI(title="Khru Chang API", version=VERSION,
              description="Contract: API.md. Every response model here mirrors it.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
TOO_LARGE = {"code": "photo_too_large", "message_en": "The photo is larger than 10 MB", "message_th": "รูปภาพใหญ่เกินไป"}


@app.middleware("http")
async def cap_upload(request: Request, call_next):  # D12: refuse before the body is read
    if request.url.path == "/api/worksheet" and int(request.headers.get("content-length") or 0) > MAX_PHOTO_BYTES + 65536:
        return JSONResponse({"detail": TOO_LARGE}, status_code=413)
    return await call_next(request)


def fail(status: int, code: str, en: str, th: str):
    raise HTTPException(status, detail={"code": code, "message_en": en, "message_th": th})


def get_student(sid: str) -> dict:
    if sid not in STUDENTS:
        fail(404, "student_not_found", "Unknown student", "ไม่พบชื่อนักเรียน")
    return STUDENTS[sid]


def teacher_key(x_teacher_key: str = Header("")):
    """D12: when KC_TEACHER_KEY is set, teacher-only endpoints need the X-Teacher-Key header."""
    key = os.environ.get("KC_TEACHER_KEY", "")
    if key and not hmac.compare_digest(x_teacher_key.encode(), key.encode()):
        fail(401, "teacher_key_required", "Teacher key required", "ต้องใช้รหัสครู")


def get_lesson(lid: str) -> dict:
    if lid not in LESSONS:
        fail(404, "lesson_not_found", "Unknown lesson", "ไม่พบบทเรียน")
    return LESSONS[lid]


def speak(segments, rid: str) -> Optional[str]:
    """Make /audio/{rid}.wav from Thai sentence segments. Returns its URL, or None without TTS."""
    if isinstance(segments, str):
        segments = [segments]
    if MOCK:
        mock.write_chime(AUDIO_DIR / f"{rid}.wav")
        return f"/audio/{rid}.wav"
    if not TTS_OK:
        return None
    tts.schedule(segments, rid, AUDIO_DIR)  # runs in the background; GET /audio waits for it
    return f"/audio/{rid}.wav"


TTS_OK = MOCK or tts.available()
if not MOCK:
    tts.warm_up()
    tts.precompute([t for l in LESSONS.values() if l.get("worksheet") for t in marking.all_speech_for(l["worksheet"])]
                   + [tutor.ASK_TEACHER["answer_th"], "รูปไม่ชัด ลองถ่ายใหม่ให้เห็นใบงานทั้งแผ่นนะ"])
    # load the model into memory now, so the first child doesn't wait for it
    threading.Thread(target=lambda: llm.chat([{"role": "user", "content": "สวัสดี"}], num_predict=1),
                     daemon=True).start()


# ---- endpoints -------------------------------------------------------------------------
@app.get("/api/health", response_model=Health)
def health():
    return {"ok": True, "mock": MOCK, "model": MODEL, "tts": TTS_OK, "wiki": encyclopedia.available(),
            "version": VERSION}


@app.get("/api/students", response_model=List[Student])
def students():
    return list(STUDENTS.values())


@app.get("/api/lessons", response_model=List[LessonSummary])
def lessons(grade: Optional[int] = None):
    return [{**{k: l[k] for k in ("id", "grade", "subject", "title_th", "title_en")},
             "has_worksheet": bool(l.get("worksheet"))}
            for l in LESSONS.values() if grade is None or l["grade"] == grade]


@app.get("/api/lessons/{lesson_id}", response_model=Lesson)
def lesson(lesson_id: str):
    return content.public_lesson(get_lesson(lesson_id))


def home_copies(student: dict, texts_en: list) -> list:
    """D8: home-language copies of child-facing texts (None for Thai-speaking children)."""
    return translate.to_home(texts_en, student.get("home_lang", "th"), mock=MOCK)


@app.post("/api/ask", response_model=AskResponse)
async def ask(req: AskRequest):
    student = get_student(req.student_id)
    lesson = get_lesson(req.lesson_id) if req.lesson_id else None  # D7: no lesson = ask anything
    if not req.question.strip():
        fail(400, "empty_question", "The question is empty", "ยังไม่ได้พิมพ์คำถาม")
    t0, rid = time.time(), "a_" + secrets.token_hex(3)
    store.set_box("thinking", store.lesson_line(lesson), "กำลังคิด...")
    if MOCK:
        await asyncio.sleep(2.0 * MOCK_DELAY)
        out = mock.ask(lesson, req.question)
    else:
        try:
            out = await run_in_threadpool(tutor.answer, lesson, req.question, student["grade"])
        except Exception:
            log.exception("ask failed")
            store.set_box("idle")
            fail(503, "model_error", "The model failed", "ขอโทษนะ ครูช้างคิดไม่ออก ลองใหม่อีกครั้งนะ")
    store.record_ask(rid, student, lesson, req.question, out["in_scope"], out.get("source"), out.get("source_title"))
    line2 = {"lesson": "ตอบแล้ว!", "encyclopedia": "จากวิกิพีเดีย"}.get(out.get("source"), "ถามครูนะ")
    store.set_box(out["mood"], store.lesson_line(lesson), line2)
    answer_home = (await run_in_threadpool(home_copies, student, [out["answer_en"]]))[0]
    return {"id": rid, **out, "audio_url": speak(out["answer_th"], rid), "seconds": round(time.time() - t0, 2),
            "home_lang": student.get("home_lang", "th"), "answer_home": answer_home}


@app.post("/api/worksheet", response_model=WorksheetResponse)
async def worksheet(student_id: str = Form(...), lesson_id: str = Form(...), photo: UploadFile = File(...)):
    student, lesson = get_student(student_id), get_lesson(lesson_id)
    if not lesson.get("worksheet"):
        fail(400, "no_worksheet", "This lesson has no worksheet", "บทเรียนนี้ไม่มีใบงาน")
    if all(i.get("type") == "choice" for i in lesson["worksheet"]["items"]):  # D14: circles aren't read
        fail(400, "use_tap_answers", "Multiple-choice worksheets are answered by tapping, not from a photo",
             "ใบงานนี้ให้แตะเลือกคำตอบในแอปนะ ไม่ต้องถ่ายรูป")
    data = b""
    while chunk := await photo.read(1 << 20):  # D12: read in 1 MB chunks with a running cap
        data += chunk
        if len(data) > MAX_PHOTO_BYTES:
            fail(413, *TOO_LARGE.values())
    if not data:
        fail(400, "empty_photo", "The photo is empty", "ไม่มีรูปภาพ")
    if not data.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
        fail(415, "not_an_image", "The photo must be a JPEG or PNG", "ต้องเป็นรูป JPEG หรือ PNG")
    t0, rid = time.time(), "w_" + secrets.token_hex(3)
    if KEEP_PHOTOS:  # D12: off by default; worksheets carry the child's written name
        (PHOTO_DIR / f"{rid}.jpg").write_bytes(data)
    store.set_box("thinking", store.lesson_line(lesson), "กำลังตรวจ...")

    if MOCK:
        await asyncio.sleep(4.0 * MOCK_DELAY)
        status, read_items = mock.read_worksheet(lesson, data)
    else:
        try:
            status, read_items, _ = await run_in_threadpool(reader.read_worksheet, data, lesson["worksheet"])
        except Exception:
            log.exception("worksheet failed")
            store.set_box("idle")
            fail(503, "model_error", "The model failed", "ขอโทษนะ ครูช้างอ่านไม่ได้ ลองใหม่อีกครั้งนะ")

    return await finish_worksheet(rid, t0, student, lesson, status, read_items)


async def finish_worksheet(rid, t0, student, lesson, status, read_items):
    """Mark what was read (or typed/tapped), record it, update the box, speak it (photo and D14 share this)."""
    if status == "unclear":
        result = {"status": "unclear", "items": [], "score": 0, "total": 0,
                  "feedback_th": "รูปไม่ชัด ลองถ่ายใหม่ให้เห็นใบงานทั้งแผ่นนะ",
                  "feedback_en": "The photo isn't clear. Try again with the whole worksheet in view.",
                  "mood": "encouraging"}
        store.set_box("encouraging", store.lesson_line(lesson), "ถ่ายใหม่นะ")
        speech = [result["feedback_th"]]
    else:
        items = [marking.mark_lesson_item(lesson["worksheet"], n, q, a) for n, q, a in read_items]
        score = sum(i["correct"] for i in items)
        fb_th, fb_en, mood = marking.feedback(score, len(items), [i["n"] for i in items if not i["correct"]])
        result = {"status": "ok", "items": items, "score": score, "total": len(items),
                  "feedback_th": fb_th, "feedback_en": fb_en, "mood": mood}
        store.record_worksheet(rid, student, lesson, result)
        store.set_box(mood, store.lesson_line(lesson), f"⭐ {score}/{len(items)}")
        speech = marking.speech_segments(score, len(items), items)
    # D8: home-language copies of the feedback and each explanation, in one model call
    wrong = [i for i in result["items"] if i.get("explanation_en")]
    homes = await run_in_threadpool(home_copies, student, [result["feedback_en"]] + [i["explanation_en"] for i in wrong])
    for i, h in zip(wrong, homes[1:]):
        i["explanation_home"] = h
    return {"id": rid, **result, "audio_url": speak(speech, rid), "seconds": round(time.time() - t0, 2),
            "home_lang": student.get("home_lang", "th"), "feedback_home": homes[0]}


@app.post("/api/worksheet/answers", response_model=WorksheetResponse)
async def worksheet_answers(req: WorksheetAnswersRequest):
    """D14: answers typed or tapped in the app (multiple choice is answered this way, not from a photo)."""
    student, lesson = get_student(req.student_id), get_lesson(req.lesson_id)
    if not lesson.get("worksheet"):
        fail(400, "no_worksheet", "This lesson has no worksheet", "บทเรียนนี้ไม่มีใบงาน")
    if len(req.answers) > 20 or any(v is not None and len(v) > 20 for v in req.answers.values()):
        fail(400, "bad_answers", "Too many or too long answers", "คำตอบยาวเกินไป")  # D12-style limits
    t0, rid = time.time(), "w_" + secrets.token_hex(3)
    answers = {str(k): v for k, v in req.answers.items()}
    read_items = [(i["n"], i.get("question") or i["question_th"], answers.get(str(i["n"])))
                  for i in lesson["worksheet"]["items"]]
    return await finish_worksheet(rid, t0, student, lesson, "ok", read_items)


@app.get("/api/dashboard", response_model=Dashboard)
def dashboard():
    return store.dashboard()


@app.post("/api/teacher/reply", response_model=Ok, dependencies=[Depends(teacher_key)])
def teacher_reply(req: TeacherReplyRequest):
    q = store.flagged_question(req.question_id)
    if q is None:
        fail(404, "question_not_found", "Unknown question", "ไม่พบคำถาม")
    if not req.answer_th.strip():
        fail(400, "empty_answer", "The reply is empty", "ยังไม่ได้พิมพ์คำตอบ")
    rid = "a_" + secrets.token_hex(3)  # same id shape as /api/ask, so /audio serves it
    text = req.answer_th.strip()
    has_thai = any("\u0e00" <= ch <= "\u0e7f" for ch in text)  # the Thai voice can't read English
    store.record_reply(req.question_id, text, (req.answer_en or "").strip() or None,
                       speak(text, rid) if has_thai else None)
    store.set_box("happy", store.lesson_line(q["lesson"]), "ครูตอบแล้ว!")
    return {"ok": True}


@app.get("/api/replies", response_model=List[Reply])
def replies(student_id: str):
    get_student(student_id)
    return store.replies(student_id)


# ---- D9 practice to mastery --------------------------------------------------------------
@app.post("/api/practice", response_model=PracticeStart)
def practice_start(req: PracticeRequest):
    student, lesson = get_student(req.student_id), get_lesson(req.lesson_id)
    try:
        plan = practice.plan(lesson, store.wrong_items(student["id"], lesson["id"]))
    except ValueError:
        fail(400, "not_maths", "Practice is for maths lessons", "บทเรียนนี้ยังไม่มีแบบฝึกเพิ่ม")
    skill = next((s for s in lesson.get("skills", []) if s["id"] == plan["skill"]),
                 {"id": plan["skill"], "label_th": plan["skill"], "label_en": plan["skill"]})
    pid = "p_" + secrets.token_hex(3)
    avoid = {str(marking.parse_question(i["question"])) for i in practice.maths_items(lesson)}
    questions = practice.generate(plan["template"], plan["error"], plan["harder"], seed=int(pid[2:], 16),
                                  avoid=avoid, skill=plan["skill"])
    items = [{"n": k + 1, "question": q} for k, q in enumerate(questions)]
    intro_th, intro_en = practice.intro(skill["label_th"], skill["label_en"], plan["harder"])
    store.start_practice(pid, {"student_id": student["id"], "lesson_id": lesson["id"], "skill": plan["skill"],
                               "label_th": skill["label_th"], "label_en": skill["label_en"],
                               "items": items, "answers": {}})
    store.set_box("listening", store.lesson_line(lesson), "ฝึกอีกนิด")
    return {"id": pid, "skill": plan["skill"], "label_th": skill["label_th"], "label_en": skill["label_en"],
            "intro_th": intro_th, "intro_en": intro_en, "intro_home": home_copies(student, [intro_en])[0], "items": items,
            "audio_url": speak(intro_th, pid)}


@app.post("/api/practice/{pid}/answer", response_model=PracticeAnswer)
def practice_answer(pid: str, req: PracticeAnswerRequest):
    session = store.practice(pid)
    if session is None:
        fail(404, "practice_not_found", "Unknown practice", "ไม่พบแบบฝึก")
    item = next((i for i in session["items"] if i["n"] == req.n), None)
    if item is None:
        fail(400, "bad_item", "No such question in this practice", "ไม่มีข้อนี้")
    marked = marking.mark_item(item["n"], item["question"], req.answer)
    streak, done, mastered, just = store.record_practice_answer(pid, req.n, marked["correct"])
    mood = "celebrate" if just else "happy" if marked["correct"] else "encouraging"
    lesson = LESSONS[session["lesson_id"]]
    right = sum(1 for v in store.practice(pid)["answers"].values() if v)
    store.set_box(mood, store.lesson_line(lesson), f"⭐ {right}/{len(session['items'])}")
    audio = None
    if not marked["correct"] and marked["explanation_th"]:
        audio = speak(marked["explanation_th"], "p_" + secrets.token_hex(3))
    elif just:
        audio = speak(f"เก่งมาก ผ่าน{session['label_th']}แล้ว", "p_" + secrets.token_hex(3))
    return {**{k: marked[k] for k in ("n", "question", "child_answer", "correct_answer", "correct", "error_type",
                                       "explanation_th", "explanation_en")},
            "explanation_home": (home_copies(STUDENTS[session["student_id"]], [marked["explanation_en"]])[0]
                                 if marked["explanation_en"] else None),
            "streak": streak, "done": done, "mastered": mastered, "mood": mood,
            "audio_url": audio}


# ---- D13 elephant coding game (computing science) -----------------------------------------
@app.get("/api/coding/puzzles", response_model=List[CodingPuzzle])
def coding_puzzles():
    return [coding.public(p) for p in PUZZLES.values()]


@app.post("/api/coding/run", response_model=CodingRun)
def coding_run(req: CodingRunRequest):
    student = get_student(req.student_id)
    puzzle = PUZZLES.get(req.puzzle_id)
    if puzzle is None:
        fail(404, "puzzle_not_found", "Unknown puzzle", "ไม่พบด่านนี้")
    try:
        r = coding.run(puzzle, req.program)
    except coding.BadProgram as e:
        fail(400, "bad_program", f"That program can't run: {e}", "โปรแกรมนี้ใช้ไม่ได้ ลองดูใหม่นะ")
    kid = "k_" + secrets.token_hex(3)
    mood = "celebrate" if r["stars"] == 3 else "happy" if r["success"] else "encouraging"
    store.record_coding(kid, student, puzzle, r)
    store.set_box(mood, "ช้างหาทาง", "⭐" * r["stars"] if r["success"] else "ลองใหม่",
                  coding={"width": puzzle["width"], "height": puzzle["height"], "trees": puzzle["trees"],
                          "goal": puzzle["goal"], "path": r["path"], "success": r["success"],
                          "stars": r["stars"], "fail": (r["fail"] or {}).get("reason"), "started": time.time()})
    return {"id": kid, **r, "mood": mood, "audio_url": speak(r["hint_th"], kid)}


# ---- D10 teacher's briefing ----------------------------------------------------------------
@app.get("/api/briefing", response_model=Briefing)
async def get_briefing():
    return await run_in_threadpool(briefing.build, store.dashboard(), not MOCK)


# ---- D15 family view -----------------------------------------------------------------------
@app.get("/api/family/codes", response_model=List[FamilyCode], dependencies=[Depends(teacher_key)])
def family_codes():
    base = display.APP_URL.rstrip("/")
    out = []
    for sid, s in STUDENTS.items():
        code = family.code_for(sid)
        url = f"{base}/family/#/{sid}/{code}"
        out.append({"student_id": sid, "name": s["name"], "name_en": s["name_en"], "grade": s["grade"],
                    "code": code, "url": url, "qr_svg": family.qr_svg(url)})
    return out


@app.get("/api/family/{student_id}", response_model=FamilyView)
def family_view(student_id: str, code: str = ""):
    student = get_student(student_id)
    verdict = family.check_code(student_id, code)
    if verdict == "locked":
        fail(429, "too_many_tries", "Too many wrong codes; try again in 10 minutes", "ใส่รหัสผิดหลายครั้ง ลองใหม่ใน 10 นาทีนะ")
    if verdict != "ok":
        fail(403, "wrong_code", "Wrong family code", "รหัสครอบครัวไม่ถูกต้อง")
    dash = store.dashboard()
    me = next(x for x in dash["students"] if x["id"] == student_id)
    view = family.build(student, me, dash["feed"])
    view["audio_url"] = speak([view["summary_th"], view["home_activities"][0]["th"]], "f_" + secrets.token_hex(3))
    view["generated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())
    return view


@app.get("/api/box", response_model=BoxState)
def box():
    return store.box()


@app.post("/api/reset", response_model=Ok, dependencies=[Depends(teacher_key)])
def reset():
    store.reset()
    return {"ok": True}


@app.get("/audio/{rid}.wav", include_in_schema=False)
async def audio(rid: str):
    if not re.fullmatch(r"[awpkf]_[0-9a-f]{6}", rid):
        fail(404, "audio_not_found", "No such audio", "ไม่พบเสียง")
    job = tts.jobs.get(rid)
    if job is not None:
        try:
            await asyncio.wait_for(asyncio.wrap_future(job), timeout=30)
        except Exception:
            fail(503, "tts_failed", "Speech synthesis failed", "สร้างเสียงไม่สำเร็จ")
    path = AUDIO_DIR / f"{rid}.wav"
    if not path.exists():
        fail(404, "audio_not_found", "No such audio", "ไม่พบเสียง")
    return FileResponse(path, media_type="audio/wav")


# ---- static files (after the API routes) ------------------------------------------------
app.mount("/dev", StaticFiles(directory=ROOT / "frontend" / "dev", html=True), name="dev")
app.mount("/teacher", StaticFiles(directory=ROOT / "frontend" / "teacher", html=True), name="teacher")
app.mount("/family", StaticFiles(directory=ROOT / "frontend" / "family", html=True), name="family")  # D15
app.mount("/", StaticFiles(directory=ROOT / "frontend" / "kid", html=True), name="kid")
