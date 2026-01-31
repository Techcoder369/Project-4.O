# backend/utils/math_pdf_extractor.py

import pdfplumber
import re

def extract_math_text(pdf_path: str) -> str:
    texts = []

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text(
                x_tolerance=2,
                y_tolerance=2,
                keep_blank_chars=True
            )
            if text:
                texts.append(text)

    full_text = "\n".join(texts)

    # Normalize common math symbols
    replacements = {
        "−": "-",
        "×": "*",
        "÷": "/",
        "∫": "∫",
        "Δ": "Δ",
        "≈": "=",
        "≠": "!=",
        "≤": "<=",
        "≥": ">="
    }

    for k, v in replacements.items():
        full_text = full_text.replace(k, v)

    # Remove garbage unicode blocks
    full_text = re.sub(r"[^\x00-\x7F\n]", " ", full_text)

    # Fix spacing
    full_text = re.sub(r"\s{2,}", " ", full_text)

    return full_text.strip()
