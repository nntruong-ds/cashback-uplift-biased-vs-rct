# Chẩn đoán dữ liệu (Bước 3)

*File này do `make diagnose` sinh ra; đừng sửa tay. Chỉ mô tả — không thuộc so sánh tiền đăng ký.*

## 1. Tỷ lệ nhận voucher
| Tập | Nhận / tổng | Tỷ lệ | CI 95% |
|---|---:|---:|---|
| train | 205,480 / 926,669 | 22.17% | [22.09%; 22.26%] |
| rct | 94,682 / 181,669 | 52.12% | [51.89%; 52.35%] |

Tỷ lệ thiết kế của RCT không được công bố → **không kiểm SRM** (PREREG mục 7).

## 2. Cân bằng feature (SMD, ngưỡng 0.1)
| So sánh | max \|SMD\| | Số feature \|SMD\| > 0.1 |
|---|---:|---:|
| RCT: nhận vs không nhận | 0.052 | 0 / 83 |
| train: nhận vs không nhận | 0.910 | 67 / 83 |
| train vs RCT (toàn bộ) | 0.316 | 55 / 83 |
| train (không nhận) vs RCT | 0.523 | 62 / 83 |

- Kiểm tra PREREG mục 7.1 (cân bằng trong RCT, max |SMD| < 0.1): **QUA**.
- Nhưng với n lớn, ngưỡng 0.1 rất lỏng. Nếu gán ngẫu nhiên theo dòng, SMD trong RCT chỉ dao động với sai số chuẩn 0.0047. Đo được: z² trung bình **5.6** (qua trung vị 3.4; gán theo dòng thì ≈ 1), 11/82 feature có |z| > 3 → dấu hiệu các dòng **không độc lập** (Bước 4; PREREG mục 11.1).
- Chi tiết từng feature: `reports/smd.csv`; hình: `reports/figures/smd.png`.

## 3. Domain classifier: phân biệt train với RCT chỉ từ feature
- Toàn bộ train vs RCT — AUC out-of-fold: **0.685** (0,5 = không phân biệt được).
- Khách không nhận của train vs RCT — AUC: **0.774** (dùng làm trọng số ở mục 4a).
- Feature đóng góp nhiều nhất (tỷ trọng gain): `f2` 22%, `f1` 7%, `f82` 4%, `f79` 4%, `f10` 4%.

## 4. Tỷ lệ mua nền (nhóm KHÔNG nhận voucher)
| Cách tính | Tỷ lệ |
|---|---:|
| train, thực tế | 0.94% |
| RCT, thực tế | 3.33% |
| (a) train cân lại theo feature của RCT | 2.32% |
| (b) mô hình học trên train, dự đoán cho RCT | 2.95% |

- (a): ESS của trọng số = **25,627** / 721,189 dòng (3.6%); trọng số lớn nhất gấp 452 lần trung bình; 0.01% dòng có P(rct|x) bị cắt. ESS nhỏ → con số này dao động mạnh.
- (b): kiểm tra mô hình — trung bình dự đoán trên chính train = 0.95% (thực tế 0.94%).
- Nếu (a) và (b) gần 3,33% → chênh nền chủ yếu do **khác feature**. Nếu còn xa → phần còn lại do thứ feature không thấy (thời điểm, chiến dịch, cách thu thập).
