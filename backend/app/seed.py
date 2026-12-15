"""Seed demo data for presentation.

Creates a teacher, a student, a published "Introduction to Software
Engineering" course (every chapter approved, BR04), a draft course that
cannot be published yet, a quiz attempt awaiting grading, and some
analytics signal. Idempotent: clears and rebuilds on each run.

Run with:  python -m app.seed
"""
from __future__ import annotations

from app.core.database import Base, SessionLocal, engine, init_db
from app.core.security import hash_password
from app.domain import (
    AIChatLog,
    Course,
    CourseStatus,
    DocumentChunk,
    Enrollment,
    Notification,
    Question,
    QuestionType,
    Quiz,
    Role,
    ScriptStatus,
    Slide,
    StudentProgress,
    User,
)

CH1_SLIDES = [
    {
        "kicker": "Chapter 1 · Foundations",
        "title": "What is Software Engineering?",
        "bullets": [
            "The application of engineering principles to software",
            "Concerned with cost, time and quality at scale",
            "More than coding — it is process, people and product",
        ],
        "script": "Welcome to the course. Software engineering is the disciplined application of engineering principles to the design, development and maintenance of software. Unlike casual programming, it is concerned with building systems that are reliable, affordable and maintainable at scale, where teams, deadlines and quality all matter.",
        "takeaways": [
            "SE applies engineering rigour to software",
            "It balances cost, time and quality",
            "It spans the whole product, not just code",
        ],
    },
    {
        "kicker": "Chapter 1 · Foundations",
        "title": "Why software is different",
        "bullets": [
            "Software is intangible and endlessly malleable",
            "It does not wear out — it degrades through change",
            "Complexity grows non-linearly with size",
        ],
        "script": "Software is unlike physical products. It has no mass, it can be copied perfectly, and it can be changed at any time. But that flexibility is a trap: every change risks introducing defects, and as a system grows, the number of interactions between its parts grows far faster than the system itself.",
        "takeaways": [
            "Software is intangible and malleable",
            "Change, not wear, is what degrades it",
            "Interactions explode as systems grow",
        ],
    },
    {
        "kicker": "Chapter 1 · Foundations",
        "title": "The software crisis",
        "bullets": [
            "The 1968 NATO conference coined the term",
            "Projects ran over budget and behind schedule",
            "It sparked the search for engineering discipline",
        ],
        "script": "In 1968, a NATO conference gave a name to a problem the whole industry felt: the software crisis. Large projects were chronically late, over budget, and unreliable. This crisis is the reason the field of software engineering exists at all — it was a call to bring engineering discipline to a craft that had none.",
        "takeaways": [
            "1968 NATO conference named the crisis",
            "Projects were late, costly, unreliable",
            "The crisis motivated SE as a discipline",
        ],
    },
    {
        "kicker": "Chapter 1 · Foundations",
        "title": "The software lifecycle",
        "bullets": [
            "Requirements → Design → Implementation",
            "Verification → Deployment → Maintenance",
            "Each phase feeds and constrains the next",
        ],
        "script": "Every system moves through a lifecycle: we gather requirements, design a solution, implement it, verify that it works, deploy it, and then maintain it for years. Maintenance is usually the longest and most expensive phase, which is why decisions made early, in requirements and design, matter so much.",
        "takeaways": [
            "The lifecycle runs from requirements to maintenance",
            "Maintenance is the longest, costliest phase",
            "Early decisions dominate total cost",
        ],
    },
    {
        "kicker": "Chapter 1 · Foundations",
        "title": "Process models at a glance",
        "bullets": [
            "Waterfall: sequential and plan-driven",
            "Agile: iterative and adaptive",
            "The model should fit the problem",
        ],
        "script": "Finally, a process model is the shape we give to the lifecycle. Waterfall runs the phases in strict sequence and works when requirements are stable. Agile runs them in short, repeating iterations and works when requirements evolve. Neither is universally better — the skill is choosing the model that fits your problem.",
        "takeaways": [
            "Waterfall is sequential and plan-driven",
            "Agile is iterative and adaptive",
            "Match the model to the problem",
        ],
    },
]

CH1_QUIZ = {
    "title": "Chapter 1 — Foundations Quiz",
    "questions": [
        {"type": QuestionType.MULTIPLE_CHOICE, "text": "Which statement best describes software engineering?",
         "options": ["Writing code as quickly as possible", "The disciplined application of engineering principles to software", "A synonym for computer programming", "The study of computer hardware"], "correct_index": 1},
        {"type": QuestionType.MULTIPLE_CHOICE, "text": "Which event is credited with coining the term 'software crisis'?",
         "options": ["The 1968 NATO conference", "The release of UNIX", "The founding of the ACM", "The first Agile Manifesto"], "correct_index": 0},
        {"type": QuestionType.MULTIPLE_CHOICE, "text": "Why is software said to not wear out like hardware?",
         "options": ["It is made of more durable materials", "It degrades through change, not physical use", "It is never used long enough", "It repairs itself automatically"], "correct_index": 1},
        {"type": QuestionType.MULTIPLE_CHOICE, "text": "Which process model is iterative and adaptive?",
         "options": ["Waterfall", "The V-model", "Agile", "Big-design-up-front"], "correct_index": 2},
        {"type": QuestionType.ESSAY, "text": "In one sentence, explain why complexity grows non-linearly with system size."},
    ],
}

EXTRA_CHAPTERS = [
    "Requirements Engineering",
    "Software Design & Architecture",
    "Testing & Verification",
]


def reset() -> None:
    Base.metadata.drop_all(bind=engine)
    init_db()


def _slides(specs: list[dict], kicker: str | None = None) -> list[Slide]:
    return [
        Slide(kicker=kicker or s["kicker"], title=s["title"], bullets=s["bullets"],
              script=s["script"], takeaways=s["takeaways"])
        for s in specs
    ]


def _chunks(chapter_id: int, specs: list[dict], ch_no: int) -> list[DocumentChunk]:
    return [
        DocumentChunk(chapter_id=chapter_id, chunk_index=i, content=s["script"],
                      source_label=f"Ch.{ch_no} · Slide {i + 1}")
        for i, s in enumerate(specs)
    ]


def run() -> None:
    reset()
    db = SessionLocal()
    try:
        teacher = User(name="Dr. Linh Pham", email="linh.pham@hust.edu.vn",
                       password_hash=hash_password("Teach123"), role=Role.TEACHER)
        student = User(name="An Nguyen", email="an.nguyen@sis.hust.edu.vn",
                       password_hash=hash_password("Learn123"), role=Role.STUDENT, streak_days=7)
        db.add_all([teacher, student])
        db.flush()

        # ---- published course: every chapter approved (BR04) ----
        course = Course(owner_id=teacher.id, name="Introduction to Software Engineering",
                        join_code="SE204X", status=CourseStatus.DRAFT,
                        avatar_name="Lumen", voice_persona="troy")
        db.add(course)
        ch1 = course.add_chapter("What is Software Engineering?")
        ch1.replace_slides(_slides(CH1_SLIDES))
        for title in EXTRA_CHAPTERS:
            ch = course.add_chapter(title)
            ch.replace_slides(_slides(CH1_SLIDES[:3], kicker=title))
        db.flush()
        for no, ch in enumerate(course.ordered_chapters, start=1):
            db.add_all(_chunks(ch.id, CH1_SLIDES if no == 1 else CH1_SLIDES[:3], no))
            ch.approve()
        course.publish()

        quiz = Quiz(title=CH1_QUIZ["title"])
        for q in CH1_QUIZ["questions"]:
            quiz.add_question(Question.create(q["type"], q["text"], q.get("options"), q.get("correct_index")))
        ch1.quizzes.append(quiz)

        # ---- a draft course whose second chapter blocks publishing (demo for UC09 alt 2a) ----
        draft = Course(owner_id=teacher.id, name="Object-Oriented Analysis and Design",
                       join_code="OOAD26", status=CourseStatus.DRAFT)
        db.add(draft)
        d1 = draft.add_chapter("Use-case modelling")
        d1.replace_slides(_slides(CH1_SLIDES[:2], kicker="Use-case modelling"))
        d1.approve()
        draft.add_chapter("Use-case analysis")  # left PENDING on purpose
        db.flush()

        # ---- student activity ----
        db.add(Enrollment(student_id=student.id, course_id=course.id, last_chapter_id=ch1.id))
        db.add(StudentProgress(student_id=student.id, chapter_id=ch1.id, completion_percentage=100.0,
                               time_spent_seconds=1080, last_slide_index=4, slides_visited=[0, 1, 2, 3, 4],
                               slide_replays={"2": 3, "3": 1}))
        db.flush()
        qs = sorted(quiz.questions, key=lambda q: q.order_index)
        # 4 MC answers (3 right) + 1 essay → awaits the teacher's grading (UC16)
        quiz.submit(student, {qs[0].id: 1, qs[1].id: 0, qs[2].id: 1, qs[3].id: 0,
                              qs[4].id: "Because every new part can interact with every existing part."})
        db.add(AIChatLog(session_id="seed", student_id=student.id, chapter_id=ch1.id, slide_index=2,
                         question="What was the software crisis?",
                         response="The software crisis was named at the 1968 NATO conference."))

        db.add(Notification(user_id=teacher.id,
                            message="Lecture for “What is Software Engineering?” is ready.",
                            link_route=f"/teacher/course/{course.id}/chapter/{ch1.id}", read=True))
        db.add(Notification(user_id=teacher.id,
                            message="An Nguyen submitted “Chapter 1 — Foundations Quiz” — answers need grading.",
                            link_route="/teacher/grading", read=False))
        db.commit()
        print("Seed complete.")
        print("  Teacher:  linh.pham@hust.edu.vn / Teach123")
        print("  Student:  an.nguyen@sis.hust.edu.vn / Learn123")
        print("  Join code: SE204X")
    finally:
        db.close()


if __name__ == "__main__":
    run()
