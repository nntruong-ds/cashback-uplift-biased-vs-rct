# Ba mô hình chấm điểm khách (Bước 6)

*File này do `make learners` sinh ra; đừng sửa tay. Mọi số ở đây tính trên **train**; RCT chỉ được chấm điểm (không đọc label).*

- Phần học 741,335 dòng · phần giữ lại 185,334 dòng (20%, phân tầng is_treat × label, seed 42).
- Lưới: 12 cấu hình mỗi mô hình (PREREG cho phép tối đa 12); cố định {'learning_rate': 0.05, 'colsample_bytree': 0.8}.
- Chấm uplift: lợi ích AIPW của top 30% so với 30% ngẫu nhiên, trên 100 khách phần giữ lại; e cắt [0.05, 0.95]. **Thiên lệch** như mọi ước lượng trên train (Bước 5) — chỉ dùng để xếp hạng cấu hình.

## 1. DR-learner (so sánh chính)
| # | num_leaves | min_child_samples | n_estimators | gain | se |
|---:|---:|---:|---:|---:|---:|
| 1 | 15 | 200 | 100 | 0.197 | 0.044 |
| 2 | 15 | 200 | 300 | 0.186 | 0.043 |
| 3 ✅ | 15 | 200 | 600 | 0.212 | 0.044 |
| 4 | 15 | 2000 | 100 | 0.192 | 0.044 |
| 5 | 15 | 2000 | 300 | 0.174 | 0.045 |
| 6 | 15 | 2000 | 600 | 0.171 | 0.044 |
| 7 | 63 | 200 | 100 | 0.116 | 0.044 |
| 8 | 63 | 200 | 300 | 0.143 | 0.044 |
| 9 | 63 | 200 | 600 | 0.110 | 0.043 |
| 10 | 63 | 2000 | 100 | 0.136 | 0.043 |
| 11 | 63 | 2000 | 300 | 0.077 | 0.043 |
| 12 | 63 | 2000 | 600 | 0.094 | 0.043 |

## 2. T-learner
| # | num_leaves | min_child_samples | n_estimators | gain | se |
|---:|---:|---:|---:|---:|---:|
| 1 | 15 | 200 | 100 | 0.170 | 0.044 |
| 2 | 15 | 200 | 300 | 0.183 | 0.043 |
| 3 ✅ | 15 | 200 | 600 | 0.206 | 0.044 |
| 4 | 15 | 2000 | 100 | 0.150 | 0.043 |
| 5 | 15 | 2000 | 300 | 0.127 | 0.042 |
| 6 | 15 | 2000 | 600 | 0.135 | 0.043 |
| 7 | 63 | 200 | 100 | 0.205 | 0.044 |
| 8 | 63 | 200 | 300 | 0.160 | 0.043 |
| 9 | 63 | 200 | 600 | 0.144 | 0.044 |
| 10 | 63 | 2000 | 100 | 0.111 | 0.045 |
| 11 | 63 | 2000 | 300 | 0.112 | 0.043 |
| 12 | 63 | 2000 | 600 | 0.123 | 0.045 |

## 3. P(mua) — chọn theo log loss; cột lợi ích chỉ để tham khảo
| # | num_leaves | min_child_samples | n_estimators | logloss | gain |
|---:|---:|---:|---:|---:|---:|
| 1 | 15 | 200 | 100 | 0.08229 | 0.172 |
| 2 | 15 | 200 | 300 | 0.08204 | 0.150 |
| 3 | 15 | 200 | 600 | 0.08203 | 0.142 |
| 4 | 15 | 2000 | 100 | 0.08233 | 0.171 |
| 5 | 15 | 2000 | 300 | 0.08202 | 0.155 |
| 6 | 15 | 2000 | 600 | 0.08198 | 0.148 |
| 7 ✅ | 63 | 200 | 100 | 0.08191 | 0.184 |
| 8 | 63 | 200 | 300 | 0.08195 | 0.152 |
| 9 | 63 | 200 | 600 | 0.08220 | 0.176 |
| 10 | 63 | 2000 | 100 | 0.08197 | 0.158 |
| 11 | 63 | 2000 | 300 | 0.08210 | 0.130 |
| 12 | 63 | 2000 | 600 | 0.08245 | 0.143 |

## 4. Cấu hình được chọn, so trên cùng phần giữ lại
**Không dùng bảng này để kết luận mô hình nào tốt hơn.** (1) Số của DR và T là max trong 12 cấu hình trên chính phần giữ lại này nên lạc quan (winner's curse); P(mua) chọn theo log loss nên không. (2) Γ dùng μ học trên cùng phần học và e bị cắt, nên thước chấm thiên về mô hình giống μ (PREREG mục 11.3). Chỉ RCT (Bước 8) trả lời câu hỏi này.

| Mô hình | Cấu hình | Lợi ích top 30% / 100 khách | SE |
|---|---:|---:|---:|
| DR-learner | #3 | 0.212 | 0.044 |
| T-learner | #3 | 0.206 | 0.044 |
| P(mua) | #7 | 0.184 | 0.050 |

## 5. Trên feature RCT (không có label): ba mô hình chọn ai?
| Cặp | Tương quan hạng (Spearman) | Tỷ lệ chung trong top 30% |
|---|---:|---:|
| DR-learner – P(mua) | 0.355 | 61.1% |
| DR-learner – T-learner | 0.436 | 62.8% |
| T-learner – P(mua) | 0.306 | 59.3% |

Hai mô hình chọn ngẫu nhiên độc lập thì tỷ lệ chung ≈ 30%; giống hệt nhau thì 100%.

## 6. Feature quan trọng nhất (gain, mô hình cuối)
| Hạng | DR-learner | P(mua) |
|---:|---|---|
| 1 | f31 (4%) | f2 (29%) |
| 2 | f35 (4%) | f1 (10%) |
| 3 | f22 (4%) | f27 (8%) |
| 4 | f29 (4%) | f30 (7%) |
| 5 | f23 (3%) | f28 (6%) |
| 6 | f10 (3%) | f82 (5%) |
| 7 | f1 (3%) | f26 (4%) |
| 8 | f5 (3%) | f79 (4%) |

Hình: `reports/figures/learners_holdout.png`. Điểm RCT: `data/interim/scores_rct.parquet` (Bước 8 đọc).
