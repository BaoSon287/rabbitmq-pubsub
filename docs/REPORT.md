# Báo cáo thực hành Publisher–Subscriber với RabbitMQ

| Môn học | Kiến trúc phần mềm |
|---|---|
| Sinh viên | Nguyễn Quang Bảo Sơn |
| MSSV | 23021685 |
| Giảng viên | ThS. Trần Mạnh Cường |
| Ngày thực nghiệm | 15/12/2026 |

## Mục tiêu

Khảo sát cách một sự kiện đăng ký môn học được chuyển tới nhiều dịch vụ độc lập. Năm thí nghiệm kiểm tra ảnh hưởng của cách tổ chức hàng đợi, thời điểm đăng ký nhận tin và việc phát lại cùng một sự kiện.

## Kiến trúc

```mermaid
flowchart LR
    P["Đăng ký môn học"] -->|JSON + UUID| X{{"course_registration<br/>fanout"}}
    P --> H[("Lịch sử SQLite")]
    subgraph MQ["RabbitMQ"]
        X --> E[email_queue]
        X --> T[tuition_queue]
        X --> S[schedule_queue]
        X -.-> K[statistics_queue]
    end
    E --> A["Email mô phỏng"]
    T --> B["Học phí"]
    S --> C["Thời khóa biểu"]
    K --> D["Thống kê sĩ số"]
    B --> DB[("SQLite<br/>processed và totals")]
```

Python 3.14.6 và Pika 1.5.1 giao tiếp qua AMQP với RabbitMQ 4.4.2 Management chạy bằng Docker Compose trên macOS Apple Silicon. Mỗi dịch vụ cần lưu trạng thái có tệp SQLite riêng. Đường nét đứt biểu diễn binding được bổ sung ở câu 4.

| Chương trình | Trách nhiệm |
|---|---|
| `publisher.py` | Nhận mã sinh viên, mã môn, số tín chỉ, tạo UUID, lưu lịch sử và phát sự kiện. Khi phát lại, giữ nguyên nội dung và UUID. |
| `email_service.py` | Mô phỏng gửi email bằng một dòng trên console. |
| `tuition_service.py` | Tính học phí theo đơn giá 500.000 VNĐ/tín chỉ và duy trì tổng theo sinh viên. |
| `schedule_service.py` | Lưu và in danh sách môn của từng sinh viên. |
| `statistics_service.py` | Đếm số sinh viên khác nhau đăng ký mỗi môn kể từ khi hàng đợi được liên kết. |

## Kết quả thực nghiệm

Mỗi câu sử dụng một virtual host và thư mục dữ liệu riêng. Các ảnh log bên dưới được chụp khi mở tệp log gốc trong trình duyệt. Ảnh Management ở câu 3 được chụp trực tiếp khi Học phí đang dừng. Các liên kết log lưu toàn bộ UUID để đối chiếu.

### Câu 1. Đăng ký một môn, cả ba chương trình có nhận thông báo không?

**Có.** Khi sinh viên 23021685 đăng ký INT2208, exchange fanout đưa một bản sao vào từng hàng đợi đã binding. Email, Học phí và Thời khóa biểu đều ACK đúng UUID `b95fd47d-d15a-49fa-83c9-f017657078d5`. Email in thông báo, Học phí ghi 1.500.000 VNĐ và Thời khóa biểu có INT2208. [Xem log Q1](../evidence/lab-q1-cd560786b47b.log).

![Q1 — Một confirm và ba ACK trùng UUID](../evidence/Q1-log.png)

### Câu 2. Nếu cả ba chương trình cùng đọc một hàng đợi thì chuyện gì xảy ra? Vì sao?

**Ba chương trình chia nhau xử lý tin.** Exchange thử nghiệm chỉ có một hàng đợi `registration_shared_queue`, nên mỗi lượt phát chỉ tạo một bản trong hàng đợi đó. Trong lần chạy bình thường này, 5 UUID có đúng 5 ACK, gồm Email 2, Học phí 2 và Thời khóa biểu 1. Đây là mô hình *competing consumers*. Tốc độ xử lý và khả năng nhận tin có thể làm tỷ lệ thay đổi. Muốn cả ba nghiệp vụ cùng xử lý một sự kiện, cần hàng đợi riêng như câu 1. [Xem log Q2](../evidence/lab-q2-2a51061480b3.log).

![Q2 — Năm UUID được chia cho ba consumer](../evidence/Q2-log.png)

### Câu 3. Tắt Học phí, đăng ký 5 môn rồi bật lại, có nhận đủ không? Nếu mất thì sửa thế nào?

**Nhận đủ 5 môn.** Khi chỉ dừng Học phí, `tuition_queue` vẫn tồn tại và đã binding. Management hiển thị 5 tin chờ, 0 tin chưa ACK và 0 consumer. Bật lại Học phí, cả 5 UUID đều được xử lý, tổng cộng (3 + 3 + 4 + 3 + 2) × 500.000 = **7.500.000 VNĐ**. Ở lần đối chứng, Email nhận 1 tin còn hàng đợi Học phí tạo sau khi phát nhận 0. Để tránh mất tin cần khai báo và binding trước khi gửi, giữ queue khi consumer ngắt kết nối và phát lại từ lịch sử nếu đã lỡ tin. Durable giúp giữ cấu hình qua lần khởi động lại broker, persistent yêu cầu lưu tin bền vững, còn ACK thủ công cho phép giao lại tin chưa xác nhận khi kết nối mất. Thí nghiệm chỉ dừng consumer, không khởi động lại broker. [Xem log Q3](../evidence/lab-q3-5fda44785956.log).

![Q3 — RabbitMQ Management hiển thị Ready 5, Persistent 5, Consumers 0](../evidence/Q3-management.png)

![Q3 — Đối chứng binding muộn và năm lượt tính học phí sau khi bật lại](../evidence/Q3-log.png)

### Câu 4. Thêm Thống kê sĩ số từng môn có phải sửa chương trình Đăng ký không?

**Không cần sửa Publisher.** Thống kê tự tạo `statistics_queue` và binding vào exchange hiện có. Sự kiện INT2210 gửi trước binding chỉ đến ba dịch vụ ban đầu. Hai sự kiện INT2208 gửi sau binding đều đến cả bốn dịch vụ, sĩ số lần lượt là 1 và 2. Cách liên kết lỏng này cho phép bổ sung một dịch vụ chỉ cần biết exchange và cấu trúc JSON. Nếu cần thống kê từ trước, dịch vụ phải có nguồn dữ liệu lịch sử để bổ sung. [Xem log Q4](../evidence/lab-q4-b849cfa34fa1.log).

![Q4 — Ba dịch vụ ban đầu nhận ba sự kiện, Thống kê nhận hai sự kiện mới](../evidence/Q4-log.png)

### Câu 5. Một thông báo bị gửi hai lần, học phí có bị cộng hai lần không? Sửa thế nào?

**Có khi tắt chống trùng.** Phát hai lần cùng UUID `fdda2097-fc40-4018-bcc1-ecc6eb19c780` của môn 3 tín chỉ làm tổng tăng từ 1.500.000 lên 3.000.000 VNĐ. Khi dùng SQLite sạch và bật chống trùng, lần đầu ghi 1.500.000 VNĐ. Sau khi khởi động lại Học phí với cùng tệp SQLite, lần phát lại được ghi nhận là trùng và tổng vẫn là **1.500.000 VNĐ**. Khóa chính `event_id` và việc cộng tiền nằm trong cùng transaction. Chỉ khi chèn được UUID mới cộng tiền, sau đó commit rồi ACK. [Xem log Q5](../evidence/lab-q5-1a029c584c42.log).

![Q5 — So sánh hai chế độ và phát lại sau khi khởi động lại](../evidence/Q5-log.png)

## Kiểm thử và kết luận

[7/7 unit test](../evidence/unit.log) và [6/6 integration test](../evidence/integration.log) thành công. Ngoài năm thí nghiệm, kiểm thử tích hợp còn xác nhận Publisher tạo ba hàng đợi trước khi Subscriber hoạt động và mỗi dịch vụ loại một tin JSON lỗi rồi tiếp tục xử lý tin hợp lệ.

Fanout kết hợp với hàng đợi riêng đáp ứng yêu cầu mỗi nghiệp vụ nhận một bản sự kiện. Nếu dùng chung hàng đợi, các nghiệp vụ có thể bỏ sót đăng ký cần xử lý. Đối với học phí, lưu UUID trong cùng giao dịch cập nhật tổng tiền giúp tránh tính phí lặp ngay cả sau khi dịch vụ khởi động lại. Hai lần đăng ký có UUID khác nhau vẫn được coi là hai sự kiện độc lập.
