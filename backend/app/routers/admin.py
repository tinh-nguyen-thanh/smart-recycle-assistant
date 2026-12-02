"""Router quản trị (/admin): duyệt nhãn người dùng đã sửa (F7). Chỉ tài khoản admin dùng được.

- GET  /admin/feedback                      danh sách lượt quét đã sửa nhãn, kèm số liệu tổng hợp
- POST /admin/feedback/{id}/review          duyệt (approved), từ chối (rejected) hoặc đưa về chờ (pending)

Nhãn sửa chỉ được ai/scripts/export_feedback.py đưa vào tập huấn luyện khi đã approved.
"""
from collections import Counter
from datetime import timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.models.scan import ScanSession
from app.security import get_admin_user

router = APIRouter(prefix="/admin", tags=["Quản trị"])

SUSPECT_CONF = 0.9  # trùng ngưỡng "can_xem_ky" trong ai/scripts/export_feedback.py


class ReviewIn(BaseModel):
    decision: Literal["pending", "approved", "rejected"]


@router.get("/feedback")
def list_feedback(
    status: Literal["all", "pending", "approved", "rejected"] = "all",
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    rows = db.execute(
        select(ScanSession, User)
        .join(User, ScanSession.user_id == User.id, isouter=True)
        .where(ScanSession.corrected_material.is_not(None))
        .where(ScanSession.corrected_material != ScanSession.material_code)
        .order_by(ScanSession.id.desc())
    ).all()

    counts, pairs, items = Counter(), Counter(), []
    suspect = 0
    for scan, user in rows:
        st = scan.review_status or "pending"
        counts[st] += 1
        pairs[(scan.material_code, scan.corrected_material)] += 1
        flag = scan.confidence is not None and scan.confidence >= SUSPECT_CONF
        if flag and st == "pending":
            suspect += 1
        if status != "all" and st != status:
            continue
        t = scan.created_at
        if t.tzinfo is None:  # SQLite không lưu múi giờ, giá trị lưu là UTC
            t = t.replace(tzinfo=timezone.utc)
        items.append({
            "id": scan.id,
            "original": scan.material_code,
            "label": scan.corrected_material,
            "confidence": scan.confidence,
            "suspect": flag,
            "note": scan.note,
            "review_status": st,
            "user": (user.display_name or user.email) if user else None,
            "time": t.isoformat(timespec="seconds"),
            "image": f"/uploads/{scan.image_path}" if scan.image_path else None,
        })

    return {
        "summary": {
            "pending": counts["pending"],
            "approved": counts["approved"],
            "rejected": counts["rejected"],
            "total": len(rows),
            "suspect": suspect,
        },
        "pairs": [{"original": a, "label": b, "count": c} for (a, b), c in pairs.most_common(8)],
        "items": items,
    }


@router.post("/feedback/{scan_id}/review")
def review_feedback(
    scan_id: int,
    body: ReviewIn,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    scan = db.get(ScanSession, scan_id)
    if scan is None or scan.corrected_material is None or scan.corrected_material == scan.material_code:
        raise HTTPException(status_code=404, detail=f"Lượt quét id={scan_id} không có nhãn sửa để duyệt")
    scan.review_status = body.decision
    db.commit()
    return {"id": scan.id, "review_status": scan.review_status}
