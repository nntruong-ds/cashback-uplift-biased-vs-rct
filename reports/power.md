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
  ⚠️ Đây **chính là** "power quan sát" (tính từ chính Δ vừa đo): nó chỉ là cách viết lại của p-value, không phải bằng chứng kết quả đáng tin. Chỉ dùng để minh hoạ "nếu hiệu ứng thật đúng bằng chừng này" — và vì Δ được báo là do nó vừa đủ có ý nghĩa, hiệu ứng thật nhiều khả năng **nhỏ hơn**.

## 3. Cần bao nhiêu khách cho đợt thử tiếp theo
Suy từ SE đo được **của đúng so sánh sẽ thử**: n_mới = n · (z·SE/Δ)² · [p(1−p) hiện tại / p(1−p) mới] · deff. Các mục tiêu Δ là **giả định chọn sau khi thấy kết quả**: Δ quan sát (lạc quan) và một Δ thận trọng nhỏ hơn.

| Câu hỏi | Δ muốn thấy | SE tham chiếu | 50/50 | 50/50, deff 4 | 85/15 | 85/15, deff 4 | 90/10 |
|---|---:|---:|---:|---:|---:|---:|---:|
| **P(mua)** top 30% có hơn ngẫu nhiên? (câu hỏi đề xuất; Δ = Δ quan sát của P(mua)) | 0.128 | P(mua) vs ngẫu nhiên | 260 nghìn | 1.04 triệu | 509 nghìn | 2.04 triệu | 721 nghìn |
| Như trên, Δ thận trọng = 0.08 (giả định) | 0.080 | P(mua) vs ngẫu nhiên | 667 nghìn | 2.67 triệu | 1.31 triệu | 5.23 triệu | 1.85 triệu |
| DR-learner top 30% có hơn ngẫu nhiên? (Δ = Δ quan sát) | 0.126 | chính | 201 nghìn | 805 nghìn | 395 nghìn | 1.58 triệu | 559 nghìn |
| Uplift có hơn P(mua) 0.05 / 100 khách? | 0.050 | H2 | 1.31 triệu | 5.25 triệu | 2.57 triệu | 10.30 triệu | 3.65 triệu |
| Uplift có hơn P(mua) 0.03 / 100 khách? | 0.030 | H2 | 3.65 triệu | 14.59 triệu | 7.15 triệu | 28.61 triệu | 10.13 triệu |

- Chia 85/15 (giữ 15% làm đối chứng) cần gấp **1.96** lần số khách so với 50/50; 90/10 gấp 2.78 lần.
- "deff 4" = vẫn random theo dòng mà một khách có nhiều dòng tương quan. Random **theo khách** và phân tích **theo khách** thì deff ≈ 1, nhưng n tính bằng số khách, không phải số dòng.

Hình: `reports/figures/sample_size.png`.
