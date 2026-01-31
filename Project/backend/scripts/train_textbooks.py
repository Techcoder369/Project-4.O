import os
import sys

# ✅ Add PROJECT ROOT to PYTHON PATH
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, PROJECT_ROOT)

from backend.services.rag_service import rag_service

# ===============================
# TEXTBOOKS TO TRAIN
# ===============================
BOOKS = [
    (
        r"uploads\8013d562-0868-4724-9e05-0e233804309f_MCQS_Workbook.pdf",
        1,  # subject_id (Engineering Maths)
        1   # unit_id
    ),
]

for path, subject_id, unit_id in BOOKS:
    if not os.path.exists(path):
        print(f"❌ File not found: {path}")
        continue

    print(f"📘 Training textbook: {path}")

    chunks = rag_service.ingest_document(
        file_path=path,
        subject_id=subject_id,
        unit_id=unit_id,
        document_id=hash(path)
    )

    print(f"✅ Trained {chunks} chunks")
