"""
AI Chat Service – FINAL PROFESSIONAL DCET DESIGN
✔ RAG-first but NOT RAG-dependent
✔ Auto subject & unit detection
✔ Step-by-step ONLY for numericals
✔ Point-wise answers with spacing
✔ Bold keywords automatically
✔ Always adds Exam Tip
"""

import os
import re
import random
from typing import Dict, List

from groq import Groq
from backend.services.rag_service import rag_service


# --------------------------------------------------
# GROQ CLIENT
# --------------------------------------------------
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

print("✅ AI Chat Service ready (Professional DCET Mode Enabled)")


# --------------------------------------------------
# CONSTANTS
# --------------------------------------------------
CONFIDENCE_MESSAGES = [
    "💪 Keep going, you're doing great!",
    "🧠 Smart question — very important for DCET.",
    "🔥 Nice one! This is a frequently asked concept.",
    "🚀 Good progress — keep practicing!"
]


# --------------------------------------------------
# HELPERS
# --------------------------------------------------
def is_numerical(question: str) -> bool:
    keywords = [
        "solve", "calculate", "determinant", "matrix",
        "integration", "differentiate", "equation",
        "find", "evaluate", "rank"
    ]
    return any(k in question.lower() for k in keywords)


def detect_subject(question: str) -> str:
    q = question.lower()

    if any(w in q for w in ["matrix", "determinant", "integration", "limit"]):
        return "Engineering Mathematics"

    if any(w in q for w in ["current", "voltage", "resistance", "ohm"]):
        return "Electrical Engineering"

    if any(w in q for w in ["atm", "bank", "locker", "fd", "interest"]):
        return "Banking & Management"

    return "General"


def detect_unit(question: str) -> str:
    match = re.search(r"unit\s*(\d+)", question.lower())
    return f"Unit-{match.group(1)}" if match else "Auto"


# --------------------------------------------------
# MAIN ENTRY
# --------------------------------------------------
def process_ai_query(
    question: str,
    subject_id: int = None,
    unit_id: int = None
) -> Dict:

    subject = detect_subject(question)
    unit = detect_unit(question)
    numerical = is_numerical(question)

    # --------------------------------------------------
    # RAG (OPTIONAL)
    # --------------------------------------------------
    context_text = ""

    if subject_id and unit_id:
        chunks = rag_service.retrieve_context(
            subject_id=subject_id,
            unit_id=unit_id,
            query=question,
            top_k=5
        )
        context_text = "\n\n".join(c["text"] for c in chunks)

    # --------------------------------------------------
    # SYSTEM PROMPT (VERY IMPORTANT)
    # --------------------------------------------------
    system_prompt = f"""
You are a PROFESSIONAL DCET EXAM TEACHER.

================ ANSWER FORMAT (MANDATORY) ================

GENERAL RULES:
- Write answers in POINT-WISE format
- Use ONLY 2 to 4 points
- EACH point must start on a NEW LINE
- Leave ONE blank line between points
- IMPORTANT KEYWORDS must be in **BOLD**
- Keep language SIMPLE and EXAM-ORIENTED
- Avoid long paragraphs

NUMERICAL RULES:
- Apply ONLY if the question involves calculation or math
- Use STEP-BY-STEP format:
  Step 1: Formula
  Step 2: Substitution
  Step 3: Simplification
  Step 4: Final Answer
- Do NOT use steps for theory questions

ENDING RULE:
- ALWAYS end the answer with:
  **📌 Exam Tip:** (1 short useful line)

CONTENT SOURCE:
- If textbook content is available → use it
- If NOT → answer confidently using core knowledge
- NEVER say "content not available" or "I don’t know"

TONE:
- Calm
- Friendly
- Like a good lecturer
===========================================================
"""

    # --------------------------------------------------
    # USER PROMPT
    # --------------------------------------------------
    user_prompt = f"""
TEXTBOOK CONTENT (may be empty):
{context_text if context_text else "None"}

QUESTION:
{question}
"""

    # --------------------------------------------------
    # AI CALL
    # --------------------------------------------------
    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.4,
        max_tokens=700
    )

    answer = response.choices[0].message.content.strip()

    return {
        "success": True,
        "answer": answer,
        "subject": subject,
        "unit": unit,
        "tip": random.choice(CONFIDENCE_MESSAGES)
    }
