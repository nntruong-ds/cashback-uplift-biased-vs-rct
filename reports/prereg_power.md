# Lực thống kê dự kiến — tính TRƯỚC khi đánh giá

*File này do `make prereg` sinh ra; đừng sửa tay.*

- Quần thể RCT: n = 181,669; tỷ lệ nhận voucher p = 0.521.
- Tỷ lệ mua nền (nhóm **không** nhận, số tác giả công bố): q = 0.0333.
- α = 0.05 (hai phía), power = 80%.

## MDE của chênh tỷ lệ mua toàn RCT (ATE)
**0.236 đ%** — tác động trung bình nhỏ hơn mức này thì RCT khó phát hiện.

## MDE của so sánh chính: policy top-k so với chọn ngẫu nhiên k (đ% trên toàn khách)
Cột = giả định nhóm được chọn có tỷ lệ mua nền gấp bao nhiêu lần trung bình. Mô hình càng dồn khách hay mua lên đầu, phương sai càng lớn, MDE càng lớn. "—" = kịch bản không thể (phần còn lại sẽ có tỷ lệ âm).

| Ngân sách | top gấp 1× nền | top gấp 1.5× nền | top gấp 2× nền | top gấp 2.5× nền |
|---|---:|---:|---:|---:|
| 30% (chính) | 0.108 | 0.122 | 0.134 | 0.144 |
| 10% | 0.071 | 0.084 | 0.096 | 0.105 |
| 50% | 0.118 | 0.117 | 0.116 | — |

Đây là xấp xỉ để lập kế hoạch (bỏ qua chính hiệu ứng voucher). Bước 9 sẽ so với độ rộng CI bootstrap thật.

**Giả định các dòng độc lập.** Nếu voucher được gán theo cụm (PREREG mục 11.1) thì MDE thật lớn hơn √deff lần: gấp 1,41 lần ở deff = 2, gấp 2 lần ở deff = 4.
