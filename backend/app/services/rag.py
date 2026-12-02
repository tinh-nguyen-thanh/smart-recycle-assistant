"""F3 (B) - RAG: tìm mục tri thức gần nhất với câu hỏi chatbot.

Kho tri thức dùng chung với F2: backend/app/data/f2_knowledge.json (mỗi nhãn là một đoạn).
"""
import os
from functools import lru_cache

import numpy as np

from google import genai
from google.genai import types

from app.routers.guide import load_knowledge

from dotenv import load_dotenv
load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
EMBED_MODEL = "gemini-embedding-001"

# # EMBED_MODEL = "qwen3-embedding:0.6b"
# EMBED_MODEL = "bge-m3"


def build_chunks() -> list[dict]:
    """Mỗi nhãn rác thành một đoạn văn bản để tìm kiếm."""
    data = load_knowledge()
    chunks = []
    for label, item in data["labels"].items():
        group = data["groups"][item["group"]]
        guide = item["guide"]
        
        # Lấy an toàn dù name và warning nằm ở ngoài hay bên trong guide
        name = item.get("name") or guide.get("name", label)
        warning = item.get("warning") or guide.get("warning")
        
        lines = [
            f"{name} - nhóm {group['name']}.",
            f"Ví dụ: {', '.join(guide['examples'])}.",
            guide["summary"],
            "Các bước: " + " ".join(guide["steps"]),
            "Không nên: " + " ".join(guide["dont"]),
        ]
        if warning:
            lines.append(warning)
        chunks.append({"label": label, "text": "\n".join(lines)})
    return chunks


def embed(texts: list[str], task_type: str = "RETRIEVAL_DOCUMENT") -> np.ndarray:
    """Đổi văn bản thành vector bằng Gemini Embedding, chuẩn hóa độ dài về 1."""
    result = client.models.embed_content(
        model=EMBED_MODEL,
        contents=texts,
        config=types.EmbedContentConfig(task_type=task_type),
    )
    vectors = np.array([e.values for e in result.embeddings])
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


@lru_cache(maxsize=1)
def index():
    """Tính vector cho kho tri thức một lần rồi giữ trong bộ nhớ."""
    chunks = build_chunks()
    return chunks, embed([c["text"] for c in chunks], task_type="RETRIEVAL_DOCUMENT")


def search(question: str, top_k: int = 2) -> list[dict]:
    """Trả về top_k đoạn gần câu hỏi nhất, kèm điểm cosine (càng gần 1 càng giống)."""
    chunks, vectors = index()
    scores = vectors @ embed([question], task_type="RETRIEVAL_QUERY")[0]
    best = np.argsort(scores)[::-1][:top_k]
    return [{**chunks[i], "score": float(scores[i])} for i in best]


if __name__ == "__main__":
    for q in [
        "Hộp pizza dính dầu mỡ có tái chế được không?",
        "Pin điện thoại hỏng bỏ ở đâu?",
        "vo lon bia bo dau",
        "Túi ni lông đựng đồ ăn",
        "Thuốc hết hạn sử dụng",
    ]:
        print(q)
        for hit in search(q):
            print(f"  {hit['score']:.3f}  {hit['label']}")