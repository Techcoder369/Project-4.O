"""
Quiz and Flashcard Routes
Handles quiz generation, submission, and flashcard operations
"""

import json
from datetime import datetime
from flask import Blueprint, request, jsonify
from functools import wraps

from backend.services.auth_service import verify_token
from backend.services.ai_service import generate_quiz, generate_flashcards
from backend.services.math_quiz_service import generate_math_quiz  # ✅ NEW

from backend.models.database import (
    SessionLocal,
    QuizAttempt,
    FlashcardSession,
    Subject,
    Unit,
    StudentPerformance
)

quiz_bp = Blueprint('quiz', __name__, url_prefix='/quiz')


# =====================================================
# AUTH DECORATOR
# =====================================================

def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization', '')
        if not auth_header.startswith('Bearer '):
            return jsonify({"success": False, "message": "No token provided"}), 401

        token = auth_header.split(' ')[1]
        result = verify_token(token)

        if not result["success"]:
            return jsonify({"success": False, "message": result["message"]}), 401

        request.user_id = result["payload"]["user_id"]
        request.user_role = result["payload"]["role"]
        return f(*args, **kwargs)
    return decorated


# =====================================================
# SUBJECT TYPE CHECK
# =====================================================

def is_math_subject(subject_name: str) -> bool:
    return subject_name.lower() in [
        "mathematics",
        "engineering mathematics",
        "applied mathematics",
        "maths"
    ]


# =====================================================
# GENERATE QUIZ / FLASHCARDS
# =====================================================

@quiz_bp.route('/generate', methods=['POST'])
@require_auth
def generate_quiz_route():
    data = request.get_json()

    subject_id = data.get('subject_id')
    unit_id = data.get('unit_id')
    difficulty = data.get('difficulty', 'medium')
    mode = data.get('mode', 'quiz')

    if not subject_id or not unit_id:
        return jsonify({"success": False, "message": "Subject and unit are required"}), 400

    if difficulty not in ['easy', 'medium', 'hard']:
        difficulty = 'medium'

    db = SessionLocal()
    try:
        subject = db.query(Subject).filter(Subject.id == subject_id).first()
        unit = db.query(Unit).filter(Unit.id == unit_id).first()

        if not subject or not unit:
            return jsonify({"success": False, "message": "Subject or unit not found"}), 404

        # ---------------- FLASHCARD MODE ----------------
        if mode == 'flashcard':
            result = generate_flashcards(subject_id, unit_id, difficulty)

            if result["success"]:
                session = FlashcardSession(
                    user_id=request.user_id,
                    subject_id=subject_id,
                    unit_id=unit_id,
                    total_cards=len(result["flashcards"]),
                    flashcards_data=json.dumps(result["flashcards"])
                )
                db.add(session)
                db.commit()
                result["session_id"] = session.id

        # ---------------- QUIZ MODE ----------------
        else:
            # ✅ AUTO SWITCH: MATHS vs OTHER SUBJECTS
            if is_math_subject(subject.name):
                result = generate_math_quiz(
                    subject_id=subject_id,
                    unit_id=unit_id,
                    difficulty=difficulty
                )
            else:
                result = generate_quiz(
                    subject_id=subject_id,
                    unit_id=unit_id,
                    difficulty=difficulty
                )

            if result["success"]:
                attempt = QuizAttempt(
                    user_id=request.user_id,
                    subject_id=subject_id,
                    unit_id=unit_id,
                    difficulty=difficulty,
                    total_questions=len(result["questions"]),
                    questions_data=json.dumps(result["questions"])
                )
                db.add(attempt)
                db.commit()
                result["attempt_id"] = attempt.id

        result["subject_name"] = subject.name
        result["unit_name"] = unit.name

        return jsonify(result), 200 if result["success"] else 400

    finally:
        db.close()


# =====================================================
# SUBMIT QUIZ
# =====================================================

@quiz_bp.route('/submit', methods=['POST'])
@require_auth
def submit_quiz():
    data = request.get_json()

    attempt_id = data.get('attempt_id')
    answers = data.get('answers', [])
    time_spent = data.get('time_spent_seconds', 0)

    if not attempt_id:
        return jsonify({"success": False, "message": "Attempt ID is required"}), 400

    db = SessionLocal()
    try:
        attempt = db.query(QuizAttempt).filter(
            QuizAttempt.id == attempt_id,
            QuizAttempt.user_id == request.user_id
        ).first()

        if not attempt:
            return jsonify({"success": False, "message": "Quiz attempt not found"}), 404

        questions = json.loads(attempt.questions_data)

        correct_count = 0
        results = []

        for i, question in enumerate(questions):
            user_answer = answers[i] if i < len(answers) else -1
            is_correct = user_answer == question["correct_index"]

            if is_correct:
                correct_count += 1

            results.append({
                "question": question["question"],
                "options": question["options"],
                "correct_index": question["correct_index"],
                "user_answer": user_answer,
                "is_correct": is_correct,
                "explanation": question["explanation"]
            })

        score_percentage = (correct_count / len(questions) * 100) if questions else 0

        attempt.correct_answers = correct_count
        attempt.score_percentage = score_percentage
        attempt.answers_data = json.dumps(answers)
        attempt.completed_at = datetime.utcnow()
        attempt.time_spent_seconds = time_spent

        # ---------------- PERFORMANCE UPDATE ----------------
        performance = db.query(StudentPerformance).filter(
            StudentPerformance.user_id == request.user_id,
            StudentPerformance.unit_id == attempt.unit_id
        ).first()

        if not performance:
            performance = StudentPerformance(
                user_id=request.user_id,
                unit_id=attempt.unit_id,
                total_attempted=0,
                correct_answers=0,
                accuracy=0.0
            )
            db.add(performance)

        performance.total_attempted += len(questions)
        performance.correct_answers += correct_count

        if performance.total_attempted > 0:
            performance.accuracy = round(
                (performance.correct_answers / performance.total_attempted) * 100, 2
            )

        db.commit()

        return jsonify({
            "success": True,
            "score": correct_count,
            "total": len(questions),
            "percentage": round(score_percentage, 1),
            "results": results,
            "time_spent_seconds": time_spent
        }), 200

    finally:
        db.close()


# =====================================================
# FLASHCARD COMPLETE
# =====================================================

@quiz_bp.route('/flashcard/complete', methods=['POST'])
@require_auth
def complete_flashcard_session():
    data = request.get_json()

    session_id = data.get('session_id')
    cards_known = data.get('cards_known', 0)
    cards_unknown = data.get('cards_unknown', 0)
    time_spent = data.get('time_spent_seconds', 0)

    if not session_id:
        return jsonify({"success": False, "message": "Session ID is required"}), 400

    db = SessionLocal()
    try:
        session = db.query(FlashcardSession).filter(
            FlashcardSession.id == session_id,
            FlashcardSession.user_id == request.user_id
        ).first()

        if not session:
            return jsonify({"success": False, "message": "Flashcard session not found"}), 404

        session.cards_known = cards_known
        session.cards_unknown = cards_unknown
        session.completed_at = datetime.utcnow()
        session.time_spent_seconds = time_spent

        db.commit()

        return jsonify({
            "success": True,
            "message": "Flashcard session completed",
            "cards_known": cards_known,
            "cards_unknown": cards_unknown,
            "total_cards": session.total_cards
        }), 200

    finally:
        db.close()


# =====================================================
# QUIZ HISTORY
# =====================================================

@quiz_bp.route('/history', methods=['GET'])
@require_auth
def get_quiz_history():
    db = SessionLocal()
    try:
        attempts = db.query(QuizAttempt).filter(
            QuizAttempt.user_id == request.user_id
        ).order_by(QuizAttempt.started_at.desc()).limit(20).all()

        history = []
        for attempt in attempts:
            subject = db.query(Subject).filter(Subject.id == attempt.subject_id).first()
            unit = db.query(Unit).filter(Unit.id == attempt.unit_id).first()

            history.append({
                "id": attempt.id,
                "subject_name": subject.name if subject else "Unknown",
                "unit_name": unit.name if unit else "Unknown",
                "difficulty": attempt.difficulty,
                "score": attempt.correct_answers,
                "total": attempt.total_questions,
                "percentage": attempt.score_percentage,
                "date": attempt.started_at.isoformat() if attempt.started_at else None,
                "completed": attempt.completed_at is not None
            })

        return jsonify({"success": True, "history": history}), 200

    finally:
        db.close()
