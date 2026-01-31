"""
Student Routes
Handles student profile, statistics, and quiz/flashcard operations
"""

from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify
from functools import wraps
from sqlalchemy import func, desc


from backend.services.auth_service import verify_token
from backend.models.database import (
    SessionLocal,
    User,
    Subject,
    QuizAttempt,
    FlashcardSession
)

student_bp = Blueprint("students", __name__, url_prefix="/students")

# ======================================================
# AUTH DECORATOR
# ======================================================
def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"success": False, "message": "No token provided"}), 401

        token = auth_header.split(" ")[1]
        result = verify_token(token)

        if not result["success"]:
            return jsonify({"success": False, "message": result["message"]}), 401

        request.user_id = result["payload"]["user_id"]
        return f(*args, **kwargs)

    return decorated

# ======================================================
# PROFILE (GET)
# ======================================================
@student_bp.route("/profile", methods=["GET"])
@require_auth
def get_profile():
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == request.user_id).first()
        if not user:
            return jsonify({"success": False, "message": "User not found"}), 404

        return jsonify({
            "success": True,
            "user": {
                "id": user.id,
                # ✅ REQUIRED BY FRONTEND
                "full_name": user.username,
                "dcet_reg_number": user.dcet_reg_number,
                "mobile_number": user.mobile_number,

                # editable academic info
                "college_name": user.college_name,
                "branch": user.branch,
                "semester": user.semester,
                "target_dcet_year": user.target_dcet_year,
            }
        }), 200
    finally:
        db.close()

# ======================================================
# PROFILE (UPDATE) – SAFE FIELDS ONLY
# ======================================================
@student_bp.route("/profile", methods=["PUT"])
@require_auth
def update_profile():
    data = request.get_json()
    db = SessionLocal()

    try:
        user = db.query(User).filter(User.id == request.user_id).first()
        if not user:
            return jsonify({"success": False, "message": "User not found"}), 404

        # ❌ DO NOT allow editing name or DCET
        user.college_name = data.get("college_name", user.college_name)
        user.branch = data.get("branch", user.branch)
        user.semester = data.get("semester", user.semester)
        user.target_dcet_year = data.get("target_dcet_year", user.target_dcet_year)
        user.updated_at = datetime.utcnow()

        db.commit()

        return jsonify({
            "success": True,
            "message": "Profile updated successfully",
            "user": {
                "college_name": user.college_name,
                "branch": user.branch,
                "semester": user.semester,
                "target_dcet_year": user.target_dcet_year
            }
        }), 200

    except Exception as e:
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        db.close()

# ======================================================
# DAILY STATS (LAST 7 DAYS)
# ======================================================
@student_bp.route("/stats/daily", methods=["GET"])
@require_auth
def get_daily_stats():
    db = SessionLocal()
    try:
        today = datetime.utcnow().date()
        stats = []

        for i in range(7):
            day = today - timedelta(days=i)
            start = datetime.combine(day, datetime.min.time())
            end = datetime.combine(day, datetime.max.time())

            quizzes = db.query(QuizAttempt).filter(
                QuizAttempt.user_id == request.user_id,
                QuizAttempt.started_at >= start,
                QuizAttempt.started_at <= end
            ).all()

            flashcards = db.query(FlashcardSession).filter(
                FlashcardSession.user_id == request.user_id,
                FlashcardSession.started_at >= start,
                FlashcardSession.started_at <= end
            ).all()

            total_questions = sum(q.total_questions for q in quizzes)
            correct_answers = sum(q.correct_answers for q in quizzes)

            accuracy = round((correct_answers / total_questions) * 100, 1) if total_questions else 0
            time_spent = sum(q.time_spent_seconds for q in quizzes) + \
                         sum(f.time_spent_seconds for f in flashcards)

            stats.append({
                "date": day.isoformat(),
                "quizzes_taken": len(quizzes),
                "flashcards_reviewed": sum(f.total_cards for f in flashcards),
                "accuracy": accuracy,
                "time_spent_minutes": round(time_spent / 60, 1)
            })

        return jsonify({"success": True, "stats": stats}), 200
    finally:
        db.close()

# ======================================================
# SUBJECT PERFORMANCE
# ======================================================
@student_bp.route("/stats/subjects", methods=["GET"])
@require_auth
def get_stats_by_subject():
    db = SessionLocal()
    try:
        subjects = db.query(Subject).all()
        stats = []

        for subject in subjects:
            quizzes = db.query(QuizAttempt).filter(
                QuizAttempt.user_id == request.user_id,
                QuizAttempt.subject_id == subject.id
            ).all()

            total_questions = sum(q.total_questions for q in quizzes)
            correct_answers = sum(q.correct_answers for q in quizzes)
            accuracy = round((correct_answers / total_questions) * 100, 1) if total_questions else 0

            stats.append({
                "subject_id": subject.id,
                "subject_name": subject.name,
                "short_name": subject.short_name,
                "quizzes_taken": len(quizzes),
                "accuracy": accuracy
            })

        return jsonify({"success": True, "stats": stats}), 200
    finally:
        db.close()


# ======================================================
# SUBJECT-WISE RANKING & LEADERBOARD
# ======================================================
@student_bp.route("/subject-ranking/<int:subject_id>", methods=["GET"])
@require_auth
def get_subject_ranking(subject_id):
    db = SessionLocal()
    try:
        # --------------------------------------------------
        # 1. Student's own performance in this subject
        # --------------------------------------------------
        my_stats = db.query(
            func.avg(QuizAttempt.score_percentage).label("avg"),
            func.max(QuizAttempt.score_percentage).label("max"),
            func.min(QuizAttempt.score_percentage).label("min"),
            func.count(QuizAttempt.id).label("attempts")
        ).filter(
            QuizAttempt.user_id == request.user_id,
            QuizAttempt.subject_id == subject_id
        ).first()

        # --------------------------------------------------
        # 2. Rank ALL students for this subject
        # --------------------------------------------------
        rankings = db.query(
            QuizAttempt.user_id,
            func.avg(QuizAttempt.score_percentage).label("avg_score")
        ).filter(
            QuizAttempt.subject_id == subject_id
        ).group_by(
            QuizAttempt.user_id
        ).order_by(
            desc("avg_score")
        ).all()

        if not rankings:
            return jsonify({
                "success": True,
                "message": "No data for this subject yet"
            }), 200

        # --------------------------------------------------
        # 3. Calculate rank
        # --------------------------------------------------
        rank = None
        for index, row in enumerate(rankings, start=1):
            if row.user_id == request.user_id:
                rank = index
                break

        total_students = len(rankings)
        percentile = round(((total_students - rank + 1) / total_students) * 100, 1) if rank else 0

        # --------------------------------------------------
        # 4. Top 5 leaderboard
        # --------------------------------------------------
        leaderboard = []
        for i, row in enumerate(rankings[:5], start=1):
            user = db.query(User).filter(User.id == row.user_id).first()
            leaderboard.append({
                "rank": i,
                "name": user.username if user else "Unknown",
                "avg_score": round(row.avg_score, 1)
            })

        subject = db.query(Subject).filter(Subject.id == subject_id).first()

        return jsonify({
            "success": True,
            "subject": subject.name if subject else "Unknown",

            "my_performance": {
                "average": round(my_stats.avg or 0, 1),
                "highest": round(my_stats.max or 0, 1),
                "lowest": round(my_stats.min or 0, 1),
                "attempts": my_stats.attempts
            },

            "my_rank": {
                "rank": rank,
                "total_students": total_students,
                "percentile": percentile
            },

            "leaderboard": leaderboard
        }), 200

    finally:
        db.close()



