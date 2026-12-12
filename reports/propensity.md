# Propensity trên train (Bước 4)

*File này do `make propensity` sinh ra; đừng sửa tay. Chỉ dùng feature và `is_treat`.*

## 1. Mô hình propensity
- AUC out-of-fold (5 phần): **0.939** (0,5 = chọn khách ngẫu nhiên).
- Phân vị của e: 1% 0.0009 · 25% 0.0118 · trung vị 0.0632 · 75% 0.2849 · 99% 0.9972.

## 1b. Kiểm tra: trong RCT, feature có đoán được ai nhận voucher không?
| Phép thử | Kết quả | Nếu gán ngẫu nhiên theo từng dòng |
|---|---:|---:|
| LightGBM, AUC out-of-fold | **0.686** | ≈ 0,5 |
| Logistic, AUC out-of-fold | 0.522 | ≈ 0,5 |
| LightGBM với is_treat bị xáo trộn | 0.502 | ≈ 0,5 |
| Dòng gần nhất cùng nhóm | **72.6%** | 50.1% |

Quan hệ tuyến tính gần 0, nhưng những dòng **gần giống nhau** thường cùng nhóm. Hai cách giải thích:
- **Gán theo cụm** (vd theo người dùng, mỗi người nhiều dòng): ước lượng vẫn không chệch, nhưng CI bootstrap theo dòng **hẹp quá mức**. Đây là cách giải thích được ủng hộ hơn: tín hiệu nằm ở vùng rất nhỏ (AUC tụt khi buộc lá lớn hơn), không ở quan hệ trơn với feature.
- **Gán phụ thuộc feature** (không ngẫu nhiên): khi đó chênh hai nhóm trong RCT có thể **chệch**. Không loại trừ được hoàn toàn khi không có mã người dùng.

Mức độ và cách báo: PREREG mục 11.1.

## 2. Vùng chồng lấn
| Mức cắt c | Trong [c, 1−c] — toàn bộ | nhóm nhận | nhóm không nhận | e < c | e > 1−c |
|---:|---:|---:|---:|---:|---:|
| 0.01 | 73.0% | 82.6% | 70.3% | 23.1% | 3.8% |
| 0.05 | 47.0% | 65.2% | 41.8% | 45.8% | 7.2% |
| 0.1 | 32.7% | 53.3% | 26.8% | 58.3% | 9.0% |

## 3. Trọng số IPW: ESS và cân bằng sau khi cân
- **cắt (clip):** giữ mọi khách, chặn e về [c, 1 − c] → vẫn là quần thể train đầy đủ.
- **bỏ (trim):** chỉ giữ khách có e trong [c, 1 − c] → quần thể **vùng chồng lấn**.

| Cách | c | Số khách | ESS nhóm nhận | ESS nhóm không nhận | max \|SMD\| sau cân | Số feature \|SMD\| > 0,1 |
|---|---:|---:|---:|---:|---:|---:|
| chưa cân | — | 926,669 | 205,480 | 721,189 | 0.910 | 67 / 83 |
| cắt | 0.01 | 926,669 | 34,918 | 274,218 | 0.280 | 38 / 83 |
| bỏ | 0.01 | 676,789 | 38,309 | 251,642 | 0.061 | 0 / 83 |
| cắt | 0.05 (PREREG) | 926,669 | 72,400 | 496,693 | 0.435 | 55 / 83 |
| bỏ | 0.05 (PREREG) | 435,567 | 64,093 | 201,978 | 0.021 | 0 / 83 |
| cắt | 0.1 | 926,669 | 102,405 | 575,367 | 0.539 | 59 / 83 |
| bỏ | 0.1 | 303,034 | 71,578 | 146,172 | 0.026 | 0 / 83 |

## 4. Hiệu chỉnh (calibration): e trung bình so với tỷ lệ nhận thực tế
| Nhóm e | Số khách | e trung bình | Tỷ lệ nhận thực tế |
|---:|---:|---:|---:|
| 1 | 92,668 | 0.0016 | 0.0005 |
| 2 | 92,666 | 0.0047 | 0.0021 |
| 3 | 92,667 | 0.0121 | 0.0088 |
| 4 | 92,667 | 0.0260 | 0.0238 |
| 5 | 92,667 | 0.0481 | 0.0475 |
| 6 | 92,666 | 0.0843 | 0.0874 |
| 7 | 92,667 | 0.1502 | 0.1515 |
| 8 | 92,667 | 0.2938 | 0.2901 |
| 9 | 92,667 | 0.6318 | 0.6309 |
| 10 | 92,667 | 0.9644 | 0.9746 |

Hình: `reports/figures/propensity.png`. e out-of-fold lưu ở `data/interim/propensity_train.parquet`.
