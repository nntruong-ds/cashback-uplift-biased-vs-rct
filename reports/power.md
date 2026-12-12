# Lực thống kê nhìn lại và cỡ mẫu cho đợt thử tiếp theo (Bước 9)

*File này do `make power` sinh ra; đừng sửa tay. Không có kiểm định mới: chỉ dùng Δ và SE bootstrap của Bước 8.*

α = 0.05, power = 80% → Δ phải lớn gấp **2.80** lần SE thì mới phát hiện được.

## 1. Công thức lập kế hoạch ở Bước 2 có đúng không?
- Tỷ lệ mua không voucher trong top 30% theo DR-learner: **5.95%**, phần còn lại 2.20% (gấp **1.79×** trung bình 3.33%).
- SE theo công thức Bước 2 với đúng mức tập trung này: **0.046**. SE bootstrap thật: **0.047** (chênh +3%).
- MDE đã dự kiến ở Bước 2: 0.108–0.144. MDE thật = 2.80 × SE bootstrap = **0.133**.

## 2. RCT này phát hiện được chênh lệch nhỏ tới đâu (MDE thật)
| So sánh | Δ quan sát | SE bootstrap | MDE (dòng độc lập) | MDE deff 2 | MDE deff 4 | Δ / MDE |
|---|---:|---:|---:|---:|---:|---:|
| chính: DR-learner vs ngẫu nhiên, 30% | 0.126 | 0.047 | 0.133 | 0.188 | 0.265 | 0.95 |
| H2: DR-learner vs P(mua), 30% | -0.002 | 0.048 | 0.135 | 0.190 | 0.269 | -0.02 |
| H3: T-learner vs ngẫu nhiên, 30% | 0.017 | 0.048 | 0.134 | 0.190 | 0.269 | 0.13 |
| H4: DR-learner vs ngẫu nhiên, 10% | 0.050 | 0.042 | 0.118 | 0.166 | 0.235 | 0.43 |
| H5: DR-learner vs ngẫu nhiên, 50% | 0.097 | 0.043 | 0.122 | 0.172 | 0.243 | 0.80 |

- Nếu Δ thật đúng bằng Δ quan sát của so sánh chính (0.126), một RCT y hệt chỉ có khoảng **76%** cơ hội ra "thắng" (deff 1), và 26% ở deff = 4.
  Đây **không** phải "power quan sát" để biện minh kết quả; nó là con số lập kế hoạch cho lần thử sau.

## 3. Cần bao nhiêu khách cho đợt thử tiếp theo
Suy từ SE đo được: n_mới = n · (z·SE/Δ)² · [p(1−p) hiện tại / p(1−p) mới] · deff. Hai câu hỏi đáng thử, mỗi câu một mục tiêu Δ:

| Câu hỏi | Δ muốn thấy | SE tham chiếu | 50/50 | 50/50, deff 4 | 85/15 | 85/15, deff 4 | 90/10 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Chọn theo mô hình có hơn ngẫu nhiên, **vững cả khi gán theo cụm**? | 0.126 | chính | 201 nghìn | 805 nghìn | 395 nghìn | 1.58 triệu | 559 nghìn |
| Uplift có hơn P(mua) 0.05 / 100 khách? | 0.050 | H2 | 1.31 triệu | 5.25 triệu | 2.57 triệu | 10.30 triệu | 3.65 triệu |
| Uplift có hơn P(mua) 0.03 / 100 khách? | 0.030 | H2 | 3.65 triệu | 14.59 triệu | 7.15 triệu | 28.61 triệu | 10.13 triệu |

- Chia 85/15 (giữ 15% làm đối chứng) cần gấp **1.96** lần số khách so với 50/50; 90/10 gấp 2.78 lần.
- "deff 4" = vẫn random theo dòng mà một khách có nhiều dòng tương quan. Random **theo khách** và phân tích **theo khách** thì deff ≈ 1, nhưng n tính bằng số khách, không phải số dòng.

Hình: `reports/figures/sample_size.png`.
