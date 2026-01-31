from flask import Blueprint, request, jsonify
from functools import wraps

from backend.services.auth_service import verify_token
from backend.services.ai_chat_service import process_ai_query

ai_bp = Blueprint("ai", __name__, url_prefix="/ai")


def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"success": False, "message": "Token missing"}), 401

        token = auth_header.split(" ")[1]
        result = verify_token(token)

        if not result.get("success"):
            return jsonify({"success": False, "message": "Invalid token"}), 401

        request.user_id = result["payload"]["user_id"]
        return f(*args, **kwargs)

    return decorated


@ai_bp.route("/chat", methods=["POST"])
@require_auth
def ai_chat():
    data = request.get_json() or {}

    question = data.get("question", "").strip()
    subject_id = data.get("subject_id")
    unit_id = data.get("unit_id")

    if not question:
        return jsonify({"success": False, "message": "Empty question"}), 400

    response = process_ai_query(
        question=question,
        subject_id=subject_id,
        unit_id=unit_id
    )

    return jsonify(response)
