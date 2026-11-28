"""Request/response models. These mirror API.md exactly: change API.md first."""
from typing import List, Literal, Optional

from pydantic import BaseModel

Mood = Literal["idle", "listening", "thinking", "happy", "encouraging"]
Subject = Literal["math", "science", "thai", "english"]
ErrorType = Literal["none", "forgot_carry", "forgot_borrow", "off_by_one", "swapped_digits",
                    "wrong_operation", "times_table", "sign_error", "blank", "other"]


class Health(BaseModel):
    ok: bool
    mock: bool
    model: str
    tts: bool
    version: str


class Student(BaseModel):
    id: str
    name: str
    name_en: str
    grade: int
    avatar: str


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


class WorksheetItemPublic(BaseModel):
    n: int
    question: str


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
    lesson_id: str
    question: str


class AskResponse(BaseModel):
    id: str
    in_scope: bool
    answer_th: str
    answer_en: str
    audio_url: Optional[str]
    mood: Mood
    seconds: float


class MarkedItem(BaseModel):
    n: int
    question: str
    child_answer: Optional[str]
    correct_answer: str
    correct: bool
    error_type: ErrorType
    explanation_th: Optional[str]
    explanation_en: Optional[str]


class WorksheetResponse(BaseModel):
    id: str
    status: Literal["ok", "unclear"]
    items: List[MarkedItem]
    score: int
    total: int
    feedback_th: str
    feedback_en: str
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
    last_active: Optional[str]


class FeedEntry(BaseModel):
    id: str
    time: str
    student_id: str
    student_name: str
    kind: Literal["ask", "worksheet", "flagged"]
    summary_th: str
    summary_en: str
    needs_teacher: bool
    answered: bool = False          # D5: the teacher replied to this flagged question
    reply_th: Optional[str] = None
    reply_en: Optional[str] = None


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
    answer_th: str
    answer_en: Optional[str] = None


class Reply(BaseModel):
    question_id: str
    question: str
    answer_th: str
    answer_en: Optional[str]
    audio_url: Optional[str]
    time: str


class Ok(BaseModel):
    ok: bool
