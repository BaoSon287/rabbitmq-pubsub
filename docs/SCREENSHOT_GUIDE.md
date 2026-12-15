# Chụp minh chứng Q1–Q5 trên macOS

Trong [báo cáo](REPORT.md) đã có 5 ảnh chụp các tệp log thật và 1 ảnh chụp RabbitMQ Management. Nếu cần ảnh Terminal trực tiếp, thực hiện các bước dưới đây. Dùng thư mục khác khi lưu ảnh mới để tránh ghi đè minh chứng có sẵn.

## Chuẩn bị

1. Mở Docker Desktop. Mở thư mục `rabbitmq-pubsub` trong VS Code.
2. Mở Terminal A bằng **Terminal → New Terminal**. Từ thư mục gốc, chạy các lệnh bên dưới. Nếu chưa có `.venv`, làm bước cài đặt trong [README](../README.md) trước.
3. Mở [RabbitMQ Management](http://localhost:15672), đăng nhập bằng `guest` / `guest`. Chọn **Queues and Streams**. Để bộ lọc **Virtual host** ở **All**.

```bash
source .venv/bin/activate
docker compose up -d --wait
docker compose ps
```

Chạy từng câu ở Terminal A. Script tự mở các tiến trình Subscriber và Publisher. Không cần mở thêm các dịch vụ thủ công. Phóng to Terminal cho đủ chiều ngang một dòng UUID và dùng **Shift + Command + 4** để chụp vùng cần nộp. Có thể mở log tương ứng trong `evidence/` để xem lại. UUID và tên vhost thay đổi sau mỗi lần chạy.

| Câu | Lệnh tại Terminal A | Phần cần chụp | Tên ảnh gợi ý |
|---|---|---|---|
| 1 | `python -m scripts.demo_q1` | Dòng CONFIRM, ba dòng ACK cùng UUID, số tiền và danh sách môn. | `Q1-terminal.png` |
| 2 | `python -m scripts.demo_q2` | Ba dòng READY chung tên queue, 5 CONFIRM, 5 ACK và tổng số lượt nhận của từng dịch vụ. | `Q2-terminal.png` |
| 3 | `python -m scripts.demo_q3 --pause` | Dòng đối chứng bind sau, STOP tuition, 5 CONFIRM. Giữ nguyên khi có lời nhắc nhấn Enter. | `Q3-before.png` |
| 4 | `python -m scripts.demo_q4` | Sự kiện trước khi Thống kê READY và hai UUID mới có ACK từ bốn dịch vụ. Chụp cả hai dòng sĩ số 1 và 2. | `Q4-terminal.png` |
| 5 | `python -m scripts.demo_q5` | Phần A có tổng 1.500.000 rồi 3.000.000 VNĐ. Phần B có cùng UUID, dòng khởi động lại, bỏ qua tin trùng và tổng giữ nguyên. | `Q5-A.png`, `Q5-B.png` |

## Hai ảnh bổ sung ở câu 3

1. Khi Terminal A dừng, mở **đúng URL vừa in** ở dòng dưới `Management API`. Hoặc chọn **Queues and Streams → tuition_queue** thuộc vhost `lab-q3-…` trùng dòng đầu Terminal. Đợi giao diện cập nhật, chụp tên hàng đợi, **Ready 5**, **Unacked 0**, **Consumers 0** và **Persistent 5** trong phần Details. Lưu `Q3-management.png`. Không bấm **Get messages** hoặc **Purge**.
2. Quay lại Terminal A, nhấn Enter một lần. Chụp từ dòng `[tuition] READY` mới đến `Q3 PASS`, gồm 5 ACK, tổng 7.500.000 VNĐ và số tiền đọc từ SQLite. Lưu `Q3-after.png`.
3. Khi script kết thúc, vhost thử nghiệm được dọn. URL trong log cũ sẽ hết hiệu lực. Muốn chụp lại giao diện, chạy lại Q3 với `--pause`.

Nếu muốn kèm kết quả kiểm thử, mở Terminal B tại thư mục gốc và chạy lần lượt hai lệnh sau. Chụp phần cuối có số test và trạng thái OK của mỗi lệnh.

```bash
.venv/bin/python -m unittest -v tests.test_unit
.venv/bin/python -m unittest -v tests.test_integration
```
