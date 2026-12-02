# Kết quả đánh giá mô hình

- Mô hình: `smart_recycle_model.onnx`
- Tập test: `D:\tai lieu hoc\DoAn4\smart-recycle-assistant\ai\data\test`, **1293 ảnh**, 8 lớp có ảnh
- **Accuracy: 87.47%**, Macro F1: 0.8464
- Tốc độ suy luận trên CPU (Intel64 Family 6 Model 154 Stepping 3, GenuineIntel), 1 ảnh/lần: trung bình **2.2 ms**, p95 2.4 ms (chưa tính đọc và resize ảnh)

## Độ đo từng lớp

| Lớp | Số ảnh | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| giay | 296 | 0.937 | 0.902 | 0.919 |
| nhua | 133 | 0.766 | 0.789 | 0.778 |
| kim_loai | 119 | 0.735 | 0.908 | 0.812 |
| thuy_tinh | 304 | 0.922 | 0.816 | 0.866 |
| huu_co | 153 | 0.949 | 0.967 | 0.958 |
| pin_nguy_hai | 145 | 0.925 | 0.938 | 0.932 |
| rac_khac | 119 | 0.840 | 0.840 | 0.840 |
| tui_ni_long_xop | 24 | 0.576 | 0.792 | 0.667 |

## Các cặp hay nhầm nhất

- `thuy_tinh` bị đoán thành `nhua`: 23 ảnh
- `thuy_tinh` bị đoán thành `kim_loai`: 16 ảnh
- `nhua` bị đoán thành `thuy_tinh`: 10 ảnh
- `giay` bị đoán thành `rac_khac`: 7 ảnh
- `rac_khac` bị đoán thành `kim_loai`: 6 ảnh
- `nhua` bị đoán thành `kim_loai`: 6 ảnh
- `rac_khac` bị đoán thành `giay`: 5 ảnh
- `nhua` bị đoán thành `rac_khac`: 5 ảnh

![Ma trận nhầm lẫn](confusion_matrix.png)
