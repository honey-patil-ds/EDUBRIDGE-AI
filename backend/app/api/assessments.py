import json
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.core.database import get_db
from app.models.entities import AssessmentAttempt, AuditLog, User

router = APIRouter(tags=["Assessments"])
choice_random = secrets.SystemRandom()

SYNONYMS = [
    ("abundant", "plentiful", ["scarce", "narrow", "fragile"]),
    ("brief", "concise", ["distant", "careless", "ordinary"]),
    ("cautious", "careful", ["reckless", "eager", "silent"]),
    ("diligent", "hardworking", ["uncertain", "sleepy", "distant"]),
    ("expand", "enlarge", ["reduce", "divide", "pause"]),
    ("fragile", "delicate", ["sturdy", "ancient", "common"]),
    ("genuine", "authentic", ["false", "recent", "simple"]),
    ("hostile", "unfriendly", ["helpful", "patient", "quiet"]),
    ("novice", "beginner", ["expert", "leader", "judge"]),
    ("reluctant", "unwilling", ["eager", "certain", "polite"]),
]


def _multiple_choice(prompt: str, correct: int, distractors: list[int], topic: str) -> dict:
    options = list(dict.fromkeys([correct, *distractors]))
    while len(options) < 4:
        options.append(correct + len(options) + 1)
    options = options[:4]
    choice_random.shuffle(options)
    return {
        "id": str(uuid.uuid4()),
        "category": "Quantitative aptitude",
        "topic": topic,
        "prompt": prompt,
        "choices": [str(value) for value in options],
        "answer_index": options.index(correct),
    }


def generate_questions() -> list[dict]:
    questions: list[dict] = []
    for _ in range(4):
        first, second = choice_random.randint(12, 90), choice_random.randint(11, 80)
        answer = first + second
        questions.append(_multiple_choice(
            f"A workshop uses {first} components on Monday and {second} on Tuesday. How many are used altogether?",
            answer,
            [answer - 3, answer + 4, answer + 9],
            "Arithmetic",
        ))
    for _ in range(3):
        first, second = choice_random.randint(3, 12), choice_random.randint(4, 15)
        answer = first * second
        questions.append(_multiple_choice(
            f"A team has {first} rows with {second} seats in each row. How many seats are there?",
            answer,
            [answer - first, answer + second, answer + first],
            "Arithmetic",
        ))
    for _ in range(3):
        percent = choice_random.choice([10, 20, 25, 50])
        denominator = {10: 10, 20: 5, 25: 4, 50: 2}[percent]
        base = choice_random.randint(4, 25) * denominator
        answer = base * percent // 100
        questions.append(_multiple_choice(
            f"What is {percent}% of {base}?",
            answer,
            [answer + 2, answer * 2 + 1, max(0, answer - 3)],
            "Percentages",
        ))

    for _ in range(5):
        first, step = choice_random.randint(2, 20), choice_random.randint(2, 9)
        sequence = [first + step * index for index in range(4)]
        answer = first + step * 4
        questions.append(_multiple_choice(
            f"What number comes next in this sequence: {', '.join(map(str, sequence))}, ?",
            answer,
            [answer - step, answer + step, answer + 2],
            "Number patterns",
        ))
    for _ in range(5):
        first = choice_random.randint(2, 8)
        sequence = [first * (2 ** index) for index in range(4)]
        answer = first * 16
        questions.append(_multiple_choice(
            f"What number comes next in this sequence: {', '.join(map(str, sequence))}, ?",
            answer,
            [answer // 2, answer + first, answer + 2],
            "Number patterns",
        ))

    for word, answer, distractors in SYNONYMS:
        options = [answer, *distractors]
        choice_random.shuffle(options)
        questions.append({
            "id": str(uuid.uuid4()),
            "category": "Verbal ability",
            "topic": "Vocabulary",
            "prompt": f"Choose the closest meaning of “{word}”.",
            "choices": options,
            "answer_index": options.index(answer),
        })

    choice_random.shuffle(questions)
    return questions


class AssessmentSubmission(BaseModel):
    answers: dict[str, int] = Field(max_length=30)


@router.post("/aptitude/start", status_code=201)
def start_aptitude(
    user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    if not user.college_id:
        raise HTTPException(status_code=403, detail="Institution membership is required")
    now = datetime.now(timezone.utc)
    active_attempts = db.query(AssessmentAttempt).filter(
        AssessmentAttempt.student_id == user.id,
        AssessmentAttempt.assessment_type == "aptitude",
        AssessmentAttempt.submitted_at.is_(None),
    ).order_by(AssessmentAttempt.started_at.desc()).all()
    for active_attempt in active_attempts:
        expiry = active_attempt.expires_at
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if expiry > now:
            raise HTTPException(status_code=409, detail="Submit or wait for your active aptitude attempt to expire")
    questions = generate_questions()
    attempt = AssessmentAttempt(
        student_id=user.id,
        college_id=user.college_id,
        assessment_type="aptitude",
        question_set=json.dumps(questions),
        total_questions=len(questions),
        expires_at=now + timedelta(minutes=30),
    )
    db.add(attempt)
    db.add(AuditLog(
        college_id=user.college_id,
        user_id=user.id,
        action="APTITUDE_ASSESSMENT_STARTED",
        details=attempt.id,
    ))
    db.commit()
    db.refresh(attempt)
    public_questions = [{
        key: question[key] for key in ("id", "category", "topic", "prompt", "choices")
    } for question in questions]
    return {
        "attempt_id": attempt.id,
        "started_at": attempt.started_at.isoformat(),
        "expires_at": attempt.expires_at.isoformat(),
        "duration_minutes": 30,
        "questions": public_questions,
    }


@router.post("/attempts/{attempt_id}/submit")
def submit_assessment(
    attempt_id: str,
    payload: AssessmentSubmission,
    user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    attempt = db.query(AssessmentAttempt).filter(
        AssessmentAttempt.id == attempt_id,
        AssessmentAttempt.student_id == user.id,
        AssessmentAttempt.college_id == user.college_id,
    ).first()
    if not attempt:
        raise HTTPException(status_code=404, detail="Assessment attempt not found")
    if attempt.submitted_at:
        raise HTTPException(status_code=409, detail="Assessment attempt has already been submitted")
    expires_at = attempt.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > expires_at:
        raise HTTPException(status_code=410, detail="Assessment time has expired")

    questions = json.loads(attempt.question_set)
    by_id = {question["id"]: question for question in questions}
    if any(question_id not in by_id for question_id in payload.answers):
        raise HTTPException(status_code=422, detail="Answer set contains an unknown question")
    if any(
        answer_index < 0 or answer_index >= len(by_id[question_id]["choices"])
        for question_id, answer_index in payload.answers.items()
    ):
        raise HTTPException(status_code=422, detail="Answer choice is outside the available options")
    score = sum(
        payload.answers.get(question["id"]) == question["answer_index"]
        for question in questions
    )
    attempt.submitted_answers = json.dumps(payload.answers)
    attempt.score = score
    attempt.submitted_at = datetime.now(timezone.utc)
    db.add(AuditLog(
        college_id=user.college_id,
        user_id=user.id,
        action="APTITUDE_ASSESSMENT_SUBMITTED",
        details=f"{attempt.id}: {score}/{attempt.total_questions}",
    ))
    db.commit()
    return {
        "attempt_id": attempt.id,
        "score": score,
        "total_questions": attempt.total_questions,
        "percentage": round(score / attempt.total_questions * 100, 1),
        "submitted_at": attempt.submitted_at.isoformat(),
    }


@router.get("/attempts")
def list_attempts(user: User = Depends(require_roles("student")), db: Session = Depends(get_db)):
    rows = db.query(AssessmentAttempt).filter(
        AssessmentAttempt.student_id == user.id,
        AssessmentAttempt.college_id == user.college_id,
    ).order_by(AssessmentAttempt.started_at.desc()).limit(50).all()
    return [{
        "id": row.id,
        "type": row.assessment_type,
        "score": row.score,
        "total_questions": row.total_questions,
        "started_at": row.started_at.isoformat(),
        "submitted_at": row.submitted_at.isoformat() if row.submitted_at else None,
    } for row in rows]
