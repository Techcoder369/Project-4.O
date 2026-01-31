"""
Math Quiz Service (PRO – DCET Stable)
✔ Math symbol safe
✔ JSON repair hardened
✔ Retry protected
✔ RAG-based
"""

import os
import json
import re
from typing import Dict, Set

from groq import Groq
from backend.services.rag_service import rag_service

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

MAX_RETRIES = 5


# -------------------------------------------------
# SAFE JSON EXTRACTOR (FIXED)
# -------------------------------------------------

def extract_json(text: str) -> Dict:
    """
    Extract and safely repair JSON from LLM output
    """
    try:
        # Remove code blocks
        text = re.sub(r"```[\s\S]*?```", "", text)

        # Extract first JSON object only
        match = re.search(r"\{[\s\S]*?\}", text)
        if not match:
            return {}

        raw = match.group()

        # Fix unquoted KEYS only (not values!)
        raw = re.sub(r'(?<!")(\b[a-zA-Z_][a-zA-Z0-9_]*\b)\s*:', r'"\1":', raw)

        # Remove trailing commas
        raw = re.sub(r",\s*}", "}", raw)
        raw = re.sub(r",\s*]", "]", raw)

        return json.loads(raw)

    except Exception:
        return {}


# -------------------------------------------------
# CORE MATH MCQ GENERATOR
# -------------------------------------------------

def generate_math_mcq(context: str, asked: Set[str]) -> Dict:
    previous = "\n".join(f"- {q}" for q in asked) or "None"

    prompt = f"""
You are a DCET Mathematics question paper setter.

STRICT RULES:
- Generate ONE numerical-based MCQ
- Preserve math symbols exactly (| |, √, ^, -, +, ×)
- DCET / Diploma level
- EXACTLY 4 options
- ONE correct answer
- Short explanation
- DO NOT use markdown
- DO NOT add extra text
- Output ONLY JSON

DO NOT repeat these questions:
{previous}

FORMAT:
{{
  "question": "Find the determinant |A| where A = [[1,2],[3,4]]",
  "options": ["-2", "2", "0", "1"],
  "correct_index": 0,
  "explanation": "Determinant |A| = ad - bc = 4 - 6 = -2"
}}

STUDY MATERIAL:
{context[:2500]}
"""

    for _ in range(MAX_RETRIES):
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": "You generate clean JSON only."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
            max_tokens=450
        )

        parsed = extract_json(response.choices[0].message.content)

        if (
            parsed
            and isinstance(parsed.get("question"), str)
            and isinstance(parsed.get("options"), list)
            and len(parsed["options"]) == 4
            and isinstance(parsed.get("correct_index"), int)
            and isinstance(parsed.get("explanation"), str)
        ):
            q = parsed["question"].strip().lower()
            if q not in asked:
                return parsed

    return {}


# -------------------------------------------------
# PUBLIC API
# -------------------------------------------------

def generate_math_quiz(subject_id: int, unit_id: int, difficulty: str = "medium") -> Dict:
    chunks = rag_service.retrieve_context(
        subject_id=subject_id,
        unit_id=unit_id,
        top_k=30
    )

    context = " ".join(c["text"] for c in chunks if c.get("text"))
    if len(context) < 300:
        return {
            "success": False,
            "message": "Insufficient mathematics content"
        }

    count = {"easy": 5, "medium": 8, "hard": 10}.get(difficulty, 8)

    questions = []
    asked = set()

    for _ in range(count * 3):
        if len(questions) >= count:
            break

        mcq = generate_math_mcq(context, asked)
        if mcq:
            asked.add(mcq["question"].lower())
            questions.append(mcq)

    if not questions:
        return {
            "success": False,
            "message": "Math MCQ generation failed"
        }

    return {
        "success": True,
        "difficulty": difficulty,
        "questions": questions
    }
