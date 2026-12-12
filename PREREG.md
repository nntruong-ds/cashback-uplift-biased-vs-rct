# Tiền đăng ký (pre-registration) — đánh giá policy hoàn tiền trên RCT

**Khoá ngày 12/12/2026** — commit `0367556` (2026-12-12 14:47:35 +0700). Mốc thời gian chính thức là **commit git đầu tiên chứa file này**. Commit đó phải có trước mọi lần chạy đánh giá trên RCT (Bước 5 trở đi).

Sau khi khoá, **không sửa** các mục 1–9 và khối LOCKED. Mọi thay đổi chỉ được **ghi thêm** vào mục 11 (Nhật ký thay đổi), kèm ngày và lý do, và kết quả liên quan phải gắn nhãn *"ngoài tiền đăng ký"*.

---

## 1. Câu hỏi
Với ngân sách hoàn tiền đủ cho **30%** khách, chọn khách bằng mô hình uplift (DR-learner) học từ **dữ liệu chiến dịch thiên lệch** có tạo thêm chuyển đổi so với chọn ngẫu nhiên không? Câu trả lời được đo trên một **thử nghiệm ngẫu nhiên** chưa từng dùng để học hay chọn mô hình.

## 2. Dữ liệu và vai trò
| Tập | Số dòng | Gán voucher | Vai trò |
|---|---:|---|---|
| `train` | 926.669 | có chủ đích (thiên lệch) | học mô hình; chọn siêu tham số trên phần giữ lại 20% của chính nó |
| `rct` | 181.669 | ngẫu nhiên | **chỉ đánh giá**; bản cuối chạy **một lần** |

Nguồn, checksum và giới hạn của dữ liệu: `reports/data_card.md`.

## 3. Estimand chính
Gọi `S` là tập 30% khách RCT có điểm mô hình cao nhất. Điểm được tính bằng mô hình học **chỉ trên train**. Hai khách cùng điểm được xếp theo một khoá ngẫu nhiên sinh từ seed 42.

Với một tập khách `A` bất kỳ:
- τ̂(A) = (tỷ lệ mua của khách **nhận** voucher trong A) − (tỷ lệ mua của khách **không nhận** trong A).

Lợi ích của policy, tính trên toàn khách:
- V(top-k) = k · τ̂(S)
- V(ngẫu nhiên k) = k · τ̂(toàn RCT)

**Thống kê chính:**
> Δ = 100 · k · [τ̂(S) − τ̂(toàn RCT)], với k = 0,30

Đọc là *"số chuyển đổi tăng thêm trên 100 khách khi hoàn tiền cho top 30% theo mô hình thay vì 30% ngẫu nhiên"*. Δ cũng chính là số điểm phần trăm (đ%) trên toàn khách.

## 4. So sánh chính và tiêu chí thắng
- **Một** so sánh chính: DR-learner (học trên train) so với chọn ngẫu nhiên, k = 30%.
- Khoảng tin cậy 95%: **bootstrap paired 1.000 lần** trên RCT. Mỗi lần lấy mẫu có hoàn lại **trong từng nhóm** (nhận / không nhận) để giữ nguyên số khách mỗi nhóm. Lấy CI phân vị 2,5%–97,5%. Mọi policy dùng **chung** các lần lấy mẫu (vì thế gọi là paired).
- **Thắng:** cận dưới CI > 0.
- **Không phân biệt được:** CI chứa 0. Khi đó báo cả độ rộng CI và số khách cần để phát hiện Δ quan sát được (Bước 9).
- **Thua:** cận trên CI < 0.

## 5. So sánh phụ (điều chỉnh Holm, α = 0,05)
| # | Policy | So với | Ngân sách |
|---|---|---|---|
| H2 | DR-learner | mô hình P(mua) | 30% |
| H3 | T-learner | chọn ngẫu nhiên | 30% |
| H4 | DR-learner | chọn ngẫu nhiên | 10% |
| H5 | DR-learner | chọn ngẫu nhiên | 50% |

p-value hai phía lấy từ bootstrap: p = 2 · min(tỷ lệ Δ* ≤ 0, tỷ lệ Δ* ≥ 0), chặn trên ở 1. Áp Holm cho cả bốn giả thuyết H2–H5.

## 6. Chỉ mô tả, không kiểm định
- ATE: chênh ngây thơ / IPW / AIPW trên train, đặt cạnh ATE của RCT (Bước 5).
- Đường Qini có dải bootstrap; GATES theo ngũ phân vị điểm (Bước 8).
- Learner học trên RCT bằng cross-fit (Bước 7, phần phụ).
- Lưới chi phí hoàn tiền × biên lợi nhuận, điểm hoà vốn (Bước 11).
- Độ nhạy: Δ của so sánh chính khi **bỏ** 4.388 dòng RCT có feature giống hệt một dòng train (Bước 8). Kết luận chính vẫn dựa trên toàn bộ RCT.

## 7. Kiểm tra phải qua trước khi tin kết quả
1. **Cân bằng trong RCT:** |SMD| lớn nhất trên 83 feature giữa nhóm nhận và không nhận < 0,10. Nếu không qua: vẫn báo kết quả nhưng ghi rõ "RCT có thể không sạch".
2. **Tỷ lệ nhận 52,1% (không phải 50%)** chưa kiểm SRM được, vì tác giả không công bố tỷ lệ thiết kế. Ghi như một giới hạn; không tự giả định 50/50.
3. **Placebo (Bước 10):** hoán vị ngẫu nhiên `is_treat` trong RCT thì Δ phải về quanh 0.

## 8. Mô hình — luật chọn
- Họ mô hình: **LightGBM** cho mọi thành phần.
- **T-learner:** μ₁ học trên khách nhận, μ₀ học trên khách không nhận; điểm = μ₁ − μ₀.
- **DR-learner:** pseudo-outcome φ = μ₁ − μ₀ + T(Y − μ₁)/e − (1 − T)(Y − μ₀)/(1 − e). Các mô hình μ₀, μ₁ và propensity e học cross-fit 5 phần trên train, e cắt về [0,05; 0,95]. Sau đó một LightGBM hồi quy φ theo feature; điểm là giá trị dự đoán.
- **Mô hình P(mua):** phân loại `label` trên toàn train, **không** dùng `is_treat` làm feature (cách làm kiểu Dự án 1).
- **Chọn siêu tham số:** tối đa 12 cấu hình mỗi mô hình. Chấm trên phần giữ lại 20% của train (chia theo seed 42, phân tầng theo `is_treat` × `label`). Learner uplift dùng lợi ích policy AIPW ở k = 30%; P(mua) dùng log loss. Chọn xong thì học lại trên toàn train.
- **RCT không được dùng** để chọn cấu hình, chọn feature, chọn mức cắt hay chọn ngân sách.

## 9. Lực thống kê dự kiến
Tính bằng `make prereg` → `reports/prereg_power.md`. Phép tính chỉ dùng cỡ mẫu và tỷ lệ mua nền của nhóm không nhận (số tác giả công bố), nên không thấy hiệu quả voucher. Với power 80%, MDE của so sánh chính vào khoảng **0,11–0,15 đ%**, tuỳ mô hình dồn khách hay mua lên đầu nhiều hay ít. Hiệu ứng thật nhỏ hơn mức này thì dễ ra "không phân biệt được", và đó là kết quả hợp lệ.

## 10. Đã biết gì trước khi khoá (trung thực)
- Người hướng dẫn đã chạy **thăm dò** trên RCT trước ngày khoá: ATE của RCT, lợi ích policy của DR-learner / T-learner / P(mua) ở k = 30%, GATES, MDE (các số nằm trong `huong_dan_du_an_2.md`, mục "Kiểm chứng bằng chạy thật"). Thiết kế ở đây (so sánh chính, k = 30%, mức cắt) được chọn **sau** khi đã thấy những số đó.
- Vì vậy dự án **không** nói "khoá mù". Câu đúng là: *"So sánh chính và tiêu chí được khoá trước khi chạy bản cuối; đã có kết quả thăm dò trước đó."*
- Bản cuối được chạy lại toàn bộ bằng code mới của repo này. Nếu khác số thăm dò thì báo số của bản cuối.

### Giới hạn đã biết
- **Train và RCT không cùng quần thể:** tỷ lệ mua nền khác xa nhau và nhiều feature lệch (Bước 3 đo lại). Mọi kết luận chỉ áp dụng cho **quần thể RCT**.
- **2,4% dòng RCT** (4.388) có 83 feature giống hệt một dòng train. Trong từng tập cũng có 1,3–2,5% dòng trùng, nên đây nhiều khả năng là hồ sơ giống nhau phổ biến. Nhãn RCT không có trong train. Bước 8 báo thêm Δ khi **bỏ** các dòng này, như một kiểm tra độ nhạy.
- Feature ẩn danh: không giải thích được *vì sao* khách phản ứng.
- Không có số tiền mua: phần quy ra tiền (Bước 11) dựa trên giả định.
- Bối cảnh voucher Lazada; ngân hàng chỉ là phép tương tự.

## Khối khoá (máy đọc được)
`make prereg` và test kiểm tra `configs/config.yaml` (mục `prereg`) giống hệt khối dưới đây. Bước 8 cũng kiểm lại trước khi chạy.

<!-- LOCKED:BEGIN -->
```yaml
train_population: train
eval_population: rct
primary:
  policy: dr_learner
  baseline: random
  budget: 0.30
  statistic: gain_per_100_vs_random
  alpha: 0.05
  win_rule: ci_lower_gt_0
secondary:
  correction: holm
  alpha: 0.05
  comparisons:
    - [dr_learner, p_buy, 0.30]
    - [t_learner, random, 0.30]
    - [dr_learner, random, 0.10]
    - [dr_learner, random, 0.50]
propensity_clip: [0.05, 0.95]
crossfit_folds: 5
train_holdout: 0.20
max_configs_per_model: 12
bootstrap:
  n: 1000
  stratify: is_treat
  ci: percentile
seed: 42
balance_max_smd: 0.10
planning:
  power: 0.80
  concentration: [1.0, 1.5, 2.0, 2.5]
```
<!-- LOCKED:END -->

## 11. Nhật ký thay đổi sau khi khoá
| Ngày | Thay đổi | Lý do | Ảnh hưởng tới kết quả nào |
|---|---|---|---|
| 12/12/2026 (Bước 4, trước mọi đánh giá) | **Thêm giới hạn**, không đổi so sánh chính, tiêu chí hay khối LOCKED | Trong RCT, LightGBM đoán được `is_treat` từ feature (AUC out-of-fold 0,686; logistic 0,522; xáo trộn nhãn 0,502), và dòng gần nhất cùng nhóm 72,6% (ngẫu nhiên 50,1%). Trung bình hai nhóm vẫn cân bằng (Bước 3). Nhiều khả năng voucher được gán theo đơn vị lớn hơn dòng (vd người dùng có nhiều dòng). Không có mã người dùng nên không dựng lại được đơn vị đó (thử k-means: không bắt được). | CI bootstrap theo dòng của **mọi** so sánh (mục 4–5) có thể hẹp hơn thực tế; mức độ không đo được. Kết luận "thắng" có cận dưới CI sát 0 phải được nói kèm giới hạn này. |
