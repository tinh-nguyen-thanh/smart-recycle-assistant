from pathlib import Path
from dotenv import load_dotenv

load_dotenv()  # Nạp biến môi trường từ backend/.env trước khi khởi tạo app

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.database import Base, engine
import app.models  # noqa: F401 (nạp model để create_all thấy các bảng)
from app.routers import admin, auth, chat, feedback, guide, predict, stats

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Smart Recycle Assistant")

UPLOAD_DIR = Path(__file__).resolve().parents[1] / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

app.include_router(predict.router)
app.include_router(guide.router)
app.include_router(feedback.router)
app.include_router(stats.router)
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(admin.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Sources"],
)


@app.get("/health")
def health():
    return {"status": "ok"}
