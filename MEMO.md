# Memo quyết định: chương trình hoàn tiền — chọn ai, hoàn bao nhiêu, thử tiếp thế nào

**Gửi:** Trưởng nhóm sản phẩm thẻ / CRM · **Từ:** Nhóm phân tích dữ liệu · **Ngày:** 13/12/2026
**Phạm vi:** dữ liệu voucher Lazada (công khai) được dùng như phép tương tự cho hoàn tiền ngân hàng. Mọi con số thuộc bối cảnh đó.

## Đề xuất (đọc phần này là đủ)
1. **Không xây mô hình uplift riêng.** Chọn khách bằng mô hình "khả năng mua" sẵn có cho kết quả **ngang** mô hình uplift.
2. **Quyết định mức hoàn trước khi bàn chuyện chọn khách.** Chương trình chỉ có lãi khi tiền hoàn mỗi giao dịch **dưới khoảng 10% lợi nhuận** của giao dịch đó.
3. **Chạy thêm một đợt thử chia ngẫu nhiên theo khách hàng, khoảng 200 nghìn khách**, trước khi mở rộng. Kết quả hiện tại "thắng" nhưng chưa chắc.
4. **Từ nay mọi chiến dịch giữ 5–10% khách làm nhóm đối chứng ngẫu nhiên.**

## Bằng chứng
- **Báo cáo kiểu "nhóm nhận so với nhóm không nhận" phóng đại rất nhiều.** Trên dữ liệu chiến dịch cũ, chênh lệch tỷ lệ mua là 4,7 điểm %. Hiệu chỉnh thống kê còn 0,5 điểm %, nhưng vẫn gấp đôi con số đo bằng thử nghiệm ngẫu nhiên (0,37 điểm %). Lý do: chiến dịch cũ chọn đúng những khách vốn đã hay mua.
- **Chọn khách theo mô hình tạo thêm khoảng gấp đôi giao dịch** so với chọn ngẫu nhiên cùng ngân sách: thêm 0,13 giao dịch trên 100 khách, khoảng tin cậy 95% từ 0,03 tới 0,22. Kết quả này được đo một lần, theo kế hoạch khoá trước.
- **Mô hình uplift không hơn mô hình khả năng mua** (chênh −0,002). Lý do: ưu đãi làm mỗi khách mua nhiều hơn khoảng 13% so với mức vốn có, gần như đồng đều ở mọi nhóm. Vì vậy khách hay mua nhất cũng là khách được ưu đãi tác động nhiều nhất.
- **Chỉ khoảng 1/10 người được hoàn tiền mua nhờ ưu đãi**; 9/10 đằng nào cũng mua. Đây là lý do ngưỡng hoà vốn thấp như vậy.

## Rủi ro và giới hạn
- **Kết quả "thắng" chưa vững.** Dữ liệu thử nghiệm có dấu hiệu mỗi khách có nhiều dòng (không có mã khách để kiểm). Nếu đúng như vậy thì khoảng tin cậy thật rộng hơn và có thể chứa 0.
- **Không có giá trị đơn hàng.** Các con số tiền là minh hoạ theo giả định. Chỉ tỷ lệ "tiền hoàn / lợi nhuận" là không phụ thuộc giả định.
- **Chưa đo tác động dài hạn** (giữ khách, bán chéo). Nếu mức hoàn hiện tại cao hơn lợi nhuận mỗi giao dịch, chương trình lỗ trên phần giao dịch. Khi đó nó chỉ hợp lý nếu đem lại giá trị dài hạn, và giá trị đó cần một thử nghiệm riêng để đo.

## Đợt thử tiếp theo
| Hạng mục | Đề xuất |
|---|---|
| Câu hỏi | Chọn 30% khách theo mô hình khả năng mua có tạo thêm giao dịch so với chọn ngẫu nhiên không? |
| Chia ngẫu nhiên | **Theo khách hàng** (không theo giao dịch hay phiên) |
| Cỡ mẫu | khoảng 200 nghìn khách nếu chia đôi; khoảng 400 nghìn nếu chỉ giữ 15% đối chứng |
| Đo | Giao dịch tăng thêm **và** tiền hoàn đã trả, để kiểm luôn giả thuyết: chọn theo khả năng mua làm tốn tiền hoàn hơn (dấu hiệu từ phân tích mô tả: khoảng 71 triệu đ trên 1 triệu khách trong kịch bản minh hoạ) |
| Khoá trước | Viết kế hoạch phân tích (thước đo, ngưỡng "thắng", thời gian) trước khi mở dữ liệu kết quả |

**Không đề xuất:** thử "uplift có hơn khả năng mua không". Muốn thấy chênh 0,05 giao dịch trên 100 khách cần khoảng 1,3 triệu khách, trong khi dữ liệu hiện có chưa cho thấy dấu hiệu nào của chênh lệch đó.

*Chi tiết và cách tái lập: `README.md` và thư mục `reports/`.*
