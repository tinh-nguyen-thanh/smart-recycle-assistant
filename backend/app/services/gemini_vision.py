import io
import json
import os
from typing import List, Literal
from PIL import Image
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

MaterialCode = Literal[
    "giay",
    "nhua",
    "kim_loai",
    "thuy_tinh",
    "huu_co",
    "pin_nguy_hai",
    "tui_ni_long_xop",
    "rac_khac",
]


class DetectedWasteItem(BaseModel):
    ten_vat_the: str = Field(
        description="Tên cụ thể của món rác bằng tiếng Việt (ví dụ: Chai nhựa PET, Lon nước ngọt, Túi ni-lông)."
    )
    label: MaterialCode = Field(
        description="Mã nhóm rác chuẩn thuộc 1 trong 8 lớp: giay, nhua, kim_loai, thuy_tinh, huu_co, pin_nguy_hai, tui_ni_long_xop, rac_khac."
    )
    confidence: float = Field(
        description="Độ tin cậy dự đoán từ 0.0 đến 1.0."
    )
    vi_tri: str = Field(
        description="Mô tả ngắn vị trí vật thể trong ảnh (ví dụ: bên trái phía trước, ở giữa)."
    )
    box_2d: List[int] = Field(
        description="Khung bao vật thể theo tọa độ chuẩn hóa [ymin, xmin, ymax, xmax] trong khoảng 0 đến 1000."
    )


class MultiLabelResult(BaseModel):
    items: List[DetectedWasteItem] = Field(
        description="Danh sách các vật thể rác phân biệt được trong ảnh, sắp xếp theo mức độ nổi bật giảm dần."
    )


PROMPT_MULTILABEL = """
Bạn là hệ thống AI phân loại chất thải rắn sinh hoạt tại Việt Nam theo Điều 75 Luật Bảo vệ môi trường 2020.
Quan sát bức ảnh và liệt kê TẤT CẢ các vật thể rác thải có trong ảnh (có thể có 1 hoặc nhiều món rác khác loại).

Quy tắc ánh xạ trường `label` BẮT BUỘC dùng đúng 1 trong 8 mã sau:
- giay: Giấy, bìa carton, sách báo, hộp giấy.
- nhua: Nhựa cứng (chai PET, hộp nhựa, ly nhựa cứng, can nhựa).
- kim_loai: Lon nhôm, đồ hộp thiếc, nắp kim loại.
- thuy_tinh: Chai lọ thủy tinh, mảnh vỡ thủy tinh.
- huu_co: Thức ăn thừa, vỏ trái cây, rau củ, bã trà/cà phê.
- pin_nguy_hai: Pin tiểu, pin sạc, ắc quy nhỏ, bóng đèn huỳnh quang, rác điện tử nhỏ.
- tui_ni_long_xop: Túi ni-lông, hộp xốp đựng thức ăn, màng bọc thực phẩm, bao bì nhựa mềm.
- rac_khac: Khẩu trang, khăn giấy bẩn, tã bỉm, sành sứ vỡ, rác hỗn hợp không tái chế.

Với mỗi vật thể, trả về thêm `box_2d` là mảng 4 số nguyên `[ymin, xmin, ymax, xmax]` (thang đo 0..1000) bao quanh chính xác vật thể đó.
"""


def _normalize_box(box) -> List[int]:
    if not isinstance(box, (list, tuple)) or len(box) != 4:
        return []
    try:
        vals = [max(0, min(1000, int(round(float(v))))) for v in box]
        if vals[2] <= vals[0] or vals[3] <= vals[1]:
            return []
        return vals
    except (TypeError, ValueError):
        return []


def detect_multilabel_gemini(img: Image.Image) -> List[dict]:
    """Nhận diện đa nhãn kèm tọa độ khung bao bằng Gemini API."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Chưa cấu hình GEMINI_API_KEY")

    img_copy = img.convert("RGB")
    img_copy.thumbnail((1024, 1024))
    buf = io.BytesIO()
    img_copy.save(buf, format="JPEG", quality=85)

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=[
            types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg"),
            PROMPT_MULTILABEL,
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=MultiLabelResult,
            temperature=0.1,
        ),
    )

    if not response.text:
        raise ValueError("Gemini trả về rỗng")

    data = json.loads(response.text)
    raw_items = data.get("items", [])
    if not raw_items:
        raise ValueError("Không phát hiện được vật thể rác nào từ Gemini")

    cleaned = []
    for item in raw_items:
        conf = round(max(0.0, min(1.0, float(item.get("confidence", 0.85)))), 4)
        cleaned.append(
            {
                "ten_vat_the": item.get("ten_vat_the", item["label"]),
                "label": item["label"],
                "confidence": conf,
                "vi_tri": item.get("vi_tri", ""),
                "box_2d": _normalize_box(item.get("box_2d")),
            }
        )
    return cleaned