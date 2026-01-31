"""
Training Service
Handles PDF ingestion into FAISS
"""

from backend.services.rag_service import rag_service

def train_pdf(
    file_path: str,
    subject_id: int,
    unit_id: int,
    document_id: int
) -> int:
    return rag_service.ingest_document(
        file_path=file_path,
        subject_id=subject_id,
        unit_id=unit_id,
        document_id=document_id
    )
