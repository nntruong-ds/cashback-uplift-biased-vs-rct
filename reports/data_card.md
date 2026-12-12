# Data card — Lazada voucher (DESCN, KDD 2022)

*File này do `make data` sinh ra; đừng sửa tay.*

## Nguồn
- Bài báo: Zhong et al., *DESCN: Deep Entire Space Cross Networks for Individual Treatment Effect Estimation*, KDD 2022 (arXiv:2207.09920).
- Bản gốc: README trong `kailiang-zhong/DESCN/data/Lazada_dataset` (Google Drive / Dropbox).
- Bản tải trong dự án: `https://github.com/maks-sh/scikit-uplift-data/releases/download/lazada-v1/lzd_data_public.zip` (bản sao do scikit-uplift phát hành).
- Kiểm tra: zip khớp sha256 của scikit-uplift **và** md5 tác giả công bố; 2 file CSV khớp md5 tác giả.
- Giấy phép: file `LICENSE` trong zip (văn bản BSD-2). Dữ liệu **không** được commit vào repo; ai muốn chạy lại thì dùng `make download`.

## Hai tập dữ liệu
- **train**: voucher được gán **có chủ đích** (thiên lệch) — giống chiến dịch do RM/luật chọn khách.
- **rct**: voucher được gán **ngẫu nhiên** — thử nghiệm có đối chứng. Chỉ dùng để **đánh giá**.

## Kiểm kê
| Tập | File | Số dòng | Số cột | Nhận voucher | Tỷ lệ nhận | Không nhận | Mua (nhận) | Mua (không nhận) | Ô trống |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| train | full_trainset.csv | 926,669 | 86 | 205,480 | 22.2% | 721,189 | 11,638 | 6,810 | 0 |
| rct | full_testset.csv | 181,669 | 86 | 94,682 | 52.1% | 86,987 | 3,503 | 2,893 | 0 |

- Dòng RCT có 83 feature giống hệt một dòng train: **4,388** (so bằng hash; `data_id` hai tập đặt tên khác nhau).
- Mọi số đếm khớp bảng tác giả công bố: **có**.

## Cột
- `data_id`: mã dòng · `label`: 1 = mua · `is_treat`: 1 = nhận voucher · `f0…f82`: 83 đặc trưng **ẩn danh** (không biết ý nghĩa; `f1`, `f2` nhận giá trị nguyên 0–365).

## Giới hạn cần nhớ
- Bối cảnh là voucher thương mại điện tử Lazada; "hoàn tiền ngân hàng" chỉ là phép tương tự.
- Đặc trưng ẩn danh → không giải thích được *vì sao* một khách phản ứng với voucher.
- Không có số tiền mua → lợi nhuận ở Bước 11 dựa trên giả định.
