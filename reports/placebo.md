# Placebo (Bước 10)

*File này do `make placebo` sinh ra; đừng sửa tay. Làm đúng PREREG mục 7.3 và 11.2 (điểm 8).*

## 1. Kiểm tra đã khoá
Placebo này kiểm **cách tính τ̂**: khi voucher vô nghĩa, thống kê phải về 0. Nó **không** phát hiện được điểm số rò rỉ thông tin (S cố định thì Δ placebo luôn quanh 0); chống rò rỉ là việc của thiết kế (Bước 6 không đọc label RCT, có test).

- Hoán vị `is_treat` trong RCT 200 lần (seed 42), giữ nguyên S = top 30% theo DR-learner.
- Δ placebo: trung bình 0.000, khoảng 2,5%–97,5% [-0.095; 0.098] → **QUA** (khoảng phải chứa 0).
- Tỷ lệ Δ placebo ≥ Δ thật (0.126): **0.010** (2/200). Mô tả, không phải kiểm định đã khoá; cũng giả định các dòng độc lập.

## 2. Mô tả thêm
- Độ lệch chuẩn của Δ placebo: 0.047; SE bootstrap của Bước 8: 0.047 (tỷ số 0.99). Hai cách đo độ dao động **cùng giả định các dòng độc lập**, nên khớp nhau không chứng minh được dòng độc lập (PREREG 11.1).

**Tỷ lệ người nhận voucher trong S** (điểm số chỉ dựa trên feature, nên trong RCT sạch phải ≈ toàn RCT; chỉ bắt được rò rỉ mạnh):

| Mô hình | Ngân sách | Số khách trong S | Tỷ lệ nhận trong S | Toàn RCT | z |
|---|---:|---:|---:|---:|---:|
| DR-learner | 10% | 18,167 | 51.62% | 52.12% | -1.41 |
| DR-learner | 30% | 54,501 | 51.98% | 52.12% | -0.79 |
| DR-learner | 50% | 90,835 | 52.11% | 52.12% | -0.06 |
| T-learner | 10% | 18,167 | 51.57% | 52.12% | -1.57 |
| T-learner | 30% | 54,501 | 51.98% | 52.12% | -0.77 |
| T-learner | 50% | 90,835 | 52.00% | 52.12% | -0.99 |
| P(mua) | 10% | 18,167 | 51.86% | 52.12% | -0.74 |
| P(mua) | 30% | 54,501 | 52.43% | 52.12% | +1.72 |
| P(mua) | 50% | 90,835 | 52.21% | 52.12% | +0.79 |

Hình: `reports/figures/placebo.png`.
