## Câu 1. Khi đăng ký một môn, Email, Học phí và Thời khóa biểu có đều nhận được thông báo không?

**Có.** Publisher gửi một thông báo đến exchange kiểu `fanout`. RabbitMQ chuyển một bản sao vào hàng đợi riêng của từng dịch vụ. Trong thực nghiệm, cả ba dịch vụ đều nhận được thông báo có cùng mã sự kiện (UUID).

## Câu 2. Nếu cả ba dịch vụ cùng đọc một hàng đợi thì chuyện gì xảy ra? Vì sao?

**Ba dịch vụ chia nhau xử lý thông báo.** Khi nhiều dịch vụ cùng đọc một hàng đợi, RabbitMQ giao mỗi thông báo cho một dịch vụ tại một thời điểm. Trong lần thử với 5 thông báo, Email nhận 2, Học phí nhận 2 và Thời khóa biểu nhận 1. Tỷ lệ này có thể thay đổi giữa các lần chạy.

## Câu 3. Tắt dịch vụ Học phí, đăng ký 5 môn rồi bật lại thì Học phí có nhận đủ 5 thông báo không? Nếu mất thông báo thì khắc phục thế nào?

**Có, nếu hàng đợi Học phí đã liên kết với exchange trước khi gửi và vẫn tồn tại khi dịch vụ dừng.** RabbitMQ giữ cả 5 thông báo trong hàng đợi. Khi khởi động lại, dịch vụ xử lý đủ 15 tín chỉ và tính tổng học phí là **7.500.000 đồng**.

Nếu hàng đợi được liên kết quá muộn, có thể phát lại các sự kiện bị bỏ lỡ từ lịch sử của Publisher. Để hạn chế mất tin, cần tạo và liên kết hàng đợi trước khi gửi, dùng hàng đợi bền vững (`durable`), gửi tin ở chế độ `persistent` và chỉ xác nhận (`ACK`) sau khi xử lý thành công.

## Câu 4. Muốn thêm dịch vụ Thống kê sĩ số từng môn, có phải sửa chương trình Đăng ký không?

**Không.** Dịch vụ Thống kê tự tạo hàng đợi riêng và liên kết với exchange hiện có. Dịch vụ nhận các thông báo phát sau thời điểm liên kết. Trong thực nghiệm, sĩ số môn INT2208 tăng từ 1 lên 2 sinh viên mà không cần sửa chương trình Đăng ký.

## Câu 5. Nếu cùng một thông báo được gửi hai lần thì học phí có bị cộng hai lần không? Khắc phục thế nào?

**Có, nếu chưa có cơ chế chống trùng.** Trong thực nghiệm, khi gửi cùng một thông báo đăng ký môn 3 tín chỉ hai lần, tổng học phí tăng từ 1.500.000 đồng lên 3.000.000 đồng.

Để tránh cộng trùng, dịch vụ Học phí lưu `event_id` và cập nhật tổng tiền trong cùng một giao dịch SQLite. Nếu `event_id` đã tồn tại, dịch vụ bỏ qua bước cộng tiền. Khi phát lại cùng thông báo, tổng học phí vẫn là **1.500.000 đồng**, kể cả sau khi khởi động lại dịch vụ.
