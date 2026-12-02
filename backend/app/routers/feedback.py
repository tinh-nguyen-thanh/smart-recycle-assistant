"""Router F7 (/feedback) của C - lưu nhãn người dùng sửa khi bấm "Kết quả sai?".

Ghi vào cột corrected_material của bảng scan_sessions (của B).
Ghi chú (note) chỉ được lưu khi bảng đã có cột note; trước đó vẫn trả về nhưng không lưu.

Chống sửa nhãn bừa (cách 5): chỉ người đã đăng nhập mới được sửa, và chỉ sửa lượt quét của chính mình.
Lượt quét lúc chưa đăng nhập (user_id rỗng) không ai sửa được, vì không biết ai đã chụp.
Nhãn sửa vẫn chỉ là đề xuất: ai/scripts/export_feedback.py xuất ra để nhóm duyệt trước khi huấn luyện lại.
"""
import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.scan import ScanSession
from app.models import User
from app.security import get_current_user

router = APIRouter(tags=["F7 - Sửa nhãn"])

# backend/app/routers/feedback.py -> parents[3] là thư mục gốc của repo
LABELS_PATH = Path(__file__).resolve().parents[3] / "ai" / "models" / "labels.json"
HAS_NOTE = hasattr(ScanSession, "note")  # True khi B đã thêm cột note


@lru_cache(maxsize=1)
def valid_labels() -> frozenset:
    # Nhãn hợp lệ lấy từ labels.json của mô hình, không ghi cứng
    return frozenset(json.loads(LABELS_PATH.read_text(encoding="utf-8")))


class FeedbackIn(BaseModel):
    id: int
    label: str
    note: str | None = Field(default=None, max_length=200)


def apply_feedback(scan, label: str, note: str | None) -> dict:
    """Cập nhật bản ghi theo nhãn người dùng chọn và trả về kết quả theo docs/api.md."""
    note = (note or "").strip() or None
    corrected = label != scan.material_code
    # Chọn lại đúng nhãn AI đã đoán thì coi như bỏ sửa
    scan.corrected_material = label if corrected else None
    if not corrected:
        note = None
    if HAS_NOTE:
        scan.note = note
    # Sửa nhãn mới (hoặc đổi sang nhãn khác) thì phải chờ duyệt lại; bỏ sửa thì xóa trạng thái
    scan.review_status = "pending" if corrected else None
    result = {
        "id": scan.id,
        "original": scan.material_code,
        "label": label,
        "corrected": corrected,
        "review_status": scan.review_status,
    }
    if note:
        result["note"] = note
    return result


@router.post("/feedback")
def feedback(
    body: FeedbackIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),  # không có token hoặc token sai: 401/403, không vào được tới đây
):
    if body.label not in valid_labels():
        raise HTTPException(status_code=400, detail=f"Nhãn '{body.label}' không có trong labels.json")
    scan = db.get(ScanSession, body.id)
    # Chỉ chủ lượt quét được sửa. Lượt quét của khách (user_id rỗng) cũng bị chặn.
    # Báo 404 cho mọi trường hợp để không lộ id lượt quét của người khác.
    if scan is None or scan.user_id is None or scan.user_id != user.id:
        raise HTTPException(status_code=404, detail=f"Không có lượt quét id={body.id}")
    result = apply_feedback(scan, body.label, body.note)
    db.commit()
    return result
