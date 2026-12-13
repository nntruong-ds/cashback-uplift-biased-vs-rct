# Quy ra tiền: hoàn tiền bao nhiêu thì còn lãi (Bước 11)

*File này do `make money` sinh ra; đừng sửa tay. Mô tả (PREREG mục 6), không kiểm định. **Dữ liệu không có giá trị đơn hàng: mọi số tiền là giả định.***

## 0. Mô hình tiền
- Gửi ưu đãi cho tập khách S. **Tiền hoàn trả cho mọi người nhận có mua**, kể cả người đằng nào cũng mua.
- **Lợi nhuận thêm chỉ đến từ giao dịch tăng thêm** (Y1 − Y0).
- Lãi trên 100 khách = 100 · k · [m · (Y1 − Y0) − c · Y1], với m = lợi nhuận một giao dịch, c = tiền hoàn một giao dịch.
- **Hoà vốn khi c / m = (Y1 − Y0) / Y1**: chỉ phụ thuộc tỷ số c/m, không phụ thuộc đơn vị tiền.

## 1. Tiền hoàn tối đa để còn lãi (c/m hoà vốn)
| Ngân sách | chọn ngẫu nhiên | DR-learner | T-learner | P(mua) |
|---:|---:|---:|---:|---:|
| 5% | 10.1% [5.6%; 14.5%] | 6.7% [-3.7%; 15.9%] | 9.6% [-0.4%; 18.3%] | 8.3% [-0.5%; 15.8%] |
| 10% | 10.1% [5.6%; 14.5%] | 8.0% [-0.7%; 15.6%] | 7.2% [-1.3%; 14.4%] | 9.1% [2.1%; 14.9%] |
| 20% | 10.1% [5.6%; 14.5%] | 13.0% [6.8%; 19.1%] | 8.7% [1.8%; 15.1%] | 8.9% [3.4%; 14.0%] |
| 30% | 10.1% [5.6%; 14.5%] | 11.8% [6.1%; 17.6%] | 6.8% [-0.1%; 12.8%] | 8.8% [3.2%; 13.9%] |
| 40% | 10.1% [5.6%; 14.5%] | 12.1% [6.3%; 17.2%] | 8.1% [2.2%; 14.1%] | 8.5% [3.2%; 13.4%] |
| 50% | 10.1% [5.6%; 14.5%] | 11.6% [5.8%; 16.7%] | 9.5% [3.7%; 15.1%] | 9.0% [4.0%; 13.7%] |
| 60% | 10.1% [5.6%; 14.5%] | 12.3% [6.7%; 17.0%] | 8.5% [3.0%; 14.0%] | 9.2% [4.3%; 13.8%] |
| 80% | 10.1% [5.6%; 14.5%] | 11.9% [6.7%; 16.7%] | 9.0% [3.7%; 14.1%] | 9.1% [4.4%; 13.4%] |
| 100% | 10.1% [5.6%; 14.5%] | 10.1% [5.6%; 14.5%] | 10.1% [5.6%; 14.5%] | 10.1% [5.6%; 14.5%] |

Đọc: ở ngân sách 30% theo DR-learner, tiền hoàn mỗi giao dịch phải nhỏ hơn khoảng **11.8%** lợi nhuận của giao dịch đó. Hình: `reports/figures/break_even.png`.

## 2. Lãi trên 1.000 khách ở ngân sách 30% (giả định m, c)
Các mức m, c được chọn **sau khi** đã thấy điểm hoà vốn ở mục 1; cột cuối là cách chọn có lãi cao nhất **theo ước lượng điểm**, chưa tính độ bất định (CI của từng ô rất rộng, xem mục 3).

| m (lợi nhuận / giao dịch) | c (hoàn / giao dịch) | c/m | chọn ngẫu nhiên | DR-learner | T-learner | P(mua) | Cao nhất (ước lượng điểm) |
|---:|---:|---:|---:|---:|---:|---:|---|
| 50.000 đ | 5.000 đ | 10% | 599 đ | 17.995 đ | -30.447 đ | -16.611 đ | DR-learner |
| 50.000 đ | 10.000 đ | 20% | -54.897 đ | -83.089 đ | -125.646 đ | -153.419 đ | không gửi ai |
| 50.000 đ | 20.000 đ | 40% | -165.890 đ | -285.256 đ | -316.045 đ | -427.034 đ | không gửi ai |
| 100.000 đ | 5.000 đ | 5% | 56.694 đ | 137.074 đ | 34.306 đ | 103.585 đ | DR-learner |
| 100.000 đ | 10.000 đ | 10% | 1.198 đ | 35.990 đ | -60.893 đ | -33.223 đ | DR-learner |
| 100.000 đ | 20.000 đ | 20% | -109.795 đ | -166.178 đ | -251.292 đ | -306.838 đ | không gửi ai |
| 200.000 đ | 5.000 đ | 2% | 168.885 đ | 375.231 đ | 163.812 đ | 343.977 đ | DR-learner |
| 200.000 đ | 10.000 đ | 5% | 113.389 đ | 274.147 đ | 68.612 đ | 207.169 đ | DR-learner |
| 200.000 đ | 20.000 đ | 10% | 2.396 đ | 71.980 đ | -121.787 đ | -66.446 đ | DR-learner |

## 3. Kịch bản minh hoạ: m = 100.000 đ, c = 10.000 đ (c/m = 10%), 1.000.000 khách

c/m = 10% được chọn sau khi đã thấy điểm hoà vốn; nó nằm sát điểm hoà vốn của mọi cách chọn (mục 1), nên dấu của lãi đổi theo từng điểm % của c/m. Đây là ví dụ, không phải dự báo.

| Cách chọn khách (ngân sách 30%) | Lãi | CI 95% |
|---|---:|---:|
| chọn ngẫu nhiên | 1.197.978 đ | [-47.680.809 đ; 50.953.280 đ] |
| DR-learner | 35.989.836 đ | [-77.597.889 đ; 158.155.955 đ] |
| T-learner | -60.893.373 đ | [-183.990.082 đ; 54.855.827 đ] |
| P(mua) | -33.222.922 đ | [-181.001.470 đ; 107.232.924 đ] |

**Chênh lệch có cặp (cùng các lần rút bootstrap):**

| So sánh | **Chênh lãi** [CI 95%] | = m × chênh giao dịch tăng thêm [CI] | + c × chênh số người được hoàn có mua [CI] |
|---|---:|---:|---:|
| DR-learner − chọn ngẫu nhiên | 34.791.859 đ [-53.326.469 đ; 127.327.388 đ] | 125.966.740 đ [32.861.066 đ; 223.801.996 đ] | -91.174.881 đ [-97.899.152 đ; -84.316.578 đ] |
| DR-learner − P(mua) | 69.212.758 đ [-17.256.405 đ; 165.760.552 đ] | -2.234.727 đ [-92.149.315 đ; 98.794.428 đ] | 71.447.484 đ [64.447.270 đ; 78.077.184 đ] |
| P(mua) − chọn ngẫu nhiên | -34.420.899 đ [-140.289.142 đ; 69.198.547 đ] | 128.201.466 đ [18.514.649 đ; 239.268.456 đ] | -162.622.365 đ [-170.191.430 đ; -154.505.563 đ] |

Kết luận phải dựa trên cột **Chênh lãi**. Thành phần thứ hai có CI hẹp gần như tất yếu: chọn theo khả năng mua thì tập được chọn có tỷ lệ mua cao hơn, nên phải hoàn tiền cho nhiều người hơn.

**Ngân sách có lãi cao nhất theo ước lượng điểm** (argmax trên chính dữ liệu đánh giá, không có CI → không dùng để chọn ngân sách):

| Cách chọn | Ngân sách | Lãi |
|---|---:|---:|
| chọn ngẫu nhiên | 100% | 3.993.259 đ |
| DR-learner | 60% | 59.105.665 đ |
| T-learner | 100% | 3.993.259 đ |
| P(mua) | 100% | 3.993.259 đ |

## 4. Giả định và giới hạn
- m và c là **giả định**: dữ liệu không có giá trị đơn hàng. Mọi khách được coi có cùng m.
- Tiền hoàn chỉ trả khi có giao dịch; không tính chi phí vận hành, gửi tin, hay tác động dài hạn (thói quen, khách rời đi).
- Số liệu thuộc quần thể RCT (voucher Lazada); ngân hàng chỉ là phép tương tự.
- CI theo dòng; nếu dữ liệu gán theo cụm thì CI thật rộng hơn (PREREG 11.1).
