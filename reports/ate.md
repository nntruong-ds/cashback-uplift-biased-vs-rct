# ATE: train thiên lệch so với RCT (Bước 5)

*File này do `make ate` sinh ra; đừng sửa tay. Phân tích **mô tả** (PREREG mục 6), không kiểm định.*

Đơn vị: điểm phần trăm (đ%). Y(1), Y(0): tỷ lệ mua ước lượng nếu **mọi** khách trong quần thể nhận / không nhận voucher. Lift tương đối = ATE / Y(0).

## 1. Bảng chính
| Quần thể | Cách ước lượng | Y(1) | Y(0) | ATE | 95% CI | Lift tương đối | Ghi chú |
|---|---|---:|---:|---:|---:|---:|---|
| **RCT** (đáp án) | chênh hai nhóm | 3.70 | 3.33 | **0.37** | [0.20; 0.54] | +11% | n = 181,669; CI theo dòng |
| train, cắt e 0.05 | ngây thơ | 5.66 | 0.94 | **4.72** | [4.62; 4.82] | +500% | n = 926,669 |
| train, cắt e 0.05 | plug-in (μ1 − μ0) | 2.34 | 1.70 | **0.65** | — | +38% | n = 926,669 |
| train, cắt e 0.05 | IPW | 2.99 | 1.27 | **1.72** | [1.62; 1.82] | +136% | n = 926,669 |
| train, cắt e 0.05 | AIPW | 2.28 | 1.75 | **0.53** | [0.46; 0.60] | +30% | n = 926,669 |
| train vùng chồng lấn [0.05; 0.95] | ngây thơ | 3.33 | 1.43 | **1.90** | [1.80; 2.01] | +133% | n = 435,567 |
| train vùng chồng lấn [0.05; 0.95] | plug-in (μ1 − μ0) | 2.38 | 1.69 | **0.69** | — | +41% | n = 435,567 |
| train vùng chồng lấn [0.05; 0.95] | IPW | 2.27 | 1.82 | **0.45** | [0.33; 0.57] | +25% | n = 435,567 |
| train vùng chồng lấn [0.05; 0.95] | AIPW | 2.29 | 1.81 | **0.48** | [0.36; 0.60] | +26% | n = 435,567 |
| train → cân về quần thể RCT | AIPW | 3.96 | 3.12 | **0.84** | [0.72; 0.96] | +27% | ESS 622,683; AUC domain 0.685 |
| train → cân về quần thể RCT | plug-in (μ1 − μ0) | 3.95 | 3.03 | **0.92** | — | +30% |  |

- *cắt*: giữ mọi khách train, chặn e về [c, 1 − c] → mục tiêu là quần thể train (nhưng còn lệch, Bước 4).
- *vùng chồng lấn*: chỉ giữ khách có e trong [c, 1 − c] → mục tiêu là **quần thể khác** (47% train).
- *cân về RCT*: AIPW trên mọi khách train, mỗi dòng nhân trọng số P(rct|x)/(1 − P(rct|x)) (domain classifier cross-fit, cắt [0.01, 0.99]).

## 2. Độ nhạy theo mức cắt e (train)
| Cách | c | Số khách | IPW | AIPW | AIPW 95% CI |
|---|---:|---:|---:|---:|---:|
| cắt | 0.01 | 926,669 | 1.30 | 0.56 | [0.44; 0.68] |
| bỏ | 0.01 | 676,789 | 0.53 | 0.42 | [0.29; 0.54] |
| cắt | 0.05 | 926,669 | 1.72 | 0.53 | [0.46; 0.60] |
| bỏ | 0.05 | 435,567 | 0.45 | 0.48 | [0.36; 0.60] |
| cắt | 0.1 | 926,669 | 2.18 | 0.56 | [0.50; 0.62] |
| bỏ | 0.1 | 303,034 | 0.53 | 0.60 | [0.46; 0.73] |

## 3. CI của RCT nếu các dòng không độc lập
Bước 4 thấy dấu hiệu voucher được gán theo cụm (PREREG mục 11). Khi đó phương sai thật = phương sai theo dòng × design effect (deff), chưa biết deff là bao nhiêu.

| deff | 95% CI của ATE RCT |
|---:|---:|
| 1 (giả định dòng độc lập) | [0.20; 0.54] |
| 2 | [0.13; 0.61] |
| 4 | [0.04; 0.71] |

## 4. Kiểm tra mô hình kết quả μ (out-of-fold)
- Nhóm nhận: μ1 trung bình 5.61 đ% · tỷ lệ mua thật 5.66 đ%.
- Nhóm không nhận: μ0 trung bình 0.93 đ% · tỷ lệ mua thật 0.94 đ%.
- Cân về RCT, Y(0) ước lượng 3.12 đ% · RCT thật 3.33 đ% (phép cân có tái tạo được tỷ lệ nền của RCT không?).

Hình: `reports/figures/ate.png`. μ0, μ1 out-of-fold lưu ở `data/interim/outcome_train.parquet`.
