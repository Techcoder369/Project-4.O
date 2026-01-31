"""
AI Chat Routes
"""

from flask import Blueprint, request, jsonify
from functools import wraps

from backend.services.auth_service import verify_token
from backend.services.ai_chat_service import chat_with_ai

ai_chat_bp = Blueprint("ai_chat", __name__, url_prefix="/ai")

# ---------------- AUTH ----------------
def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return jsonify({"success": False, "message": "Unauthorized"}), 401

        token = auth.split(" ")[1]
        result = verify_token(token)
        if not result["success"]:
            return jsonify({"success": False, "message": "Invalid token"}), 401

        request.user_id = result["payload"]["user_id"]
        return f(*args, **kwargs)

    return decorated

# ---------------- CHAT ----------------
@ai_chat_bp.route("/chat", methods=["POST"])
@require_auth
def ai_chat():
    data = request.get_json()

    subject_id = data.get("subject_id")
    unit_id = data.get("unit_id")
    question = data.get("question")
    mode = data.get("mode", "chat")

    if not all([subject_id, unit_id, question]):
        return jsonify({"success": False, "message": "Missing data"}), 400

    result = chat_with_ai(subject_id, unit_id, question, mode)
    return jsonify(result), 200
