# Chủ đề 06 · Tích hợp đồng bộ và bất đồng bộ

**Nhóm 30 – Học phần Nhập môn Tích hợp Hệ thống – Chủ đề 06**

Mini Dashboard mô phỏng việc Academic gửi yêu cầu lập hóa đơn học phí sang Finance. Với REST, Academic chờ Finance trả kết quả. Với RabbitMQ, Academic trả `202 Accepted` sau khi broker xác nhận đã nhận và định tuyến thông điệp. Finance xử lý thông điệp từ hàng đợi.

## Bốn điểm chính

1. **Lưu trữ bền vững (Real Persistence).** Hai dịch vụ dùng hai schema MySQL riêng. RabbitMQ dùng exchange và queue durable, thông điệp persistent (`delivery_mode = 2`) và volume `rabbitmq_data` để giữ yêu cầu chờ qua lần khởi động lại broker.
2. **Manual ACK.** Finance đặt `prefetch = 1`. Consumer ACK sau khi giao dịch ghi hóa đơn và audit đã commit. Với yêu cầu trùng, giao dịch chỉ ghi audit trước khi ACK.
3. **Idempotency bằng `UNIQUE request_id`.** Academic lưu từng lần gửi. Finance giữ một hóa đơn cho mỗi `request_id` và ghi `DUPLICATE_IGNORED` khi nhận lại cùng ID.
4. **DLQ và benchmark 50 yêu cầu.** Finance ghi `REJECTED_DLQ` và NACK dữ liệu sai với `requeue=false`. Benchmark gửi 50 yêu cầu mỗi chế độ để đo thời gian phản hồi, thời gian chờ và tỷ lệ yêu cầu thiếu hóa đơn.

## Kiến trúc

```mermaid
flowchart TB
    Client["Mini Dashboard / Postman"]
    Academic["academic-service:8081"]
    Finance["finance-service:8082"]
    AcademicDB[("academic_db")]
    FinanceDB[("finance_db")]

    Client -->|"HTTP /api/academic"| Academic
    Academic --- AcademicDB
    Academic -->|"1. SYNC · REST HTTP"| Finance
    Finance --- FinanceDB

    subgraph Rabbit["RabbitMQ · rabbitmq:5672"]
        Exchange["tuition.exchange<br/>Direct · durable"]
        Queue["tuition.queue<br/>Durable · thông điệp persistent"]
        DLX["tuition.dlx<br/>Direct · durable"]
        DLQ["tuition.dlq<br/>Durable"]

        Exchange -->|"tuition.create"| Queue
        Queue -->|"Sau NACK · requeue=false"| DLX
        DLX -->|"tuition.dlq"| DLQ
    end

    Academic -->|"2. ASYNC · AMQP JSON<br/>delivery_mode = 2"| Exchange
    Queue <-->|"Giao thông điệp · prefetch = 1<br/>Manual ACK sau commit"| Finance

    classDef service fill:#eaf2ff,stroke:#4264a1,color:#172b51
    classDef database fill:#e9f7ef,stroke:#39775a,color:#153e2d
    classDef messaging fill:#fff5dc,stroke:#a47b31,color:#533b15
    class Academic,Finance service
    class AcademicDB,FinanceDB database
    class Exchange,Queue,DLX,DLQ messaging
```

Trong mạng Compose, Academic gọi `http://finance-service:8082`. Các dịch vụ truy cập MySQL qua `mysql:3306` và RabbitMQ qua `rabbitmq:5672`.

[Sơ đồ kiến trúc](docs/diagrams/architecture.mmd) · [Luồng REST](docs/diagrams/sequence_sync.mmd) · [Luồng RabbitMQ](docs/diagrams/sequence_async.mmd)

## Khởi động

Cần Docker Compose và các cổng máy chủ trong bảng bên dưới còn trống. Chạy lệnh sau từ thư mục gốc rồi đợi dashboard báo **Finance ONLINE**.

```sh
docker compose up --build -d
```

| Dịch vụ | Địa chỉ trên máy chủ | Cổng máy chủ → container |
| --- | --- | --- |
| Mini Dashboard và Academic API | `http://localhost:8081` | `8081 → 8081` |
| Finance API | `http://localhost:8082/api/finance/health` | `8082 → 8082` |
| RabbitMQ Management (`guest` / `guest`) | `http://localhost:15672` | `15672 → 15672` |
| MySQL (`academic_db`, `finance_db`) | `127.0.0.1:3307` | `3307 → 3306` |

## Năm kịch bản kiểm thử

Dùng dữ liệu giả lập trên stack demo. Trước khi bắt đầu, đợi `tuition.queue` xử lý hết yêu cầu đang chờ rồi bấm **Reset dữ liệu demo** để xóa lịch sử Academic và Finance.

### 01. Hoạt động bình thường

1. Giữ dữ liệu mẫu trên form và để trống **Request ID** để Academic sinh ID mới cho mỗi lần gửi.
2. Bấm **Gửi Đồng bộ (REST)**. Yêu cầu mới trả `201 Created`. Bảng hiện `COMPLETED` ở Academic và `PROCESSED` ở Finance.
3. Bấm **Gửi Bất đồng bộ (RabbitMQ)**. Academic trả `202 Accepted` và lưu `QUEUED`. Bảng hiện `PROCESSED` ở Finance sau khi consumer lập hóa đơn.

### 02. Finance dừng và phục hồi

1. Đợi `tuition.queue` trống, rồi dừng Finance.

   ```sh
   docker compose stop finance-service
   ```

2. Đợi dashboard hiện **OFFLINE**. Bấm **Gửi 5 yêu cầu (Sync)** và **Gửi 5 yêu cầu (Async)**. Năm lần gửi Sync có `503` và `FAILED`. Năm lần gửi Async có `202` và `QUEUED`, với trạng thái Finance là `WAITING`.
3. Trong RabbitMQ Management, mở **Queues and Streams → tuition.queue**. Đợi cột **Ready** hiện 5. Giữ Finance ở trạng thái dừng rồi khởi động lại broker.

   ```sh
   docker compose restart rabbitmq
   ```

4. Khi RabbitMQ chạy lại, tải lại trang hàng đợi và kiểm tra **Ready** vẫn là 5. Sau đó khởi động Finance.

   ```sh
   docker compose start finance-service
   ```

5. Đợi dashboard báo **ONLINE**. Cả năm yêu cầu Async chuyển sang `PROCESSED` ở Finance. Năm yêu cầu Sync vẫn là `FAILED` và không có hóa đơn.

### 03. So sánh khi có tải

1. Chọn **Độ trễ Finance → 300 ms**. Bấm **Gửi 5 yêu cầu (Sync)** rồi **Gửi 5 yêu cầu (Async)**.
2. Đợi Finance xử lý hết lô Async. Đối chiếu ba cột **Phản hồi Academic (ms)**, **Chờ Queue (ms)** và **Tổng xử lý (ms)**. Academic trả `202` sau khi nhận publisher confirm. **Tổng xử lý** đo đến lúc Finance lập hóa đơn.
3. Chọn lại **0 ms**. Dùng benchmark bên dưới để tái lập phép đo 50 yêu cầu mỗi chế độ.

### 04. Gửi trùng request ID

1. Để trống **Request ID**, bấm **Gửi Đồng bộ (REST)** và đợi `PROCESSED`.
2. Bấm **Gửi trùng Request ID gần nhất (Test Idempotency)**. Lần gửi lại nhận HTTP `200`.
3. Kết quả có hai dòng Academic chung ID, một hóa đơn Finance và audit `DUPLICATE_IGNORED`. Mở `http://localhost:8082/api/finance/tuitions` và tìm ID vừa gửi để kiểm tra số tiền của hóa đơn gốc.

### 05. Dữ liệu sai và DLQ

1. Trong RabbitMQ Management, mở `tuition.dlq` và ghi lại số **Ready**.
2. Khi Finance **ONLINE**, bấm **Test Dữ liệu lỗi vào DLQ (amount = -500000)**. Academic vẫn nhận `202` vì broker đã nhận thông điệp.
3. Đợi audit `REJECTED_DLQ`, tải lại `tuition.dlq` và kiểm tra **Ready** tăng một. Finance không lập hóa đơn cho yêu cầu lỗi. Trong Postman, **Reject invalid tuition over REST** kiểm tra trường hợp REST trả `400`.

## Chạy benchmark và nhập Postman

Dùng Python 3 từ thư mục gốc. Script xóa dữ liệu demo trước mỗi lượt đo tải, đặt Finance ở `300 ms`, gửi 50 yêu cầu mỗi chế độ với tối đa 20 worker và trả độ trễ về `0 ms`. Cờ `--with-outage` chạy thêm kịch bản 02.

```sh
python benchmark/run_benchmark.py --with-outage
```

Kết quả lưu trong `benchmark/results/`. Lượt chạy đã lưu đạt 50/50 hóa đơn cho mỗi chế độ ở phép thử tải. Phản hồi Academic trung bình là **638,92 ms** với Sync và **174,96 ms** với Async. Sau kịch bản dừng Finance và khởi động lại RabbitMQ, Finance có hóa đơn cho **0/5 Sync** và **5/5 Async**. [Bảng kết quả](benchmark/results/benchmark_summary.md) · [CSV tổng hợp](benchmark/results/benchmark_summary.csv) · [CSV chi tiết](benchmark/results/benchmark_details.csv)

Trong Postman, chọn **Import** và mở tệp collection. Giữ `academicUrl` và `financeUrl` ở cổng mặc định khi chạy theo bảng trên. Chạy từng thư mục theo thứ tự yêu cầu. Với thư mục 02, chạy các lệnh Compose giữa các yêu cầu theo hướng dẫn của thư mục. [Collection Postman](postman/topic06_collection.json)

[Dữ liệu giả lập](mock-data/sample_enrollments.json) và [cách mở rộng](mock-data/README.md)

## Công cụ hỗ trợ

Nhóm 30 sử dụng công cụ AI để hỗ trợ sinh mã khung, soạn cấu hình và gỡ lỗi. Nhóm đã kiểm chứng toàn bộ quyết định kiến trúc, logic tích hợp và kết quả của các lượt chạy kiểm thử.
