"""
RAG Service (PRO – Windows Stable + Math Friendly)
✔ FAISS + Fallback ranking
✔ Math-safe PDF extraction
✔ Math-aware chunking
✔ Offline-safe embeddings
✔ No API keys required
"""

import os
import pickle
import re
from typing import List, Dict

import numpy as np
import faiss
import pdfplumber
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

# ---------------- CONFIG ----------------

UPLOAD_DIR = "uploads"
VECTOR_DB_DIR = "vector_db"

CHUNK_SIZE = 900
CHUNK_OVERLAP = 200
EMBEDDING_DIM = 384  # all-MiniLM-L6-v2

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(VECTOR_DB_DIR, exist_ok=True)

# ---------------- RAG SERVICE ----------------

class RAGService:
    def __init__(self):
        self.index_path = os.path.join(VECTOR_DB_DIR, "faiss_index.bin")
        self.meta_path = os.path.join(VECTOR_DB_DIR, "metadata.pkl")

        # ✅ OFFLINE-SAFE EMBEDDER
        try:
            self.embedder = SentenceTransformer(
                "all-MiniLM-L6-v2",
                local_files_only=True
            )
            print("✅ SentenceTransformer loaded (offline mode)")
        except Exception as e:
            print("⚠ Embedding model not available – TEXT ONLY MODE")
            self.embedder = None

        self.index = None
        self.metadata: List[Dict] = []
        self._load_or_create()

    # ---------- FAISS ----------

    def _load_or_create(self):
        try:
            if os.path.exists(self.index_path) and os.path.exists(self.meta_path):
                self.index = faiss.read_index(self.index_path)
                with open(self.meta_path, "rb") as f:
                    self.metadata = pickle.load(f)
                print("✅ FAISS index loaded")
                return
        except Exception as e:
            print("⚠ FAISS load failed:", e)

        self.index = faiss.IndexFlatIP(EMBEDDING_DIM)
        self.metadata = []
        print("🆕 New FAISS index created")

    def _save(self):
        faiss.write_index(self.index, self.index_path)
        with open(self.meta_path, "wb") as f:
            pickle.dump(self.metadata, f)

    # ---------- PDF EXTRACTION (MATH SAFE) ----------

    def extract_text_from_pdf(self, path: str) -> str:
        texts = []

        try:
            with pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text(
                        x_tolerance=2,
                        y_tolerance=2,
                        keep_blank_chars=True
                    )
                    if text:
                        texts.append(text)

            full_text = "\n".join(texts)

            # Normalize math symbols
            replacements = {
                "−": "-",
                "×": "*",
                "÷": "/",
                "≈": "=",
                "≠": "!=",
                "≤": "<=",
                "≥": ">="
            }

            for k, v in replacements.items():
                full_text = full_text.replace(k, v)

            # Keep ASCII + math-friendly symbols
            full_text = re.sub(r"[^\x00-\x7F\n\|\*\=\+\-\^\(\)\[\]\{\}<>/]", " ", full_text)

            # Normalize spaces
            full_text = re.sub(r"\s{2,}", " ", full_text)

            print(f"📄 Extracted math-safe text length: {len(full_text)}")
            return full_text.strip()

        except Exception as e:
            print("❌ PDF extraction failed:", e)
            return ""

    # ---------- MATH-AWARE CHUNKING ----------

    def chunk_text(self, text: str) -> List[str]:
        text = re.sub(r"\n{2,}", "\n\n", text)

        blocks = re.split(
            r"(?:\n\n|Q\d+\.|\bExample\b|\bExercise\b)",
            text,
            flags=re.IGNORECASE
        )

        chunks = []
        buffer = ""

        for b in blocks:
            if len(buffer) + len(b) < CHUNK_SIZE:
                buffer += b + "\n"
            else:
                chunks.append(buffer.strip())
                buffer = b

        if buffer.strip():
            chunks.append(buffer.strip())

        return chunks

    # ---------- EMBEDDINGS (SAFE) ----------

    def embed(self, texts: List[str]) -> np.ndarray | None:
        if self.embedder is None:
            return None

        vecs = self.embedder.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False
        )
        return vecs.astype("float32")

    # ---------- INGEST ----------

    def ingest_document(self, file_path, subject_id, unit_id, document_id):
        text = self.extract_text_from_pdf(file_path)
        chunks = self.chunk_text(text)

        if not chunks:
            return 0

        vectors = self.embed(chunks)

        # 🔁 TEXT-ONLY FALLBACK
        if vectors is None:
            print("⚠ Storing text only (no embeddings)")
            start = len(self.metadata)
            for i, chunk in enumerate(chunks):
                self.metadata.append({
                    "chunk_id": start + i,
                    "subject_id": subject_id,
                    "unit_id": unit_id,
                    "text": chunk
                })
            self._save()
            return len(chunks)

        start = self.index.ntotal
        self.index.add(vectors)

        for i, chunk in enumerate(chunks):
            self.metadata.append({
                "chunk_id": start + i,
                "subject_id": subject_id,
                "unit_id": unit_id,
                "text": chunk
            })

        self._save()
        print(f"✅ Stored {len(chunks)} chunks")
        return len(chunks)

    # ---------- RETRIEVAL (FAISS + FALLBACK) ----------

    def retrieve_context(self, subject_id, unit_id, query="", top_k=5) -> List[Dict]:
        filtered = [
            m for m in self.metadata
            if m["subject_id"] == subject_id and m["unit_id"] == unit_id
        ]

        if not filtered:
            return []

        if not query:
            return filtered[:top_k]

        if self.embedder is not None:
            try:
                q_vec = self.embed([query])
                scores, idxs = self.index.search(
                    q_vec,
                    min(top_k * 3, self.index.ntotal)
                )

                results = []
                valid = {m["chunk_id"]: m for m in filtered}

                for idx in idxs[0]:
                    if idx in valid:
                        results.append(valid[idx])
                    if len(results) >= top_k:
                        break

                if results:
                    return results
            except Exception:
                pass

        # 🔁 FINAL FALLBACK: cosine similarity
        texts = [m["text"] for m in filtered]
        text_vecs = self.embed(texts)
        q_vec = self.embed([query])

        if text_vecs is None or q_vec is None:
            return filtered[:top_k]

        sims = cosine_similarity(q_vec, text_vecs)[0]
        best = np.argsort(sims)[::-1][:top_k]

        return [filtered[i] for i in best]


# ---------- SINGLETON ----------

rag_service = RAGService()
