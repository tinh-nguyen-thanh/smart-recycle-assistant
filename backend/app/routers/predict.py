"""Router F1 (/predict) và F5 (/history) của A - bám theo docs/api.md và bảng scan_sessions của B."""
import io
import json
import uuid
from datetime import timezone
from functools import lru_cache
from pathlib import Path

import numpy as np
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.scan import ScanSession
from app.models import User
from app.security import get_current_user, get_optional_user
from app.services.gemini_vision import detect_multilabel_gemini

try:
    from app.routers.guide import get_guide  # hàm của C: trả về (group, guide) theo nhãn
except ImportError:
    def get_guide(label):
        return {"id": "tam", "name": label}, {"name": label}

router = APIRouter()

# backend/app/routers/predict.py -> parents[3] là thư mục gốc của repo
ROOT = Path(__file__).resolve().parents[3]
MODEL_PATH = ROOT / "ai" / "models" / "smart_recycle_model.onnx"
LABELS_PATH = ROOT / "ai" / "models" / "labels.json"
UPLOAD_DIR = ROOT / "backend" / "uploads"

IMG_SIZE = (224, 224)
MAX_BYTES = 8 * 1024 * 1024  # ảnh tối đa 8 MB


# ---------- Mô hình ONNX dự phòng: nạp một lần duy nhất ----------
@lru_cache(maxsize=1)
def get_session():
    import onnxruntime as ort

    return ort.InferenceSession(str(MODEL_PATH), providers=["CPUExecutionProvider"])


@lru_cache(maxsize=1)
def get_labels():
    return json.loads(LABELS_PATH.read_text(encoding="utf-8"))


def classify(img: Image.Image):
    """Trả về (nhãn, độ tin cậy). Mô hình nhận ảnh 224x224, pixel 0-255."""
    arr = np.asarray(img.convert("RGB").resize(IMG_SIZE, Image.BILINEAR), dtype="float32")
    sess = get_session()
    input_name = sess.get_inputs()[0].name
    probs = sess.run(None, {input_name: arr[None, ...]})[0][0]
    idx = int(np.argmax(probs))
    return get_labels()[idx], float(probs[idx])


# ---------- POST /predict ----------
@router.post("/predict")
def predict(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(status_code=400, detail="Tệp tải lên không phải ảnh")
    data = file.file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=400, detail="Ảnh quá lớn (tối đa 8 MB)")
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError):
        raise HTTPException(status_code=400, detail="Không đọc được ảnh")

    # 1. Ưu tiên nhận diện đa nhãn với Gemini API; tự động fallback sang ONNX nếu lỗi
    engine = "gemini-multilabel"
    try:
        raw_items = detect_multilabel_gemini(img)
    except Exception as e:
        print(">>> LOI GEMINI (chuyen sang ONNX):", repr(e))
        engine = "onnx-fallback"
        onnx_label, onnx_conf = classify(img)
        raw_items = [
            {
                "ten_vat_the": onnx_label,
                "label": onnx_label,
                "confidence": round(onnx_conf, 4),
                "vi_tri": "Trung tâm khung hình",
            }
        ]

    # 2. Gắn thông tin nhóm rác và hướng dẫn xử lý cho từng vật thể
    enriched_items = []
    for item in raw_items:
        g_group, g_guide = get_guide(item["label"])
        enriched_items.append(
            {
                "ten_vat_the": item["ten_vat_the"],
                "label": item["label"],
                "confidence": item["confidence"],
                "vi_tri": item["vi_tri"],
                "box_2d": item.get("box_2d", []),
                "group": g_group,
                "guide": g_guide,
            }
        )

    primary = enriched_items[0]
    label = primary["label"]
    confidence = primary["confidence"]

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    image_name = f"{uuid.uuid4().hex}.jpg"
    img.convert("RGB").save(UPLOAD_DIR / image_name, quality=90)

    scan = ScanSession(
        user_id=user.id if user else None,
        scan_type="image",
        material_code=label,
        confidence=confidence,
        image_path=image_name,
    )
    db.add(scan)
    db.commit()
    db.refresh(scan)

    return {
        "id": scan.id,
        "label": label,
        "confidence": round(confidence, 4),
        "group": primary["group"],
        "guide": primary["guide"],
        "is_multi_label": len(enriched_items) > 1,
        "engine": engine,
        "items": enriched_items,
    }


# ---------- GET /history ----------
@router.get("/history")
def history(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rows = db.scalars(
        select(ScanSession)
        .where(ScanSession.user_id == user.id)
        .order_by(ScanSession.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    items = []
    for r in rows:
        corrected = r.corrected_material is not None and r.corrected_material != r.material_code
        t = r.created_at
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        item = {
            "id": r.id,
            "label": r.corrected_material if corrected else r.material_code,
            "confidence": r.confidence,
            "time": t.isoformat(timespec="seconds"),
            "image": f"/uploads/{r.image_path}" if r.image_path else None,
        }
        if corrected:
            item["corrected"] = True
            item["original"] = r.material_code
            item["review_status"] = r.review_status or "pending"
        items.append(item)
    return items