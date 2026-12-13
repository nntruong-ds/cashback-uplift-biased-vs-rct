# Memo quyết định: chương trình hoàn tiền — hoàn bao nhiêu, chọn ai, thử tiếp thế nào

**Gửi:** Trưởng nhóm sản phẩm thẻ / CRM · **Từ:** Nhóm phân tích dữ liệu · **Ngày:** 13/12/2026
**Phạm vi:** dữ liệu voucher Lazada (công khai) được dùng như phép tương tự cho hoàn tiền ngân hàng. Mọi con số thuộc bối cảnh đó.
**Đơn vị:** "điểm %" = số khách mua thêm trên 100 khách.

## Đề xuất (đọc phần này là đủ)
1. **Quyết định mức hoàn trước, rồi mới bàn chuyện chọn khách.** Chương trình chỉ có lãi khi tiền hoàn mỗi giao dịch **dưới khoảng 10% lợi nhuận** của giao dịch đó.
2. **Chưa chọn mô hình nào để triển khai rộng.** Mô hình uplift và mô hình "khả năng mua" sẵn có cho số giao dịch tăng thêm **không phân biệt được**. Nhưng nếu hoàn tiền cho mọi giao dịch, chọn theo khả năng mua sẽ trả tiền hoàn cho nhiều người đằng nào cũng mua hơn. Vì vậy **không mặc định** dùng mô hình khả năng mua.
3. **Chạy một đợt thử chia ngẫu nhiên theo khách hàng, đo bằng lãi**, trước khi mở rộng. Kết quả hiện tại "thắng" nhưng chưa chắc.
4. **Từ nay mọi chiến dịch giữ 5–10% khách làm nhóm đối chứng ngẫu nhiên.**

## Bằng chứng
- **Báo cáo kiểu "nhóm nhận so với nhóm không nhận" phóng đại rất nhiều.**
  - Trên dữ liệu chiến dịch cũ, chênh lệch tỷ lệ mua là 4,7 điểm %.
  - Hiệu chỉnh thống kê rồi đưa về cùng tập khách với thử nghiệm, con số còn 0,84 điểm %, vẫn khoảng **gấp đôi** con số đo bằng thử nghiệm ngẫu nhiên (0,37 điểm %).
  - Lý do: chiến dịch cũ chọn đúng những khách vốn đã hay mua.
- **Chọn khách theo mô hình hơn chọn ngẫu nhiên, theo kế hoạch khoá trước.**
  - Thêm 0,13 giao dịch trên 100 khách, khoảng tin cậy 95% từ 0,03 tới 0,22.
  - Tức là số giao dịch **tăng thêm** gấp khoảng 2 lần so với chọn ngẫu nhiên cùng ngân sách (có thể từ 1,3 tới 3 lần). Đây không phải tổng doanh số tăng gấp đôi.
  - Kế hoạch đánh giá được khoá trước khi chạy, nhưng được viết sau khi đã xem số thăm dò trên cùng dữ liệu. Vì vậy đây là kết quả kiểm lại, chưa phải xác nhận độc lập.
- **Mô hình uplift và mô hình khả năng mua không phân biệt được** (chênh −0,002 giao dịch trên 100 khách). Thử nghiệm này không đủ lớn để thấy chênh dưới khoảng 0,13. Vì vậy câu đúng là "chưa thấy khác biệt", không phải "bằng nhau".
- **Chỉ khoảng 1/10 người được hoàn tiền mua nhờ ưu đãi**; 9/10 đằng nào cũng mua. Đây là lý do ngưỡng hoà vốn thấp như vậy. Chọn theo khả năng mua kéo ngưỡng này xuống khoảng 9%, thấp hơn cả chọn ngẫu nhiên (10%).

## Rủi ro và giới hạn
- **Kết quả "thắng" chưa vững.** Dữ liệu thử nghiệm có dấu hiệu mỗi khách có nhiều dòng (không có mã khách để kiểm). Nếu đúng như vậy thì khoảng tin cậy thật rộng hơn và có thể chứa 0.
- **Không có giá trị đơn hàng.** Các con số tiền là minh hoạ theo giả định. Chỉ tỷ lệ "tiền hoàn / lợi nhuận" là không phụ thuộc giả định.
- **Chưa đo tác động dài hạn** (kích hoạt thẻ, tỷ trọng chi tiêu, giữ khách). Nếu mức hoàn hiện tại cao hơn lợi nhuận mỗi giao dịch, chương trình lỗ trên phần giao dịch. Khi đó nó chỉ hợp lý nếu đem lại giá trị dài hạn, và giá trị đó cần một thử nghiệm riêng để đo.
- **Cần số của chính ngân hàng.** Đề xuất 1 chỉ dùng được khi biết tỷ lệ "tiền hoàn / lợi nhuận mỗi giao dịch" hiện tại của chương trình.

## Đợt thử tiếp theo
| Hạng mục | Đề xuất |
|---|---|
| Câu hỏi | Chọn 30% khách theo mô hình có tạo thêm **lãi** so với chọn ngẫu nhiên không? |
| Chia ngẫu nhiên | **Theo khách hàng** (không theo giao dịch hay phiên) |
| Cỡ mẫu | Khoảng 260 nghìn khách nếu chia đôi và hiệu ứng thật bằng mức vừa đo (lạc quan). Khoảng 670 nghìn nếu hiệu ứng thật chỉ 0,08 (thận trọng). Chỉ giữ 15% đối chứng thì cần gần gấp đôi |
| Đo | Giao dịch tăng thêm **và** tiền hoàn đã trả. Thước đo chính là lãi, theo mức hoàn thật của ngân hàng |
| Luật quyết định (khoá trước) | Lãi tăng thêm có khoảng tin cậy nằm trên 0 thì mở rộng; chứa 0 thì giữ cách chọn hiện tại và xem lại mức hoàn |
| Cần duyệt | Tài chính (ngân sách đợt thử), rủi ro / pháp chế (đối xử khác nhau giữa các nhóm khách) |

**Không đề xuất:** thử "uplift có hơn khả năng mua không" chỉ dựa trên số giao dịch. Muốn thấy chênh 0,05 giao dịch trên 100 khách cần khoảng 1,3 triệu khách.

*Chi tiết và cách tái lập: `README.md` và thư mục `reports/`.*
