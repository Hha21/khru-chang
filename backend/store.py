"""In-memory state: attempts, feed, and what the two OLEDs show. Lost on restart (fine for a demo)."""
import threading
import time
from datetime import datetime, timezone

def grade_th(grade: int) -> str:
    """ป.1–ป.6 for grades 1–6, ม.1–ม.3 for grades 7–9 (API.md D1)."""
    return f"ป.{grade}" if grade <= 6 else f"ม.{grade - 6}"


SUBJECT_TH = {"math": "คณิต", "science": "วิทย์", "thai": "ไทย", "english": "อังกฤษ"}
ERROR_LABEL = {
    "forgot_carry": ("ลืมทด", "forgot to carry"),
    "forgot_borrow": ("ลืมยืม", "forgot to borrow"),
    "off_by_one": ("คลาดไป 1", "off by one"),
    "swapped_digits": ("สลับหลัก", "swapped digits"),
    "wrong_operation": ("ใช้เครื่องหมายผิด", "wrong operation"),
    "times_table": ("สูตรคูณผิด", "times table slip"),
    "sign_error": ("เครื่องหมายบวกลบผิด", "sign slip"),
    "blank": ("ยังไม่ได้ตอบ", "left blank"),
    "other": ("ผิด", "mistake"),
    "wrong_choice": ("เลือกคำตอบผิด", "picked the wrong answer"),
}
IDLE_AFTER_S = 30


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Store:
    def __init__(self, students: dict, lessons: dict, wifi: str = "KhruChang"):
        self.students, self.lessons, self.wifi = students, lessons, wifi
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        with self.lock:
            self.worksheets = {sid: [] for sid in self.students}  # sid -> [{"time", "wrong_skills", ...}]
            self.last_active = {}
            self.feed = []
            self.flagged = {}  # ask id -> {"student_id", "lesson", "question", "reply": None | {...}} (D5)
            self._box = {"mood": "idle", "line1": "ครูช้าง", "line2": "สวัสดี",
                         "updated": time.time()}

    # ---- the two displays -------------------------------------------------------------
    def set_box(self, mood, line1=None, line2=None):
        with self.lock:
            self._box.update(mood=mood, updated=time.time())
            if line1 is not None:
                self._box["line1"] = line1
            if line2 is not None:
                self._box["line2"] = line2

    def box(self) -> dict:
        with self.lock:
            b = dict(self._box)
        if b["mood"] != "idle" and b["mood"] != "thinking" and time.time() - b["updated"] > IDLE_AFTER_S:
            b.update(mood="idle", line1="ครูช้าง", line2="สวัสดี")
        return {"mood": b["mood"], "line1": b["line1"], "line2": b["line2"], "wifi": self.wifi,
                "updated_at": datetime.fromtimestamp(b["updated"], timezone.utc).isoformat(timespec="seconds")}

    @staticmethod
    def lesson_line(lesson) -> str:
        if lesson is None:
            return "ถามได้ทุกเรื่อง"  # D7: ask anything
        return f"{grade_th(lesson['grade'])} {SUBJECT_TH.get(lesson['subject'], lesson['subject'])}"

    # ---- recording activity ----------------------------------------------------------
    def _add_feed(self, entry):
        self.feed.insert(0, entry)
        del self.feed[50:]

    def record_ask(self, rid, student, lesson, question, in_scope, source=None, source_title=None):
        about = lesson["title_en"] if lesson else "anything"
        with self.lock:
            self.last_active[student["id"]] = now_iso()
            if in_scope or source == "encyclopedia":
                via_th = f" (ตอบจากวิกิพีเดีย: {source_title})" if source == "encyclopedia" else ""
                via_en = f", answered from Wikipedia: {source_title}" if source == "encyclopedia" else ""
                self._add_feed({"id": rid, "time": now_iso(), "student_id": student["id"],
                                "student_name": student["name"], "kind": "ask",
                                "summary_th": f"ถาม: {question}{via_th}",
                                "summary_en": f"Asked about {about}: “{question}”{via_en}",
                                "needs_teacher": False})
            else:
                self._add_feed({"id": rid, "time": now_iso(), "student_id": student["id"],
                                "student_name": student["name"], "kind": "flagged",
                                "summary_th": f"คำถามสำหรับครู: {question}",
                                "summary_en": f"Needs you: “{question}” (not in today's lesson or the encyclopedia)",
                                "needs_teacher": True})
                self.flagged[rid] = {"student_id": student["id"], "lesson": lesson, "question": question,
                                     "reply": None}

    def record_worksheet(self, rid, student, lesson, result):
        ws = lesson["worksheet"]
        skill_of = {i["n"]: i.get("skill") for i in ws["items"]}
        wrong = [i for i in result["items"] if not i["correct"]]
        with self.lock:
            self.last_active[student["id"]] = now_iso()
            self.worksheets[student["id"]].append({
                "time": now_iso(), "score": result["score"], "total": result["total"],
                "wrong_skills": [skill_of.get(i["n"]) for i in wrong if skill_of.get(i["n"])],
                "lesson_id": lesson["id"]})
            first = wrong[0] if wrong else None
            extra_en = f", {ERROR_LABEL[first['error_type']][1]} in Q{first['n']}" if first else ""
            extra_th = f" ข้อ {first['n']} {ERROR_LABEL[first['error_type']][0]}" if first else ""
            self._add_feed({"id": rid, "time": now_iso(), "student_id": student["id"],
                            "student_name": student["name"], "kind": "worksheet",
                            "summary_th": f"{ws['title_th']}: ถูก {result['score']}/{result['total']}{extra_th}",
                            "summary_en": f"{ws['title_en']}: {result['score']}/{result['total']}{extra_en}",
                            "needs_teacher": False})

    # ---- teacher replies to flagged questions (D5) -------------------------------------
    def flagged_question(self, qid):
        with self.lock:
            return self.flagged.get(qid)

    def record_reply(self, qid, answer_th, answer_en, audio_url):
        """Store the teacher's reply and mark the feed item answered. Returns False for an unknown id."""
        with self.lock:
            q = self.flagged.get(qid)
            if q is None:
                return False
            q["reply"] = {"question_id": qid, "question": q["question"], "answer_th": answer_th,
                          "answer_en": answer_en, "audio_url": audio_url, "time": now_iso()}
            for e in self.feed:
                if e["id"] == qid:
                    e.update(needs_teacher=False, answered=True, reply_th=answer_th, reply_en=answer_en)
            return True

    def replies(self, student_id):
        with self.lock:
            out = [dict(q["reply"]) for q in self.flagged.values()
                   if q["student_id"] == student_id and q["reply"]]
        return sorted(out, key=lambda r: r["time"], reverse=True)

    # ---- dashboard ---------------------------------------------------------------------
    def dashboard(self) -> dict:
        skill_labels = {}
        for lesson in self.lessons.values():
            for s in lesson.get("skills", []):
                skill_labels[s["id"]] = s
        with self.lock:
            students = []
            for sid, s in self.students.items():
                attempts = self.worksheets[sid]
                latest = attempts[-1] if attempts else None
                counts = {}
                for a in attempts:
                    for sk in a["wrong_skills"]:
                        counts[sk] = counts.get(sk, 0) + 1
                stuck = {sk for sk, c in counts.items() if c >= 2}
                if latest:
                    stuck |= set(latest["wrong_skills"])
                students.append({
                    **{k: s[k] for k in ("id", "name", "name_en", "grade", "avatar")},
                    "attempts": len(attempts),
                    "score": latest["score"] if latest else 0,
                    "total": latest["total"] if latest else 0,
                    "stuck_on": [{"skill": sk, "label_th": skill_labels.get(sk, {}).get("label_th", sk),
                                  "label_en": skill_labels.get(sk, {}).get("label_en", sk)}
                                 for sk in sorted(stuck)],
                    "last_active": self.last_active.get(sid),
                })
            return {"students": students, "feed": list(self.feed)}
