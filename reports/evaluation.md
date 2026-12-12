# Đánh giá policy trên RCT (Bước 8) — lần đánh giá duy nhất

*File này do `make evaluate` sinh ra; đừng sửa tay. Làm đúng PREREG mục 3–7 và 11.1–11.4.*

- RCT: 181,669 khách; bootstrap 1000 lần trong từng nhóm, seed 42; số lần bị bỏ vì nhóm rỗng: 0.
- Đơn vị: chuyển đổi tăng thêm trên 100 khách (= điểm % trên toàn khách). ATE toàn RCT τ̂ = 0.37 đ%.
- CI theo dòng giả định các dòng độc lập. PREREG 11.1: deff có thể tới khoảng 3,4–5,6; "thắng vững" = cận dưới vẫn > 0 ở deff = 4.

## 1. So sánh chính (PREREG mục 4)
**DR-learner top 30% so với chọn ngẫu nhiên 30%: Δ = 0.126, CI 95% [0.033; 0.224] → THẮNG (KHÔNG VỮNG ở deff = 4).**

| deff | CI 95% |
|---:|---:|
| 1 (theo dòng) | [0.033; 0.224] |
| 2 | [-0.006; 0.264] |
| 4 | [-0.060; 0.322] |
| 6 | [-0.102; 0.366] |

- SE bootstrap 0.047; p 0.010.

## 2. So sánh phụ (Holm, PREREG mục 5)
| # | So sánh | k | Δ | CI 95% | p | p Holm | Bác bỏ ở α = 0,05 | CI ở deff = 4 | p ở deff = 4 (mô tả) |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| H2 | DR-learner vs P(mua) | 30% | -0.002 | [-0.092; 0.099] | 0.992 | 1.000 | không | [-0.182; 0.200] | 0.996 |
| H3 | T-learner vs ngẫu nhiên | 30% | 0.017 | [-0.073; 0.112] | 0.702 | 1.000 | không | [-0.163; 0.207] | 0.848 |
| H4 | DR-learner vs ngẫu nhiên | 10% | 0.050 | [-0.037; 0.133] | 0.200 | 0.600 | không | [-0.124; 0.215] | 0.522 |
| H5 | DR-learner vs ngẫu nhiên | 50% | 0.097 | [0.010; 0.182] | 0.032 | 0.128 | không | [-0.078; 0.266] | 0.284 |

CI của so sánh phụ không hiệu chỉnh; kết luận dựa trên cột "Bác bỏ".

## 3. Lợi ích theo ngân sách (mô tả; thay đường Qini, PREREG 11.4)
| Ngân sách | DR-learner | T-learner | P(mua) |
|---:|---:|---:|---:|
| 5% | 0.030 [-0.039; 0.099] | 0.054 [-0.019; 0.122] | 0.061 [-0.019; 0.137] |
| 10% | 0.050 [-0.037; 0.133] | 0.042 [-0.040; 0.121] | 0.106 [0.004; 0.193] |
| 20% | 0.144 [0.053; 0.237] | 0.066 [-0.024; 0.161] | 0.130 [0.020; 0.234] |
| 30% | 0.126 [0.033; 0.224] | 0.017 [-0.073; 0.112] | 0.128 [0.019; 0.239] |
| 40% | 0.125 [0.031; 0.214] | 0.023 [-0.064; 0.120] | 0.107 [0.004; 0.207] |
| 50% | 0.097 [0.010; 0.182] | 0.032 [-0.055; 0.116] | 0.104 [0.017; 0.191] |
| 60% | 0.095 [0.016; 0.179] | -0.017 [-0.096; 0.061] | 0.086 [0.012; 0.166] |
| 80% | 0.036 [-0.033; 0.116] | -0.059 [-0.134; 0.017] | 0.024 [-0.020; 0.070] |
| 100% | 0.000 [0.000; 0.000] | 0.000 [0.000; 0.000] | 0.000 [0.000; 0.000] |

Hình: `reports/figures/budget_curve.png`.

## 4. GATES: uplift thật theo nhóm điểm (mô tả, PREREG mục 6)
**Nhóm theo điểm DR-learner** (Q1 = điểm thấp nhất)
| Nhóm | Số khách | Tỷ lệ mua không voucher | Uplift (đ%) | CI 95% | Lift tương đối |
|---|---:|---:|---:|---:|---:|
| Q1 | 36,333 | 4.26% | 0.18 | [-0.27; 0.57] | +4% |
| Q2 | 36,334 | 0.95% | 0.12 | [-0.09; 0.32] | +13% |
| Q3 | 36,334 | 1.42% | 0.16 | [-0.10; 0.43] | +12% |
| Q4 | 36,334 | 2.67% | 0.37 | [0.03; 0.72] | +14% |
| Q5 | 36,334 | 7.30% | 1.09 | [0.56; 1.66] | +15% |

**Nhóm theo điểm P(mua)** (Q1 = điểm thấp nhất)
| Nhóm | Số khách | Tỷ lệ mua không voucher | Uplift (đ%) | CI 95% | Lift tương đối |
|---|---:|---:|---:|---:|---:|
| Q1 | 36,333 | 0.42% | 0.18 | [0.03; 0.32] | +44% |
| Q2 | 36,334 | 0.85% | 0.14 | [-0.06; 0.34] | +17% |
| Q3 | 36,334 | 1.58% | 0.20 | [-0.06; 0.45] | +13% |
| Q4 | 36,334 | 3.38% | 0.28 | [-0.11; 0.65] | +8% |
| Q5 | 36,334 | 10.43% | 1.02 | [0.38; 1.65] | +10% |

Hình: `reports/figures/gates.png`.

## 5. Độ nhạy: bỏ dòng RCT trùng feature với train (PREREG mục 6, 11.2)
- Bỏ 4,388 dòng; chọn lại top 30% trên 177,281 dòng còn lại.
- So sánh chính: Δ = 0.121, CI [0.039; 0.211] → thắng.

## 6. Theo vùng propensity của train (ngoài tiền đăng ký, PREREG 11.3)
S = top 30% theo DR-learner trên toàn RCT. Trong mỗi vùng: Δ_vùng = 100·k_vùng·[τ̂(S ∩ vùng) − τ̂(vùng)], k_vùng = tỷ lệ khách của vùng nằm trong S.

| Vùng e_train(x) | Số khách | Tỷ lệ nằm trong S | Δ_vùng | CI 95% |
|---|---:|---:|---:|---:|
| e < 0.05 | 45,958 | 3.5% | 0.004 | [-0.024; 0.032] |
| 0.05–0.95 | 100,816 | 30.9% | 0.071 | [-0.022; 0.169] |
| e > 0.95 | 34,895 | 62.4% | 0.245 | [-0.048; 0.549] |

Chỉ mô tả, không kiểm định.
