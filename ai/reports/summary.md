# Kết quả đánh giá mô hình

- Mô hình: `smart_recycle_model.onnx`
- Tập test: `D:\tai lieu hoc\DoAn4\smart-recycle-assistant\ai\data\test`, **1264 ảnh**, 8 lớp có ảnh
- **Accuracy: 92.33%**, Macro F1: 0.9157
- Tốc độ suy luận trên CPU (Intel64 Family 6 Model 154 Stepping 3, GenuineIntel), 1 ảnh/lần: trung bình **1.7 ms**, p95 2.0 ms (chưa tính đọc và resize ảnh)

## Độ đo từng lớp

| Lớp | Số ảnh | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| giay | 290 | 0.974 | 0.910 | 0.941 |
| nhua | 133 | 0.874 | 0.887 | 0.881 |
| kim_loai | 115 | 0.822 | 0.922 | 0.869 |
| thuy_tinh | 304 | 0.951 | 0.901 | 0.926 |
| huu_co | 148 | 0.973 | 0.980 | 0.976 |
| pin_nguy_hai | 141 | 0.939 | 0.979 | 0.958 |
| rac_khac | 110 | 0.846 | 0.900 | 0.872 |
| tui_ni_long_xop | 23 | 0.821 | 1.000 | 0.902 |

## Các cặp hay nhầm nhất

- `thuy_tinh` bị đoán thành `nhua`: 11 ảnh
- `thuy_tinh` bị đoán thành `kim_loai`: 11 ảnh
- `giay` bị đoán thành `rac_khac`: 10 ảnh
- `nhua` bị đoán thành `thuy_tinh`: 7 ảnh
- `giay` bị đoán thành `pin_nguy_hai`: 7 ảnh
- `kim_loai` bị đoán thành `thuy_tinh`: 5 ảnh
- `giay` bị đoán thành `kim_loai`: 5 ảnh
- `rac_khac` bị đoán thành `nhua`: 4 ảnh

![Ma trận nhầm lẫn](confusion_matrix.png)
