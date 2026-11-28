"""Request/response models. These mirror API.md exactly: change API.md first."""
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

Mood = Literal["idle", "listening", "thinking", "happy", "encouraging", "celebrate"]  # celebrate: D11
HomeLang = Literal["th", "ms", "my", "en"]  # D8
Subject = Literal["math", "science", "thai", "english"]
ErrorType = Literal["none", "forgot_carry", "forgot_borrow", "off_by_one", "swapped_digits",
                    "wrong_operation", "times_table", "sign_error", "blank", "other", "wrong_choice"]
ItemType = Literal["math", "choice"]


class Health(BaseModel):
    ok: bool
    mock: bool
    model: str
    tts: bool
    wiki: bool = False  # offline Thai Wikipedia (D7) found: libzim installed and the ZIM file present
    version: str


class Student(BaseModel):
    id: str
    name: str
    name_en: str
    grade: int
    avatar: str
    home_lang: HomeLang = "th"  # D8


class LessonSummary(BaseModel):
    id: str
    grade: int
    subject: Subject
    title_th: str
    title_en: str
    has_worksheet: bool


class Question(BaseModel):
    th: str
    en: str


class ChoiceOption(BaseModel):
    key: str  # ก ข ค ง
    th: str
    en: str


class WorksheetItemPublic(BaseModel):
    n: int
    question: str  # for a choice item: the Thai question
    type: ItemType = "math"  # D6: "choice" items also carry the fields below, never the answer
    question_th: Optional[str] = None
    question_en: Optional[str] = None
    options: Optional[List[ChoiceOption]] = None


class WorksheetPublic(BaseModel):
    id: str
    title_th: str
    title_en: str
    items: List[WorksheetItemPublic]


class Lesson(BaseModel):
    id: str
    grade: int
    subject: Subject
    title_th: str
    title_en: str
    text_th: str
    text_en: str
    suggested_questions: List[Question]
    worksheet: Optional[WorksheetPublic]


class AskRequest(BaseModel):
    student_id: str
    lesson_id: Optional[str] = None  # D7: null = ask anything (no lesson)
    question: str = Field(max_length=300)  # D12


class WorksheetAnswersRequest(BaseModel):  # D14
    student_id: str
    lesson_id: str
    answers: Dict[str, Optional[str]] = Field(default_factory=dict)  # "1": "ข" / "42" / null


class AskResponse(BaseModel):
    id: str
    in_scope: bool
    answer_th: str
    answer_en: str
    audio_url: Optional[str]
    mood: Mood
    seconds: float
    source: Literal["lesson", "encyclopedia", "none"] = "lesson"  # D7
    source_title: Optional[str] = None                            # D7: the Wikipedia article
    home_lang: HomeLang = "th"                                    # D8
    answer_home: Optional[str] = None                             # D8


class MarkedItem(BaseModel):
    n: int
    question: str
    type: ItemType = "math"
    question_en: Optional[str] = None  # D6 choice items: answers are option keys (ก ข ค ง)
    child_answer: Optional[str]
    correct_answer: str
    correct: bool
    error_type: ErrorType
    explanation_th: Optional[str]
    explanation_en: Optional[str]
    explanation_home: Optional[str] = None  # D8


class WorksheetResponse(BaseModel):
    id: str
    status: Literal["ok", "unclear"]
    items: List[MarkedItem]
    score: int
    total: int
    feedback_th: str
    feedback_en: str
    home_lang: HomeLang = "th"            # D8
    feedback_home: Optional[str] = None   # D8
    audio_url: Optional[str]
    mood: Mood
    seconds: float


class Skill(BaseModel):
    skill: str
    label_th: str
    label_en: str


class DashboardStudent(BaseModel):
    id: str
    name: str
    name_en: str
    grade: int
    avatar: str
    attempts: int
    score: int
    total: int
    stuck_on: List[Skill]
    mastered: List[Skill] = []  # D9
    coding_solved: int = 0      # D13: different coding puzzles solved
    last_active: Optional[str]


class FeedEntry(BaseModel):
    id: str
    time: str
    student_id: str
    student_name: str
    kind: Literal["ask", "worksheet", "flagged", "practice", "coding"]  # practice: D9, coding: D13
    summary_th: str
    summary_en: str
    needs_teacher: bool
    answered: bool = False          # D5: the teacher replied to this flagged question
    reply_th: Optional[str] = None
    reply_en: Optional[str] = None
    source: Optional[Literal["lesson", "encyclopedia", "none"]] = None  # D7: ask/flagged entries
    source_title: Optional[str] = None                                  # D7: the Wikipedia article


class Dashboard(BaseModel):
    students: List[DashboardStudent]
    feed: List[FeedEntry]


class BoxState(BaseModel):
    mood: Mood
    line1: str
    line2: str
    wifi: str
    updated_at: str


class TeacherReplyRequest(BaseModel):
    question_id: str
    answer_th: str = Field(max_length=300)  # D12
    answer_en: Optional[str] = Field(None, max_length=300)


class Reply(BaseModel):
    question_id: str
    question: str
    answer_th: str
    answer_en: Optional[str]
    audio_url: Optional[str]
    time: str


# ---- D13 elephant coding game ------------------------------------------------------------
class CodingPuzzle(BaseModel):
    id: str
    level: int
    concept: Literal["sequence", "debug", "loop"]
    title_th: str
    title_en: str
    story_th: str
    story_en: str
    width: int
    height: int
    start: List[int]
    goal: List[int]
    trees: List[List[int]]
    starter: Optional[List[Any]] = None  # moves "U"/"D"/"L"/"R" and {"repeat": n, "do": [...]}
    allow_loops: bool
    best: int


class CodingRunRequest(BaseModel):
    student_id: str
    puzzle_id: str
    program: List[Any]  # checked by backend/coding.py (400 bad_program), not here


class CodingFail(BaseModel):
    step: int
    reason: Literal["tree", "edge", "short", "too_long"]
    item: Optional[int] = None  # index of the program block that made the failing move


class CodingRun(BaseModel):
    id: str
    success: bool
    moves: int
    path: List[List[int]]
    fail: Optional[CodingFail]
    hint_th: str
    hint_en: str
    stars: int
    mood: Mood
    audio_url: Optional[str]


class Ok(BaseModel):
    ok: bool


# ---- D9 practice to mastery --------------------------------------------------------------
class PracticeRequest(BaseModel):
    student_id: str
    lesson_id: str


class PracticeItem(BaseModel):
    n: int
    question: str


class PracticeStart(BaseModel):
    id: str
    skill: str
    label_th: str
    label_en: str
    intro_th: str
    intro_en: str
    intro_home: Optional[str] = None
    items: List[PracticeItem]
    audio_url: Optional[str]


class PracticeAnswerRequest(BaseModel):
    n: int
    answer: str = Field(max_length=20)  # D12


class PracticeAnswer(BaseModel):
    n: int
    question: str
    child_answer: Optional[str]
    correct_answer: str
    correct: bool
    error_type: ErrorType
    explanation_th: Optional[str]
    explanation_en: Optional[str]
    explanation_home: Optional[str] = None
    streak: int
    done: bool
    mastered: bool
    mood: Mood
    audio_url: Optional[str]


# ---- D10 teacher's briefing --------------------------------------------------------------
class BriefingGroup(BaseModel):
    skill: str
    label_th: str
    label_en: str
    students: List[str]
    suggestion_th: str
    suggestion_en: str


class Briefing(BaseModel):
    text_th: str
    text_en: str
    groups: List[BriefingGroup]
    questions_waiting: int
    source: Literal["llm", "template"]
    generated_at: str


# ---- D15 family view ---------------------------------------------------------------------
class FamilyCode(BaseModel):
    student_id: str
    name: str
    name_en: str
    grade: int
    code: str
    url: str
    qr_svg: str


class FamilyStudent(BaseModel):
    id: str
    name: str
    name_en: str
    grade: int
    avatar: str


class FamilyStats(BaseModel):
    worksheets: int
    questions: int
    coding_solved: int
    mastered: int


class Score(BaseModel):
    score: int
    total: int


class HomeActivity(BaseModel):
    skill: Optional[str]
    th: str
    en: str


class Highlight(BaseModel):
    time: str
    kind: str
    summary_th: str
    summary_en: str


class FamilyView(BaseModel):
    student: FamilyStudent
    summary_th: str
    summary_en: str
    stats: FamilyStats
    latest_score: Optional[Score]
    mastered: List[Skill]
    stuck_on: List[Skill]
    home_activities: List[HomeActivity]
    highlights: List[Highlight]
    line_message_th: str
    line_message_en: str
    audio_url: Optional[str]
    generated_at: str
