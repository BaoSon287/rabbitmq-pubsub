Câu 1. Đăng ký 1 môn: Email, Học phí, Thời khóa biểu có đều nhận được thông báo không?
Có. Publisher gửi một thông báo vào exchange kiểu fanout. RabbitMQ sao chép thông báo vào ba hàng đợi riêng của Email, Học phí và Thời khóa biểu. Kết quả thực nghiệm cho thấy cả ba chương trình đều nhận được thông báo có cùng UUID.
Câu 2. Nếu cả 3 chương trình cùng đọc một hàng đợi thì chuyện gì xảy ra? Vì sao?
Khi cả ba chương trình cùng đọc một hàng đợi, chúng trở thành các competing consumers. Trong điều kiện xử lý thành công bình thường, mỗi thông báo chỉ được một consumer xử lý, thay vì cả ba cùng nhận. Kết quả thực nghiệm với 5 thông báo cho thấy chúng được phân chia theo tỷ lệ 2–2–1. Vì vậy, để triển khai Pub/Sub, mỗi Subscriber cần có một hàng đợi riêng.
Câu 3. Tắt Học phí, đăng ký 5 môn rồi bật lại: Học phí có nhận đủ 5 không? Nếu mất thì sửa thế nào?
Có, nếu hàng đợi Học phí đã được tạo, binding và vẫn tồn tại khi Subscriber ngừng hoạt động. RabbitMQ giữ lại các thông báo chưa được xử lý. Khi khởi động lại, chương trình Học phí nhận đủ 5 thông báo và tính tổng học phí là 7.500.000 đồng.

Để hạn chế mất thông báo, cần sử dụng durable queue, persistent message và manual ACK, đồng thời bảo đảm hàng đợi được binding trước khi Publisher gửi thông báo.
Câu 4. Muốn thêm chương trình Thống kê sĩ số từng môn, có phải sửa chương trình Đăng ký không?
Không. Chỉ cần tạo chương trình Thống kê, khai báo hàng đợi riêng và binding vào exchange hiện có. Publisher không cần biết có bao nhiêu Subscriber. Kết quả thực nghiệm cho thấy chương trình Thống kê nhận được thông báo mới và cập nhật sĩ số từ 1 lên 2 mà không cần sửa Publisher. Điều này thể hiện tính liên kết lỏng (loose coupling) của mẫu Pub/Sub.
Câu 5. Một thông báo bị gửi 2 lần: học phí có bị cộng 2 lần không? Sửa thế nào?
Có, nếu chương trình Học phí chưa có cơ chế chống trùng. Kết quả thực nghiệm cho thấy học phí của môn 3 tín chỉ bị cộng hai lần, từ 1.500.000 đồng thành 3.000.000 đồng.

Để khắc phục, áp dụng cơ chế idempotency bằng cách lưu event_id đã xử lý vào SQLite. Khi nhận lại thông báo có cùng event_id, chương trình bỏ qua việc cộng học phí. Kết quả sau khi sửa cho thấy tổng học phí vẫn là 1.500.000 đồng, kể cả sau khi khởi động lại Subscriber.