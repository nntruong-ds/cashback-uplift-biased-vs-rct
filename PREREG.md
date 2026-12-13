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
| 13/12/2026 (sau Bước 6, trước Bước 8) | **Ghi nhận** sửa dòng 3 (tiêu đề) ở commit `fa8c102`: thêm hash và giờ của commit khoá | Theo đúng luật, mọi thay đổi phải được ghi ở đây | Không: chỉ thêm thông tin, không đổi nội dung mục 1–10 |
| 13/12/2026 (sau Bước 6, trước Bước 8) | **Cập nhật giới hạn gán theo cụm** (dòng 12/12) và **thêm cách báo độ nhạy**. Không đổi so sánh chính, tiêu chí thắng hay khối LOCKED. Chi tiết: 11.1 | Rà soát độc lập sau Bước 6: mức độ cụm ước lượng gián tiếp được, không phải "không đo được" | Cách **diễn giải** mọi CI ở mục 4–5 |
| 13/12/2026 (sau Bước 6, trước Bước 8) | **Chốt cách tính Bước 8**, không đổi estimand. Chi tiết: 11.2 | Mục 3–5 và 7 còn chỗ hiểu nhiều cách; chốt trước khi viết code đánh giá | Bước 8–10 |
| 13/12/2026 (sau Bước 6, trước Bước 8) | **Ghi lại các lựa chọn cách làm** của Bước 4–6 mà mục 8 không nói, kèm hai giới hạn và một phân tích mô tả mới. Chi tiết: 11.3 | Rà soát độc lập; các lựa chọn này đã có trong code từ trước, không dùng label RCT | Bước 6, 8 |
| 13/12/2026 (sau Bước 6, trước Bước 8) | **Bỏ phân tích mô tả "learner học trên RCT bằng cross-fit"** (mục 6, dòng 3; Bước 7). **Gộp** "đường Qini có dải bootstrap" (mục 6, dòng 2) vào đường lợi ích theo ngân sách có dải CI. Chi tiết: 11.4 | Cross-fit theo dòng trên RCT bị rò rỉ khi gán theo cụm; lực thống kê quá thấp. Quyết định **trước** khi chạy Bước 8, chưa ai thấy lợi ích policy của bản cuối | Không ảnh hưởng so sánh chính và H2–H5 (đều dùng learner học trên train) |

### 11.1 Gán theo cụm: mức độ và cách báo (13/12/2026)
- **Mức độ ước lượng gián tiếp.** Nếu gán ngẫu nhiên theo dòng thì SMD giữa hai nhóm RCT của mỗi feature dao động với sai số chuẩn √(1/n₁ + 1/n₀) = 0,0047. Đo được: trung bình z² trên 82 feature không hằng là **5,6** (tính qua trung vị: **3,4**); 11/82 feature có |z| > 3 (`reports/diagnostics.md`). Gán theo dòng thì kỳ vọng z² = 1.
- Feature của cùng một người dùng gần như không đổi, nên con số này gần với số dòng trung bình mỗi cụm, tức là **cận trên** của design effect (deff) cho biến kết quả. Deff của biến kết quả nằm trong khoảng **1 đến khoảng 3,4–5,6**.
- **Một giải thích khác** cho việc feature đoán được `is_treat` là voucher được gán phụ thuộc feature (không ngẫu nhiên). Bằng chứng nghiêng về gán theo cụm: logistic chỉ đạt AUC 0,52, và AUC của LightGBM tụt dần về 0,55 khi buộc lá lớn hơn. Nhưng không loại trừ được. Nếu là gán phụ thuộc feature thì τ̂ trong RCT có thể chệch, không chỉ CI hẹp.
- **Cách báo (bổ sung, tiêu chí ở mục 4 giữ nguyên):**
  - Mọi CI của mục 4–5 được báo thêm ở dạng CI theo dòng nhân √deff, với deff ∈ {2, 4, 6}, quanh cùng ước lượng điểm.
  - Kết quả "thắng" theo mục 4 chỉ được gọi là **"thắng vững"** nếu cận dưới vẫn > 0 ở deff = 4. Nếu không thì phải viết: "thắng theo CI theo dòng, nhưng không vững nếu dòng không độc lập".
  - Holm ở mục 5 tính trên p theo dòng như đã khoá. Thêm một dòng mô tả: p tương ứng ở deff = 4 (z chia √4).

### 11.2 Cách tính Bước 8 (13/12/2026)
1. **Tập S.**
   - S gồm `floor(k·n + 0,5)` dòng RCT có điểm cao nhất, với n là số dòng RCT dùng trong phân tích.
   - Hai dòng cùng điểm được xếp theo khoá `numpy.random.default_rng(42).random(n)`, sinh theo thứ tự dòng của `rct.parquet`.
   - S được chọn **một lần** trên RCT gốc. Điểm số cố định (mô hình không học lại).
2. **Ước lượng điểm.** τ̂(A) là chênh tỷ lệ mua giữa người nhận và người không nhận trong A, đúng như mục 3. Δ tính trên RCT gốc.
3. **Bootstrap.**
   - Dùng `default_rng(42)`, 1.000 lần.
   - Mỗi lần rút có hoàn lại **trong nhóm nhận trước, rồi trong nhóm không nhận**, giữ nguyên cỡ từng nhóm.
   - Mỗi dòng mang theo việc nó thuộc S hay không. τ̂(S)\* tính trên các dòng rút được thuộc S.
   - **Cùng một bộ chỉ số** dùng cho mọi policy, ngân sách, so sánh phụ và phân tích độ nhạy (paired).
   - Nếu một lần rút có nhóm rỗng bên trong S thì bỏ lần đó và báo số lần bị bỏ.
   - CI là phân vị 2,5% và 97,5% của Δ\*.
4. **Thống kê của so sánh phụ.**
   - H2: Δ = 100·k·[τ̂(S_DR) − τ̂(S_P(mua))], k = 0,30.
   - H3–H5: công thức của mục 3, với mô hình và k tương ứng.
5. **p và Holm.**
   - p = 2·min(tỷ lệ Δ\* ≤ 0, tỷ lệ Δ\* ≥ 0), chặn trên ở 1. Nếu p = 0 thì báo "< 0,001" và dùng 0,001 khi tính Holm.
   - Holm từng bước xuống trên H2–H5. Báo p đã hiệu chỉnh (lấy max tích luỹ) và bác bỏ hay không ở α = 0,05.
   - CI 95% của so sánh phụ **không** hiệu chỉnh.
6. **Số khách cần**, khi kết quả là "không phân biệt được" và Δ > 0: n_cần = n·[(1,96 + 0,84)·SE_boot / Δ]², với SE_boot là độ lệch chuẩn của Δ\*. Nếu Δ ≤ 0 thì báo "không ước lượng".
7. **Dòng trùng (mục 6, độ nhạy).**
   - Dòng RCT có 83 feature (float32 sau Bước 1) giống hệt ít nhất một dòng train, so bằng hash như Bước 1.
   - Số đếm phải là 4.388, nếu khác thì dừng.
   - Khi bỏ các dòng này: **chọn lại** S là top k trên phần còn lại (cùng điểm, cùng khoá phá hoà), rồi bootstrap lại với seed 42.
8. **Placebo (mục 7.3, Bước 10).**
   - 200 lần hoán vị `is_treat` trong RCT, `default_rng(42)`. Mỗi lần tính Δ của so sánh chính (S giữ nguyên).
   - **Qua** nếu khoảng phân vị 2,5%–97,5% của 200 giá trị Δ placebo chứa 0.
   - Báo thêm tỷ lệ Δ placebo ≥ Δ quan sát.
9. **Deff (11.1)** chỉ dùng để mô tả và gắn nhãn "vững". Không đổi luật thắng / không phân biệt được / thua.

### 11.3 Lựa chọn cách làm Bước 4–6 đã có trong code (ghi lại 13/12/2026)
Mọi lựa chọn dưới đây được đưa ra **không dùng label RCT**, và không được đối chiếu với siêu tham số của lần thăm dò trước khi khoá (mục 10). Mức cắt 0,05 **giữ nguyên** dù Bước 5 đã cho thấy ATE trên RCT đặt cạnh độ nhạy theo mức cắt.

**Cross-fit và nuisance**
- e cross-fit 5 phần, phân tầng theo `is_treat`. μ₀, μ₁ cross-fit 5 phần, phân tầng theo (`is_treat`, `label`). Hai cách chia khác nhau, nhưng mỗi dòng đều được dự đoán bởi mô hình không học trên chính nó.
- Mức cắt đối xứng [c, 1 − c], với c = 0,05.
- Siêu tham số của e, μ₀, μ₁ cố định (`propensity.lgbm`, `ate.lgbm`), không tune. Chữ "12 cấu hình mỗi mô hình" ở mục 8 áp dụng cho mô hình cuối của từng learner.

**Chọn cấu hình**
- Chấm 20% giữ lại bằng e, μ₀, μ₁ học **một lần** trên 80% phần học, cắt e về [0,05; 0,95]. Pseudo-outcome để học DR-learner được cross-fit 5 phần bên trong 80% đó.
- Cùng một lưới 12 cấu hình cho cả ba mô hình. T-learner dùng cùng cấu hình cho μ₀ và μ₁. Hai cấu hình hoà điểm thì lấy cấu hình đứng trước.
- Lợi ích trên phần giữ lại tính bằng mean(Γ·(π − π̄)).
- Mọi bước dùng seed 42 = `prereg.seed`. Từ 13/12/2026, code dừng nếu hai seed khác nhau.

**Hai giới hạn**
- **Thước chấm ở phần giữ lại thiên về các mô hình giống μ.**
  - Vì e bị cắt, phần dư hiệu chỉnh co lại ở vùng e thấp. Khi xếp hạng bằng chính μ₁ − μ₀ trên train, lợi ích 0,194 gồm +0,455 từ phần plug-in và −0,261 từ phần dư.
  - Vì vậy bảng so ba mô hình trên phần giữ lại (`reports/learners.md` §4) **không** là bằng chứng mô hình nào tốt hơn. Chỉ RCT trả lời câu đó.
- **DR-learner ở vùng e < 0,05 gần như là plug-in**, vì e bị cắt. Theo propensity học trên train, khách RCT nằm ở ba vùng: **25,3%** e < 0,05, **55,5%** trong [0,05; 0,95], **19,2%** e > 0,95.

**Phân tích mô tả mới (ngoài tiền đăng ký, Bước 8):** Δ của so sánh chính tính riêng trong ba vùng e_train(x) của RCT: < 0,05, 0,05–0,95, > 0,95. Cách chọn S giữ nguyên trên toàn RCT. Chỉ báo CI, không kiểm định.

### 11.4 Bỏ Bước 7, gộp đường Qini (13/12/2026)

**Bước 7 (learner học trên RCT bằng cross-fit) bị bỏ, vì ba lý do:**
1. **Rò rỉ.**
   - Mục 11.1 cho thấy nhiều khả năng một người dùng có nhiều dòng gần giống nhau và cùng nhóm.
   - Khi chia cross-fit theo dòng, dòng của cùng một người rơi vào cả phần học lẫn phần chấm. Mô hình "nhớ" được người đó, kể cả việc họ có mua hay không.
   - Hệ quả là tập S bị dồn những người nhận voucher và đã mua, nên lợi ích đo được bị thổi phồng.
   - Muốn chia theo người dùng thì phải có mã người dùng. Dữ liệu không có, và Bước 4 đã thử dựng lại nhưng không được.
2. **Chỉ một chiều kết quả đọc được.** Learner học trên RCT mà thắng thì không tách được thắng thật với rò rỉ. Chỉ kết quả thua mới có nghĩa.
3. **Lực thống kê quá thấp.** Mỗi nửa RCT khoảng 90 nghìn dòng. Lần thăm dò trước khi khoá cho CI khoảng ±0,18–0,20 đ% và thứ hạng learner đảo qua các lần chia (mục 10).

**Thay thế:**
- Câu hỏi "kết quả kém là do dữ liệu train thiên lệch, hay do hiệu ứng ít khác biệt giữa khách" được trả lời một phần bằng GATES ở Bước 8 (mục 6, dòng 2, giữ nguyên).
- Phần thiết kế đợt thử tiếp theo (Bước 9) sẽ đề xuất random **theo khách hàng**, để dữ liệu thử nghiệm sau này dùng được cho việc học.

**Đường Qini:** thông tin giữ nguyên, chỉ đổi cách trình bày. Bước 8 vẽ "lợi ích so với chọn ngẫu nhiên theo ngân sách" (5%–100%), có dải CI 95% từ **cùng** 1.000 lần bootstrap ở 11.2, và có thêm dải ở deff = 4. Đường này là đường Qini đã đổi sang đơn vị "chuyển đổi tăng thêm trên 100 khách". Không vẽ thêm một đường Qini riêng.

### 11.5 Sau Bước 8: bổ sung báo cáo, sửa cách diễn giải, khoá chặt hơn (13/12/2026)
Mục này được viết **sau** khi đã thấy kết quả Bước 8, trong một lần rà soát lại toàn dự án. **Không đổi** estimand, so sánh, tiêu chí thắng hay bất kỳ con số nào đã báo cho so sánh chính và H2–H5. Chạy lại cho ra đúng các số cũ; `budget_curve.png` và `gates.png` giống hệt từng byte.

**1. Bổ sung phần báo cáo còn thiếu so với 11.1–11.2**
- CI của H2–H5 ở deff 2, 4, 6. Bản đầu chỉ có deff 4.
- Số lần bootstrap bị bỏ ở phần độ nhạy bỏ dòng trùng. Kết quả: 0.
- Thông báo "không ước lượng" khi kết quả không phân biệt được và Δ ≤ 0.
- Câu nhãn viết đúng chữ của 11.1.
- Thêm một dòng mô tả: tỷ số τ̂(S) / τ̂(toàn RCT) kèm CI (cùng các lần rút).

**2. Lựa chọn trong code mà 11.2 chưa chốt (ghi lại cho đủ)**
- CI theo deff được nới riêng từng phía quanh ước lượng điểm.
- p ở deff 4 suy từ z của p bootstrap, dùng sàn 0,001.
- GATES báo cho DR-learner và P(mua), kèm lift tương đối (không có CI).
- Vùng e:
  - propensity học trên toàn train;
  - Δ_vùng nhân với k_vùng;
  - thêm cột *uplift trong S − ngoài S, cùng vùng* (mới, ngoài tiền đăng ký).
- Các tập của đường ngân sách không tham gia luật bỏ lần rút.
- z = 2,8016.

**3. Sửa cách diễn giải (không đổi số)**
- **Deff.** 11.1 gọi khoảng 3,4–5,6 là "cận trên" của deff cho biến kết quả. Đúng hơn, đó là một **chỉ báo**, vì ba lý do:
  - nó chỉ là cận trên nếu tương quan của biến kết quả trong cụm không lớn hơn của feature;
  - z² có thể bị thổi lên nếu voucher được gán phụ thuộc feature;
  - 82 feature tương quan với nhau nên ước lượng nhiễu.

  "5,6 lần" là gấp 5,6 lần về phương sai, tức khoảng 2,4 lần về sai số chuẩn.
- **H2.** "Không bác bỏ" nghĩa là **không phân biệt được**, không phải tương đương. RCT này không đủ lực để thấy chênh lệch dưới khoảng 0,13 / 100 khách.
- **Placebo (mục 7.3).** Placebo chỉ kiểm **cách tính τ̂**. Nó không phát hiện được điểm số rò rỉ thông tin, vì khi S cố định thì Δ placebo luôn quanh 0. Có test minh hoạ giới hạn này.
- **Thời điểm chọn thiết kế.** So sánh chính và k = 30% được chọn sau khi đã xem số thăm dò trên **cùng** RCT (mục 10). Vì vậy lần chạy cuối là kiểm lại một quy trình đã cố định trên cùng dữ liệu, **không phải xác nhận mù**.
- **Thời điểm của 11.1–11.4.** Các mục này được viết **sau** khi đã thấy ATE của RCT (Bước 5), và **trước** đánh giá policy (Bước 8).

**4. Bước 9–11 (mô tả, làm sau khi đã có kết quả)**
- Mục tiêu Δ, kịch bản tiền (m = 100.000 đ, c = 10.000 đ), lưới m × c và "ngân sách lãi nhất" đều là lựa chọn **sau khi** thấy kết quả.
- Cỡ mẫu cho câu hỏi "P(mua) có hơn ngẫu nhiên" phải dùng SE của chính so sánh đó (0,0548). Bản đầu dùng nhầm SE của DR-learner (0,047), nên ghi khoảng 200 nghìn khách thay vì khoảng 260 nghìn (50/50). Thêm kịch bản Δ thận trọng 0,08: khoảng 670 nghìn.

**5. Khoá chặt hơn**
- `check_frozen` kiểm mục 11 hiện tại phải **bắt đầu** bằng đúng mục 11 của commit `9f11b1f`, tức chỉ được ghi thêm ở cuối. Mục này (11.5) được ghi thêm ở cuối vì lý do đó.
- `locked_config` kiểm hai số mà 11.2 chốt bằng chữ: `placebo.n_perm` = 200 và `evaluate.expected_duplicates` = 4.388.
- Khi bản clone không có đủ lịch sử git, code báo lỗi rõ ràng.

**6. `evaluate.py` được sửa sau khi chạy**
- Chỉ sửa phần báo cáo (mục 1, 2) và cấu trúc code:
  - `arm_rates` và `bootstrap_rates` dùng chung cho Bước 8 và 11;
  - `tie_key` và `load_rct_scores` dùng chung cho mọi bước.
- Lưu thêm Δ\* của từng mô hình so với ngẫu nhiên ở ngân sách chính, cho Bước 9.
- Các con số đã báo không đổi.
