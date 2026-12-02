# Báo cáo đồ án Nhóm 30 · Chủ đề 06

**Học viện Công nghệ Bưu chính Viễn thông (PTIT)**<br>
**Học phần Nhập môn Tích hợp Hệ thống**<br>
**Đề tài** · So sánh tích hợp đồng bộ và bất đồng bộ thông qua Middleware

| Thành viên | Mã sinh viên | Phân công | Tỷ lệ đóng góp (%) |
| --- | --- | --- | ---: |
| Nguyễn Tài Linh | B24DCCC178 | Nhóm trưởng. Hệ thống, mã nguồn, sơ đồ, đo số liệu. Thuyết trình và demo chính. | ____ % |
| Bùi Thị Thái An | B24DCCC001 | Lý thuyết, phân tích bài toán và kiểm thử chạy lại. | ____ % |
| Tạ Tuấn Minh | B24DCCC205 | Dữ liệu giả lập, biểu đồ và slide thuyết trình. | ____ % |
| Lê Đức Đại | B24DCCC044 | Trình bày báo cáo, video dự phòng và đóng gói. | ____ % |
| **Tổng sau khi nhóm xác nhận** | | | **100%** |

**Tóm tắt.** Đồ án triển khai cùng nghiệp vụ lập hóa đơn học phí qua REST và RabbitMQ. Ở lượt tải 50 yêu cầu mỗi chế độ, cả hai đường có đủ hóa đơn. Academic phản hồi trung bình 638,92 ms với SYNC và 174,96 ms với ASYNC. Sau phép thử dừng Finance và khởi động lại RabbitMQ, Finance có hóa đơn cho 5/5 yêu cầu ASYNC và 0/5 yêu cầu SYNC. Chương 3 phân tích ý nghĩa của từng mốc thời gian, ảnh hưởng của hàng đợi và phạm vi của kết quả sự cố.

## Chương 1. Tổng quan bài toán và cơ sở lý thuyết

### 1.1. Bài toán

Academic tiếp nhận dữ liệu đăng ký học phần gồm mã sinh viên, tên, mã học phần, số tín chỉ và số tiền. Khi cần tạo khoản học phí, Academic cấp hoặc tiếp nhận một `requestId`, ghi lịch sử lần gửi và chuyển yêu cầu sang Finance. Finance kiểm tra dữ liệu, tạo hóa đơn và ghi sự kiện xử lý. Dashboard cho phép đối chiếu trạng thái ở hai dịch vụ và theo dõi các mốc thời gian theo từng lần gửi.

Đồ án triển khai hai đường truyền cho cùng nghiệp vụ. Phép so sánh tập trung vào thời gian Academic phản hồi, thời gian đến khi Finance xử lý, khả năng phục hồi khi Finance dừng và kết quả khi yêu cầu bị lặp hoặc bị từ chối.

### 1.2. Middleware và Message-Oriented Middleware

Middleware cung cấp các cơ chế giao tiếp mà dịch vụ có thể dùng chung. Với Message-Oriented Middleware (MOM), producer chuyển công việc thành thông điệp. Broker nhận thông điệp, định tuyến theo cấu hình và giữ thông điệp để consumer lấy khi có khả năng xử lý. Trong đồ án, producer gửi JSON vào direct exchange, binding chọn queue theo routing key và consumer Finance lấy delivery từ queue. Broker quản lý sự tồn tại của thông điệp trong phạm vi topology đã khai báo, còn Finance sở hữu quy tắc kiểm tra dữ liệu và ghi hóa đơn. [Enterprise Integration Patterns · Messaging](https://www.enterpriseintegrationpatterns.com/patterns/messaging/Introduction.html)

Cơ chế trung gian giảm phụ thuộc theo thời gian giữa Academic và Finance. Khi Finance ngừng tiêu thụ, Academic còn có thể gửi nếu RabbitMQ vẫn tiếp nhận được thông điệp. Hai bên vẫn phụ thuộc vào hợp đồng JSON, ý nghĩa `requestId` và cơ chế định tuyến. Broker trở thành một thành phần cần vận hành, theo dõi độ sâu hàng đợi và kiểm tra khả năng tiếp nhận publish.

### 1.3. Đồng bộ qua REST và bất đồng bộ qua RabbitMQ

Luồng đồng bộ thực hiện Request–Response. Academic giữ lời gọi đến khi Finance trả kết quả hoặc lời gọi lỗi. Với yêu cầu mới hợp lệ, mã `201` đại diện cho hóa đơn đã được ghi ở Finance. Với ID đã xử lý, `200` đại diện cho kết quả gửi trùng. Khi Finance ngừng, luồng này kết thúc bằng lỗi kết nối trong phép thử. Khi đọc phản hồi bị timeout, phía gọi có thể chưa biết Finance đã commit hay chưa. Thử lại với cùng ID giúp giữ một hiệu ứng nghiệp vụ.

Luồng bất đồng bộ dùng Producer–Exchange–Queue–Consumer. Academic vẫn chờ ngắn ở bước publish để biết broker đã tiếp nhận và định tuyến. Sau đó `202` phản ánh việc tiếp nhận yêu cầu. Finance xử lý ở bước riêng và Dashboard truy vấn để lấy kết quả. Tách hai mốc cho phép phản hồi sớm và giữ việc đang chờ khi consumer ngừng. Nếu tốc độ tiếp nhận cao hơn tốc độ xử lý, hàng đợi tăng và thời gian cuối luồng dài hơn. [Spring AMQP · Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/3.1/amqp/template.html)

### 1.4. Durable queue và persistent message

Durable mô tả vòng đời của khai báo exchange hoặc queue. Persistent mô tả từng thông điệp, biểu diễn bằng `delivery_mode=2`. Demo phối hợp queue durable, thông điệp persistent và volume `rabbitmq_data` để khôi phục các yêu cầu đã xác nhận trong kịch bản khởi động lại broker. Publisher confirm giúp Academic quyết định bước publish đã thành công. Đây là xác nhận phía broker. Những thông điệp chưa được xác nhận cần được phía gửi theo dõi nếu muốn thử lại an toàn. Khả năng phục hồi khi mất volume hoặc mất máy cần một kiến trúc lưu trữ và sao chép riêng. [RabbitMQ 3.13 · Queues](https://www.rabbitmq.com/docs/3.13/queues) · [RabbitMQ 3.13 · Publisher Confirms](https://www.rabbitmq.com/docs/3.13/confirms)

### 1.5. Auto ACK, Manual ACK và giới hạn delivery

AMQP auto-ack coi delivery hoàn tất khi broker gửi thông điệp. Nếu consumer dừng trước khi giao dịch nghiệp vụ hoàn tất, phần công việc đó có thể mất. Với Manual ACK, ứng dụng chọn thời điểm xác nhận. Demo đặt ACK sau khi `TuitionService.processAsync()` trả về sau commit. `prefetch=1` giới hạn mỗi consumer ở một delivery chưa ACK. Giới hạn này giảm số delivery đang giữ và làm rõ thứ tự từng bước trong demo. Khi xử lý có độ trễ, nó cũng giới hạn khả năng xử lý của consumer hiện hành. [RabbitMQ 3.13 · Acknowledgements and Confirms](https://www.rabbitmq.com/docs/3.13/confirms)

Trong Spring AMQP, `NONE` tương ứng với auto-ack của broker. Chế độ `AUTO` của Spring để container tự xác nhận dựa trên kết quả của listener. Demo chọn `MANUAL` để ACK và NACK hiện rõ trong mã. Publisher confirm và consumer ACK theo dõi hai chiều khác nhau của luồng. Confirm đo việc broker nhận publish. Consumer ACK đo việc ứng dụng đã xử lý delivery. [Spring AMQP · Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/3.1/amqp/containerAttributes.html)

### 1.6. Nhất quán mạnh và nhất quán cuối cùng

Với nhất quán mạnh theo linearizability, một lượt đọc bắt đầu sau khi lượt ghi đã hoàn tất nhìn thấy lượt ghi đó hoặc giá trị mới hơn. Đường REST cho phía gọi biết Finance đã commit hóa đơn mới khi nhận `201`. Academic và Finance ghi bằng hai giao dịch cục bộ ở hai schema. Ví dụ, Finance có thể đã tạo hóa đơn trong khi Academic chưa cập nhật lần gửi. Xác nhận HTTP thành công và nguyên tử toàn hệ thống là hai thuộc tính khác nhau.

Ở đường ASYNC, Academic có thể hiện `QUEUED` trong khi Finance còn `WAITING`. Nếu thông điệp hợp lệ được xử lý thành công, lần đọc tiếp theo có thể thấy `PROCESSED` ở Finance. `QUEUED` tiếp tục ghi lại kết quả gửi ở Academic. Sự hội tụ ở đây là khả năng quan sát được kết quả nghiệp vụ sau một khoảng trễ, phụ thuộc vào broker và consumer hoạt động trở lại. [Martin Kleppmann · Consistency and Consensus](https://www.oreilly.com/library/view/designing-data-intensive-applications/9781491903063/)

### 1.7. DLQ, giao ít nhất một lần và idempotency

Khi một delivery không vượt qua kiểm tra JSON hoặc ràng buộc nghiệp vụ, NACK với `requeue=false` cho broker biết cần áp dụng đường dead-letter của queue. Queue `tuition.dlq` giữ thông điệp lỗi để truy vết và hỗ trợ sửa dữ liệu. Gửi lại một thông điệp sai mà giữ nguyên payload có thể lặp lại cùng lỗi. Khi thông điệp được sửa và phát lại, việc đối chiếu `requestId` cần theo quy tắc nghiệp vụ. [RabbitMQ 3.13 · Dead Letter Exchanges](https://www.rabbitmq.com/docs/3.13/dlx)

Khi kết nối consumer đóng trước ACK, broker có thể giao lại delivery chưa được xác nhận. Ứng dụng cần chịu được nhiều lần giao. Thao tác lập hóa đơn ở Finance có hiệu ứng idempotent theo `request_id` vì cơ sở dữ liệu duy trì tối đa một hóa đơn cho mỗi ID. Audit ghi thêm lần xử lý trùng để hỗ trợ truy vết. Tính chất này áp dụng cho hiệu ứng ghi hóa đơn. Nó phụ thuộc vào việc dùng lại cùng ID và ràng buộc `UNIQUE` của Finance. [RabbitMQ 3.13 · Automatic Requeueing](https://www.rabbitmq.com/docs/3.13/confirms)

## Chương 2. Phân tích, thiết kế kiến trúc và triển khai

### 2.1. Thành phần và luồng dữ liệu

Hệ thống dùng Java 17, Spring Boot 3.3.13, MySQL 8.0 và image `rabbitmq:3-management`. Mini Dashboard được phục vụ bởi Academic trên cổng 8081. Finance lắng nghe trên cổng 8082. Hai dịch vụ dùng chung máy chủ MySQL trong Compose nhưng sở hữu hai schema và tài khoản riêng. Trong mạng container, Academic gọi `http://finance-service:8082`, cả hai dịch vụ dùng `mysql:3306` và `rabbitmq:5672`. [Docker Compose](../../docker-compose.yml) · [Khởi tạo MySQL](../../mysql/init.sql) · [Cấu hình Academic](../../academic-service/src/main/resources/application.properties) · [Cấu hình Finance](../../finance-service/src/main/resources/application.properties)

| Luồng | Trình tự xử lý |
| --- | --- |
| Chung | Mini Dashboard hoặc Postman gửi yêu cầu. Academic sinh UUID khi ID để trống và lưu lần gửi qua `TuitionRequests.start()`. Finance kiểm tra tính hợp lệ trong `TuitionService.process()`. |
| SYNC | `FinanceClient.submit()` gửi REST tới Finance với timeout kết nối 2 giây và timeout đọc 5 giây. Finance trả `201` khi tạo hóa đơn hoặc `200` khi ID đã tồn tại. Academic lưu trạng thái và thời điểm phản hồi. |
| ASYNC | `TuitionProducer.publish()` gửi JSON qua RabbitMQ. Academic ghi `QUEUED` và trả `202` sau khi publish được xác nhận. `TuitionConsumer.consume()` nhận delivery và gọi `processAsync()`. |
| Giám sát | `AcademicController.overview()` ghép lịch sử, hóa đơn và audit. `academic_attempt_id` giúp liên hệ audit với từng lần gửi. Khi gọi Finance thất bại, overview vẫn trả dữ liệu Academic cùng `financeOnline=false`. |

[Sơ đồ kiến trúc](../diagrams/architecture.mmd) · [Trình tự SYNC](../diagrams/sequence_sync.mmd) · [Trình tự ASYNC](../diagrams/sequence_async.mmd) · [AcademicController.java](../../academic-service/src/main/java/demo/tuition/academic/AcademicController.java) · [FinanceClient.java](../../academic-service/src/main/java/demo/tuition/academic/FinanceClient.java) · [TuitionRequests.java](../../academic-service/src/main/java/demo/tuition/academic/TuitionRequests.java)

### 2.2. Thiết kế dữ liệu

| Schema và bảng | Cột hiện hành | Vai trò |
| --- | --- | --- |
| `academic_db.tuition_requests` | `id`, `request_id`, `student_code`, `student_name`, `course_code`, `credits`, `amount`, `mode`, `academic_status`, `http_status`, `sent_at`, `response_at`, `academic_response_ms`, `error_message` | Mỗi lần gửi có một `id`. `request_id` có chỉ mục thường để lưu được lần gửi lại cùng ID. |
| `finance_db.tuition_invoices` | `id`, `request_id`, `student_code`, `student_name`, `course_code`, `credits`, `amount`, `source_mode`, `status`, `sent_at`, `received_at`, `processed_at`, `queue_wait_ms`, `end_to_end_ms` | `uq_tuition_invoices_request_id UNIQUE (request_id)` giới hạn mỗi yêu cầu ở một hóa đơn. |
| `finance_db.message_audit_logs` | `id`, `request_id`, `academic_attempt_id`, `source_mode`, `event_type`, `detail`, `created_at` | Ghi `PROCESSED`, `DUPLICATE_IGNORED` hoặc `REJECTED_DLQ`. Thông điệp hỏng có thể thiếu thông tin định danh. |

Các mốc lưu với độ chính xác mili giây. `sent_at` do Academic ghi trước khi chuyển yêu cầu. Finance ghi `received_at` khi bắt đầu tiếp nhận và xác lập `processed_at` ngay trước thao tác ghi hóa đơn. `processed_at` là mốc của phép đo, còn ACK đến sau khi giao dịch hoàn tất. `response_at` là mốc ghi kết quả bên Academic. [Schema Academic](../../academic-service/src/main/resources/schema.sql) · [Schema Finance](../../finance-service/src/main/resources/schema.sql) · [TuitionInvoice.java](../../finance-service/src/main/java/demo/tuition/finance/TuitionInvoice.java)

Mã nghiệp vụ `request_id` có giới hạn 64 ký tự ở cả hai schema. Kiểu đối chiếu `utf8mb4_0900_bin` cho phép so sánh ID phân biệt hoa thường. Academic dùng `id` tự tăng làm ID lần gửi và dùng chỉ mục B-tree thông thường cho `request_id`. Finance dùng khóa duy nhất trên `request_id` để tránh lập hóa đơn thứ hai dù lần gửi mới đi qua chế độ khác. `academic_attempt_id` trong audit giúp Dashboard nhận diện kết quả của đúng lần gửi khi cùng một ID xuất hiện nhiều lần. Dashboard chỉ dùng mốc thời gian hóa đơn khi trạng thái là `PROCESSED` và `sentAt` của hóa đơn khớp lần gửi. [Schema Academic](../../academic-service/src/main/resources/schema.sql) · [Schema Finance](../../finance-service/src/main/resources/schema.sql) · [Ghép kết quả trong Academic](../../academic-service/src/main/java/demo/tuition/academic/AcademicController.java)

| Mốc | Thành phần ghi | Cách dùng |
| --- | --- | --- |
| `sent_at` | Academic, khi `TuitionRequests.start()` ghi lần gửi | Mốc gốc cho ba chỉ số thời gian |
| `received_at` | Finance, khi vào REST controller hoặc listener | Mốc đến Finance, gồm chờ queue ở ASYNC |
| `processed_at` | Finance, trước `saveAndFlush()` khi tạo hóa đơn | Mốc xử lý dùng để tính độ trễ đầu cuối |
| `response_at` | Academic, khi kết thúc xử lý lần gửi | Mốc để tính phản hồi Academic |

Cả hai schema lưu các mốc trên dưới dạng `DATETIME(3)`. Academic ghi và đọc theo UTC bằng `ZoneOffset.UTC`, Finance dùng `Instant` với cấu hình JDBC UTC. Phép trừ giữa hai dịch vụ phụ thuộc vào đồng hồ được đồng bộ. [Mã lưu lần gửi](../../academic-service/src/main/java/demo/tuition/academic/TuitionRequests.java) · [Cấu hình thời gian Finance](../../finance-service/src/main/resources/application.properties)

### 2.3. Topology RabbitMQ và ba đoạn mã cốt lõi

| Cấu hình | Giá trị triển khai |
| --- | --- |
| Exchange chính | `tuition.exchange`, direct và durable |
| Binding xử lý | `tuition.create` định tuyến tới `tuition.queue`, queue durable |
| Dead Letter Exchange | `tuition.dlx`, direct và durable |
| Binding dữ liệu lỗi | Queue chính đặt DLX `tuition.dlx` và dead-letter routing key `tuition.dlq`. DLX chuyển thông điệp tới queue durable `tuition.dlq`. |
| Publisher | `PERSISTENT`, confirms `correlated`, `publisher-returns=true`, `mandatory=true` |
| Consumer | `AcknowledgeMode.MANUAL`, `prefetch=1` |

**Đoạn 1. Khai báo exchange, queue và binding.** [RabbitConfig.java · tuitionTopology()](../../finance-service/src/main/java/demo/tuition/finance/RabbitConfig.java)

```java
var exchange = new DirectExchange("tuition.exchange", true, false);
var deadLetterExchange = new DirectExchange("tuition.dlx", true, false);
var deadLetterQueue = QueueBuilder.durable("tuition.dlq").build();

// A rejected message is routed through tuition.dlx to tuition.dlq.
var queue = QueueBuilder.durable("tuition.queue")
        .deadLetterExchange(deadLetterExchange.getName())
        .deadLetterRoutingKey(deadLetterQueue.getName())
        .build();

return new Declarables(exchange, deadLetterExchange, deadLetterQueue, queue,
        BindingBuilder.bind(queue).to(exchange).with("tuition.create"),
        BindingBuilder.bind(deadLetterQueue).to(deadLetterExchange).with(deadLetterQueue.getName()));
```

- Đối số thứ hai `true` của constructor `DirectExchange` bật durability. Đối số cuối `false` giữ exchange khi không còn binding.
- `QueueBuilder.durable()` khai báo hai queue bền vững. Hai lời gọi `deadLetterExchange()` và `deadLetterRoutingKey()` gắn đường đi cho thông điệp bị loại khỏi queue chính.
- `BindingBuilder.bind()` nối từng queue với direct exchange bằng khóa cụ thể. Trong cùng lớp, `rabbitListenerContainerFactory()` bật ACK thủ công và giới hạn một delivery chưa ACK cho mỗi consumer.

**Đoạn 2. Publish persistent và kiểm tra xác nhận từ broker.** [TuitionProducer.java · publish()](../../academic-service/src/main/java/demo/tuition/academic/TuitionProducer.java)

```java
    Message message = MessageBuilder.withBody(json.writeValueAsBytes(request))
            .setContentType(MessageProperties.CONTENT_TYPE_JSON)
            .setMessageId(request.requestId())
            .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
            .build();
    rabbit.send("tuition.exchange", "tuition.create", message, correlation);

    var confirm = correlation.getFuture().get(3, TimeUnit.SECONDS);
    if (!confirm.isAck() || correlation.getReturned() != null) {
        throw new AmqpException("RabbitMQ did not accept and route the message");
    }
```

- Builder mã hóa yêu cầu thành JSON, gắn `requestId` làm `messageId` và đặt `PERSISTENT`.
- `rabbit.send()` publish vào exchange với khóa `tuition.create`. `CorrelationData` dùng UUID sinh cho lần publish để ghép phản hồi từ broker.
- Producer chờ tối đa ba giây cho confirm sau lời gọi gửi. Điều kiện `!confirm.isAck() || correlation.getReturned() != null` phát hiện publish bị từ chối hoặc thông điệp bị trả về vì thiếu định tuyến. Academic chỉ ghi `QUEUED` khi producer kết thúc thành công. [Spring AMQP · Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/3.1/amqp/template.html)

**Đoạn 3. Quyết định ACK và NACK sau xử lý.** [TuitionConsumer.java · consume()](../../finance-service/src/main/java/demo/tuition/finance/TuitionConsumer.java)

```java
    tuition.processAsync(request, receivedAt);
} catch (MessageConversionException | ConstraintViolationException ex) {
    tuition.rejectAsync(requestId, attemptId, ex.getMessage());
    channel.basicNack(deliveryTag, false, false);
    return;
}

// ACK after the invoice and audit transaction commits.
channel.basicAck(deliveryTag, false);
```

- `processAsync()` gọi xử lý nghiệp vụ dùng chung với REST. Giao dịch ghi hóa đơn và audit hoàn tất trước khi listener ACK. Trường hợp trùng ID đi qua giao dịch ghi audit, giữ hóa đơn gốc.
- Khi chuyển đổi JSON hoặc kiểm tra dữ liệu gặp lỗi được bắt, `rejectAsync()` ghi audit. `basicNack(deliveryTag, false, false)` áp dụng cho một delivery và đặt `requeue=false`. Broker dùng DLX đã cấu hình.
- `basicAck(deliveryTag, false)` xác nhận một delivery hợp lệ. Đây là xác nhận chiều consumer về broker.

### 2.4. API và triển khai

| Dịch vụ | Phương thức và đường dẫn | Tác dụng |
| --- | --- | --- |
| Academic | `POST /api/academic/tuitions/sync` | Gửi REST và lưu kết quả từng lần gửi, gồm `201`, `200`, `400` hoặc `503` trong các nhánh demo. |
| Academic | `POST /api/academic/tuitions/async` | Publish thông điệp. Trả `202` khi thành công hoặc `503` khi publish thất bại. |
| Academic | `GET /api/academic/requests` | Đọc lịch sử lần gửi. |
| Academic | `GET /api/academic/overview` | Đọc lịch sử, trạng thái Finance, thời gian và audit. |
| Academic | `POST /api/academic/demo/batch` | Sinh và gửi lô theo `mode`, `count`. HTTP `200` của lô đi kèm từng `httpStatus`. |
| Academic | `POST /api/academic/finance/config` | Chuyển cấu hình `processingDelayMs` sang Finance. |
| Academic | `DELETE /api/academic/reset` | Xóa lịch sử Academic, gọi reset Finance và trả `financeReset`. |
| Finance | `POST /api/finance/tuitions` | Tạo hóa đơn `201`, gửi trùng `200`, dữ liệu không hợp lệ `400`. |
| Finance | `GET /api/finance/tuitions` | Liệt kê hóa đơn. |
| Finance | `GET /api/finance/audit-logs` | Liệt kê audit. |
| Finance | `GET /api/finance/config` | Đọc `processingDelayMs`. |
| Finance | `POST /api/finance/config` | Đặt `processingDelayMs` không âm. |
| Finance | `DELETE /api/finance/reset` | Xóa hóa đơn và audit trong giao dịch, trả `204`. |
| Finance | `GET /api/finance/health` | Trả `{"status":"UP"}`. |

[AcademicController.java](../../academic-service/src/main/java/demo/tuition/academic/AcademicController.java) · [FinanceController.java](../../finance-service/src/main/java/demo/tuition/finance/FinanceController.java)

Compose xây hai image Java bằng Dockerfile nhiều giai đoạn và dùng volume `mysql_data`, `rabbitmq_data`. Cả hai dịch vụ đợi health check của MySQL và RabbitMQ. Academic khởi động độc lập với Finance để có thể thử kịch bản Finance dừng. Hai schema được cấp quyền riêng với `mysql/init.sql`. Các cổng công bố được bind vào `127.0.0.1` cho môi trường demo trên máy chủ. [Docker Compose](../../docker-compose.yml) · [SQL khởi tạo](../../mysql/init.sql) · [Dockerfile Academic](../../academic-service/Dockerfile) · [Dockerfile Finance](../../finance-service/Dockerfile)

1. Từ thư mục gốc, chạy `docker compose up --build -d` rồi kiểm tra `docker compose ps`. Dành các cổng máy chủ theo bảng.
2. Mở Dashboard, đợi **Finance ONLINE** và kiểm tra `tuition.queue` trong RabbitMQ Management.
3. Dùng stack demo và đợi queue chính xử lý hết trước khi chọn **Reset dữ liệu demo**. Reset tác động lên các bảng cơ sở dữ liệu. Thông điệp còn chờ trong broker vẫn có thể đến Finance sau thao tác này. [Hướng dẫn tái lập](../../README.md)

| Thành phần | Điểm truy cập từ máy chạy Docker |
| --- | --- |
| Mini Dashboard / Academic API | `http://localhost:8081` |
| Finance API | `http://localhost:8082/api/finance/health` |
| RabbitMQ Management | `http://localhost:15672`, tài khoản demo `guest / guest` |
| RabbitMQ AMQP | `127.0.0.1:5672` |
| MySQL | `127.0.0.1:3307`, ánh xạ vào cổng 3306 |

## Chương 3. Kiểm thử, đo đạc và so sánh

### 3.1. Dữ liệu và cách tái lập

Bộ dữ liệu hiện có 35 hồ sơ giả lập với mã `B24DCCN901` đến `B24DCCN935`. Tên, mã và số tiền được soạn cho mục đích thử nghiệm. Có 32 dòng số tiền dương với 30 ID hợp lệ khác nhau. Cặp 901–915 dùng `sample-b24-901`, cặp 916–935 dùng `sample-b24-916`. Ba dòng lỗi là 913, 914 và 932, lần lượt có số tiền `-500000`, `0` và `-1000000`. Khi tái lập phép đo, `load_samples()` chọn mẫu số tiền dương và giữ dòng đầu của mỗi ID. `send_batch()` sinh ID mới cho từng lượt gửi. Kết quả ở mục 3.3 lấy từ lần chạy đã lưu, còn bộ mẫu mở rộng được đọc vào lần chạy tiếp theo. [Dữ liệu mẫu](../../mock-data/sample_enrollments.json) · [Mã benchmark](../../benchmark/run_benchmark.py)

Nhập collection vào Postman để chạy năm thư mục theo thứ tự các bước của từng kịch bản. Với kịch bản dừng dịch vụ, chạy request kiểm tra phục hồi sau khi đã khởi động lại broker và Finance. Dùng `python benchmark/run_benchmark.py --with-outage` từ thư mục gốc để tái lập phép thử tải và sự cố trên cùng stack demo. Khi dùng cổng khác, truyền `--academic-url`, `--finance-url` và chọn đúng stack cho các lệnh Compose mà script gọi. [Collection Postman](../../postman/topic06_collection.json)

### 3.2. Kết quả kỳ vọng và hiện trạng minh chứng

| Kịch bản | Kết quả mong đợi | Kết quả lưu được và điểm cần đối chiếu |
| --- | --- | --- |
| 01. Bình thường | SYNC ID mới trả `201` và có hóa đơn. ASYNC trả `202`, sau đó Finance ghi `PROCESSED`. | CSV tải ghi 50 phản hồi `201`, 50 phản hồi `202` và 50 hóa đơn cho mỗi chế độ. Minh chứng từng thao tác trên Dashboard hoặc Postman được bổ sung ở mục 01. |
| 02. Dừng Finance, khởi động lại RabbitMQ, bật Finance | 5 SYNC lỗi. 5 ASYNC được tiếp nhận và được xử lý khi Finance trở lại. | CSV ghi 5 SYNC `503` và 0/5 hóa đơn. 5 ASYNC `202` và 5/5 hóa đơn. Ảnh cột Ready trước và sau khi khởi động lại broker cần được chèn ở mục 02. |
| 03. Tải 50 request mỗi chế độ với delay 300 ms | Finance nhận đủ yêu cầu. Phản hồi Academic và hoàn tất Finance có thể ở các mốc khác nhau. | CSV ghi 50/50 hóa đơn cho cả hai chế độ. Bảng thời gian ở mục 3.3. |
| 04. Gửi lại cùng `request_id` | Lần đầu tạo hóa đơn. Lần gây trùng giữ hóa đơn gốc và ghi `DUPLICATE_IGNORED`. | Collection có kiểm tra `201`, `200`, số hóa đơn và số tiền gốc. Benchmark dùng ID mới cho từng request. Chèn kết quả chạy collection và audit của cùng ID ở mục 04. |
| 05. Số tiền lỗi `amount <= 0` | REST báo `400`. ASYNC báo `202` khi đã publish, sau đó Finance ghi `REJECTED_DLQ`, queue lỗi nhận thông điệp và Finance không tạo hóa đơn. | Collection có kiểm tra REST với `-500000`, publish ASYNC và audit lỗi. Mẫu số tiền bằng 0 dùng để kiểm tra giá trị biên. Chèn audit và số Ready trước/sau ở mục 05. |

**01 · Hoạt động bình thường.** Đặt delay về 0, dùng dữ liệu mẫu và để trống Request ID để có ID mới. Bấm **Gửi Đồng bộ (REST)** rồi **Gửi Bất đồng bộ (RabbitMQ)**. Đối chiếu `COMPLETED / PROCESSED` và `QUEUED / PROCESSED` sau khi Finance xử lý. Có thể quan sát `WAITING` nếu dashboard cập nhật trước khi hóa đơn xuất hiện.

[CHÈN ẢNH MINH CHỨNG: Dashboard có một dòng SYNC và một dòng ASYNC đã PROCESSED, kèm Postman 201 và 202 của hai yêu cầu]

**02 · Finance dừng và phục hồi.**

1. Đợi queue chính trống. Chạy `docker compose stop finance-service` và chờ Dashboard báo **OFFLINE**.
2. Bấm **Gửi 5 yêu cầu (Sync)** và **Gửi 5 yêu cầu (Async)**. Ở RabbitMQ Management, mở **Queues and Streams → tuition.queue** và ghi nhận Ready = 5.
3. Giữ Finance dừng. Chạy `docker compose restart rabbitmq`, đợi Management mở lại rồi kiểm tra Ready vẫn là 5.
4. Chạy `docker compose start finance-service`. Đợi Dashboard **ONLINE** và xác nhận năm nhánh ASYNC chuyển sang `PROCESSED` ở Finance. Đối chiếu năm nhánh SYNC `FAILED` với danh sách hóa đơn.

[CHÈN ẢNH MINH CHỨNG: Dashboard OFFLINE cùng các dòng FAILED và WAITING]

[CHÈN ẢNH MINH CHỨNG: RabbitMQ tuition.queue Ready = 5 trước và sau docker compose restart rabbitmq, khi Finance vẫn dừng]

[CHÈN ẢNH MINH CHỨNG: Dashboard ONLINE sau phục hồi với năm yêu cầu ASYNC đã PROCESSED]

**03 · Thử tải.** Script reset dữ liệu trước mỗi lượt đo tải, đặt delay 300 ms và gửi 50 yêu cầu mỗi chế độ với tối đa 20 worker đồng thời. Script đối chiếu hóa đơn, đặt lại delay về 0 trước kịch bản sự cố và xuất báo cáo sau các lượt chạy. Khi trình diễn nhanh có thể đặt delay 300 ms và gửi hai lô năm yêu cầu trên Dashboard để quan sát thời gian phản hồi và hàng đợi. Dùng kết quả script cho phép đo 50 yêu cầu.

[CHÈN ẢNH MINH CHỨNG: Terminal chạy benchmark và bảng kết quả với số lần gửi, thời gian và tỷ lệ thiếu hóa đơn]

**04 · Idempotency.** Với dữ liệu mẫu, gửi 901 rồi 915 và gửi 916 rồi 935. Đối chiếu theo đúng `request_id` và chỉ dùng các ID chưa có hóa đơn trước khi thử. Hai dòng dùng lại ID có hồ sơ và số tiền khác dòng gốc, nên kiểm tra cả dữ liệu giữ lại. Chạy ba request trong thư mục Postman **04. Idempotency (Send same requestId twice)**. Request đầu tạo hóa đơn với ID mới. Request sau đổi số tiền và dùng lại ID. Request cuối xác nhận Finance chỉ trả một hóa đơn và số tiền vẫn là giá trị gốc. Có thể kiểm tra thêm audit `DUPLICATE_IGNORED` trên Dashboard.

[CHÈN ẢNH MINH CHỨNG: Postman hiển thị 201, 200 và phép kiểm tra một hóa đơn giữ số tiền gốc, kèm Dashboard có audit DUPLICATE_IGNORED]

**05 · Dữ liệu lỗi.** Ghi số Ready của `tuition.dlq`. Bấm **Test Dữ liệu lỗi vào DLQ (amount = -500000)** hoặc gửi request ASYNC trong thư mục Postman 05. Chờ audit `REJECTED_DLQ` và kiểm tra Ready tăng một. Gửi lần lượt ba dòng 913, 914 và 932 qua ASYNC để kiểm tra hai giá trị âm và giá trị biên bằng 0. Đối chiếu từng ID trong audit và xác nhận Ready tăng thêm một cho mỗi thông điệp được đưa vào DLQ. Request REST lỗi trong cùng thư mục Postman trả `400`.

[CHÈN ẢNH MINH CHỨNG: Postman 400 cho REST và 202 cho ASYNC, audit REJECTED_DLQ trên Dashboard và số Ready của tuition.dlq trước/sau]

### 3.3. Phép đo định lượng

Script ghép hóa đơn bằng cả `request_id` và chế độ `sourceMode`, chỉ ghi nhận hóa đơn `PROCESSED`. `Success Rate` đo kết quả gửi ở Academic. Điều kiện là `COMPLETED` kèm HTTP `200` hoặc `201` với SYNC, `QUEUED` kèm HTTP `202` với ASYNC. `Data Loss Rate` là tỷ lệ ID còn thiếu hóa đơn khi kết thúc quan sát. Polling có giới hạn mặc định 90 giây. Ở lượt sự cố, script đợi các ID ASYNC rồi đối chiếu cả hai chế độ. P95 lấy theo nearest rank, vị trí làm tròn lên của 95% số mẫu.

- **Academic Response Time** = `response_at − sent_at`. Các giá trị ở bảng lấy từ `academic_response_ms`, khác với phép bấm giờ client trong cột CSV `client_response_ms`.
- **Queue Wait Time** = `received_at − sent_at`. Với SYNC, đây là thời gian từ lúc Academic ghi mốc gửi đến lúc Finance nhận REST, gồm các bước trước khi gửi và độ trễ chuyển giao. Với ASYNC, giá trị gồm cả thời gian chờ ở broker.
- **End-to-End Time** = `processed_at − sent_at`. Phép đo kết thúc tại mốc Finance xác lập trước khi lưu hóa đơn. Chỉ hóa đơn đã quan sát được có số liệu Queue Wait và End-to-End.

| Phép thử | Mode | Số gửi | Hóa đơn | Gửi thành công | Thiếu hóa đơn | Academic TB (ms) | Academic P95 (ms) | Academic max (ms) | Chờ TB (ms) | End-to-End TB (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Load | SYNC | 50 | 50 | 100,00% | 0,00% | 638,92 | 959,00 | 962,00 | 114,44 | 553,74 |
| Load | ASYNC | 50 | 50 | 100,00% | 0,00% | 174,96 | 356,00 | 356,00 | 6707,06 | 7012,70 |
| Outage | SYNC | 5 | 0 | 0,00% | 100,00% | 24,20 | 26,00 | 26,00 | — | — |
| Outage | ASYNC | 5 | 5 | 100,00% | 0,00% | 38,00 | 44,00 | 44,00 | 29431,20 | 29487,20 |

Dấu gạch ngang biểu thị không có hóa đơn để đo. Bảng lấy từ các tệp benchmark hiện hành, với số liệu đối chiếu trên 110 dòng chi tiết có ID riêng. [Bảng tổng hợp Markdown](../../benchmark/results/benchmark_summary.md) · [CSV tổng hợp](../../benchmark/results/benchmark_summary.csv) · [CSV chi tiết](../../benchmark/results/benchmark_details.csv)

![Biểu đồ độ trễ phản hồi và xử lý khi có tải](charts/chart_response_latency.png)

*Hình 1. Phản hồi Academic trung bình và P95, cùng thời gian đầu cuối trung bình. Hai ô biểu đồ dùng hai thang tuyến tính theo mili giây.*

![Biểu đồ thành công khi gửi và tỷ lệ thiếu hóa đơn khi gián đoạn](charts/chart_fault_tolerance.png)

*Hình 2. Tỷ lệ gửi thành công và tỷ lệ thiếu hóa đơn tại cuối cửa sổ quan sát của phép thử gián đoạn.*

**Phản hồi Academic.** Ở tải 50 request, ASYNC phản hồi trung bình 174,96 ms, giảm 463,96 ms, tương đương 72,62% so với 638,92 ms ở SYNC. P95 tương ứng 356,00 ms và 959,00 ms. ASYNC chờ kết quả publish từ broker, còn SYNC chờ giao dịch Finance và đường phản hồi HTTP. Khoảng cách giữa trung bình và P95 cho thấy một phần yêu cầu có độ trễ cao hơn mức trung bình trong đợt tải này.

**Hàng đợi và End-to-End.** ASYNC chờ trung bình 6707,06 ms trên tổng 7012,70 ms, chiếm khoảng 95,64% thời gian nghiệp vụ được đo. Đầu cuối trung bình của ASYNC cao khoảng 12,66 lần SYNC trong cấu hình này. Hiệu số giữa hai giá trị là 305,64 ms, gần delay 300 ms. Với một consumer và `prefetch=1`, luồng dữ liệu rời queue theo tiến độ xử lý từng delivery. Lô publish có thể vào queue nhanh hơn tốc độ Finance xử lý, tạo backlog. SYNC có thể xử lý nhiều lời gọi HTTP đang hoạt động đồng thời. Phần chờ 114,44 ms của SYNC là chuyển giao đến đầu xử lý Finance, còn 553,74 ms là toàn bộ thời gian đo đến mốc xử lý. Chênh lệch 439,30 ms giữa hai đại lượng gồm phần xử lý Finance, trong đó có delay cấu hình và thời gian do thực thi dưới tải. Lần chạy chưa tách riêng thời gian của từng tài nguyên như CPU hoặc kết nối cơ sở dữ liệu.

**Sự cố.** Năm lần gửi SYNC đều thất bại với HTTP `503`. Trung bình 24,20 ms là thời gian nhận lỗi kết nối của lượt chạy này. Năm ASYNC nhận `202` và đủ hóa đơn sau phục hồi. Queue Wait trung bình 29431,20 ms gần bằng End-to-End 29487,20 ms vì phần lớn thời gian nằm ở việc chờ broker khởi động lại và Finance tiếp tục nhận delivery. Trong luồng script, delay được trả về 0 trước kịch bản này. Tỷ lệ thiếu hóa đơn quan sát được là 100% cho SYNC và 0% cho ASYNC trong phép thử sự cố cụ thể.

**Tại sao hai chỉ số xếp hạng ngược nhau.** `response_at` của SYNC đến sau khi Finance phản hồi và qua đường về tới Academic, trong khi `processed_at` ở gần thao tác ghi trong Finance. Điều này giải thích tại sao 638,92 ms phản hồi Academic của SYNC lớn hơn 553,74 ms đến mốc xử lý. Ở ASYNC, `response_at` đợi xác nhận publish, còn `processed_at` phụ thuộc thời điểm consumer nhận và xử lý. Các số trung bình mô tả từng mốc trên cùng nhóm mẫu. Khi so hiệu năng giữa hai đường, cần giữ nguyên định nghĩa mốc, số worker và độ trễ Finance. [Mã ghi thời gian Academic](../../academic-service/src/main/java/demo/tuition/academic/TuitionRequests.java) · [Mã tính thời gian Finance](../../finance-service/src/main/java/demo/tuition/finance/TuitionInvoice.java)

### 3.4. So sánh và thảo luận kỹ thuật

| Tiêu chí | SYNC qua REST | ASYNC qua RabbitMQ |
| --- | --- | --- |
| Ý nghĩa phản hồi | HTTP `201` cho hóa đơn mới, `200` cho yêu cầu trùng | HTTP `202` cho publish đã được broker xác nhận |
| Phản hồi Academic khi tải | TB 638,92 ms, P95 959,00 ms | TB 174,96 ms, P95 356,00 ms |
| Hoàn tất tại Finance khi tải | End-to-End TB 553,74 ms | End-to-End TB 7012,70 ms |
| Finance dừng trong demo | 0/5 hóa đơn và 5 lần báo lỗi | 5/5 hóa đơn sau phục hồi và 5 lần tiếp nhận thành công |
| Phụ thuộc và vận hành | Phụ thuộc vào khả năng Finance phản hồi trong giới hạn timeout | Phụ thuộc broker để tiếp nhận, cần giám sát backlog, ACK và DLQ |
| Phù hợp | Tác vụ cần kết quả tức thời, thời gian xử lý dự đoán được | Tác vụ chấp nhận hoàn tất sau, cần giữ tải đột biến hoặc xử lý khi dịch vụ khôi phục |

**Crash trước ACK.** Nếu consumer dừng trước khi commit, giao dịch chưa hoàn tất có thể rollback. Sau khi kênh đóng, broker có thể giao lại delivery chưa ACK. Nếu crash xảy ra sau commit và trước ACK, lần giao lại gặp hóa đơn gốc. `TuitionService.process()` tra bằng `existsByRequestId()` và dựa vào ràng buộc `UNIQUE` khi các lượt ghi cạnh tranh. Nhánh `DataIntegrityViolationException` đọc lại hóa đơn theo ID trong giao dịch sau khi lượt chèn thất bại rollback. `duplicate()` ghi `DUPLICATE_IGNORED`. Kết quả nghiệp vụ ổn định ở một hóa đơn, dù số lần giao và số sự kiện audit có thể lớn hơn một. [TuitionService.java](../../finance-service/src/main/java/demo/tuition/finance/TuitionService.java) · [RabbitMQ 3.13 · Automatic Requeueing](https://www.rabbitmq.com/docs/3.13/confirms)

Một tình huống cạnh tranh có thể phát sinh khi hai đường REST và RabbitMQ cùng nhận một ID. Cả hai có thể đọc thấy chưa có hóa đơn trước khi bên kia commit. Nếu chỉ dựa vào `existsByRequestId()`, phép kiểm tra và chèn bị tách theo thời gian. `saveAndFlush()` đưa thao tác ghi xuống MySQL trong giao dịch, và `UNIQUE` chọn một kết quả ghi thành công. Sau rollback, Finance đọc hóa đơn gốc trong giao dịch kế tiếp rồi ghi audit trùng. Khi lần đọc đó không tìm thấy hóa đơn, mã phát lại ngoại lệ ghi dữ liệu để giữ lỗi gốc. [Giao dịch và nhánh xử lý trùng](../../finance-service/src/main/java/demo/tuition/finance/TuitionService.java)

**Đánh đổi khi chọn luồng.** Chọn SYNC khi bước hiện tại cần ngay kết quả tạo hóa đơn để tiếp tục. Đặt timeout và dùng lại cùng ID nếu phía gọi quyết định thử lại, vì timeout sau khi Finance đã commit vẫn có thể xảy ra. Chọn ASYNC khi có thể báo tiếp nhận trước và cập nhật kết quả nghiệp vụ sau. Trong trường hợp này, cần đo cả độ tuổi thông điệp chờ và thời gian hoàn tất. Tăng số consumer hoặc prefetch là hướng thử nghiệm riêng vì có thể thay đổi thứ tự hoàn tất, mức tải cơ sở dữ liệu và lượng delivery chưa ACK.

## Chương 4. Kết luận, hướng phát triển và tài liệu tham khảo

### 4.1. Kết luận và giới hạn

Hai luồng cùng tạo được 50/50 hóa đơn ở phép thử tải. ASYNC phản hồi nhanh hơn ở Academic trong phép đo đã lưu và có thời gian hoàn tất trung bình cao hơn do backlog. Kịch bản Finance dừng cho thấy cả năm thông điệp ASYNC đã nhận được xử lý sau chuỗi khởi động lại, còn năm lần SYNC báo lỗi và không có hóa đơn trong đợt quan sát.

Demo chạy trên một stack Compose, một broker RabbitMQ và cùng một máy chủ MySQL cho hai schema. Lượt thử khởi động lại đo khả năng phục hồi khi volume còn nguyên. Các kết quả trên chưa bao quát mất ổ đĩa, mất volume, lỗi nhiều nút hoặc SLA ngoài môi trường demo. `TuitionRequests.start()` và publish là hai thao tác riêng, nên cửa sổ dừng tiến trình giữa hai thao tác vẫn tồn tại. Mốc đo tuyệt đối giữa các dịch vụ cũng phụ thuộc vào đồng hồ môi trường chạy. Kết quả được trình bày theo một lượt benchmark lưu trong repo, với delay mô phỏng 300 ms ở phép đo tải. Để đánh giá tính ổn định có thể lặp nhiều lượt với cùng cấu hình, rồi thay đổi số worker và số consumer từng yếu tố một.

### 4.2. Hướng phát triển

- **Transactional Outbox.** Ghi lần gửi và bản ghi outbox trong cùng giao dịch Academic. Dùng tiến trình relay để publish theo confirm, thử lại và giữ `requestId` ổn định. Finance tiếp tục kiểm soát trùng ID. [Spring · Transactional Outbox Pattern](https://spring.io/blog/2023/10/24/a-use-case-for-transactions-adapting-to-transactional-outbox-pattern/)
- **RabbitMQ Cluster và Quorum Queue.** Thử cơ chế sao chép hàng đợi trên nhiều nút và kiểm tra mất một nút trong cụm. Dùng phép thử lỗi riêng để đánh giá xác nhận publish và đường dead-letter khi đích gặp sự cố. [RabbitMQ 3.13 · Quorum Queues](https://www.rabbitmq.com/docs/3.13/quorum-queues)
- **Distributed Tracing.** Truyền trace context qua HTTP và header AMQP. Liên hệ trace với `requestId` và `academic_attempt_id` để tách độ trễ publish, chờ queue và giao dịch SQL.

### 4.3. Công cụ AI hỗ trợ

Công cụ AI được dùng để hỗ trợ mã khung, cấu hình, gỡ lỗi, biên soạn tài liệu và dựng biểu đồ. Nội dung kỹ thuật được đối chiếu với mã nguồn, schema, cấu hình và CSV benchmark của nhóm. Minh chứng ở các vị trí chèn ảnh được bổ sung từ lượt chạy kiểm thử của nhóm.

### 4.4. Tài liệu tham khảo

1. RabbitMQ, *Queues*, *Consumer Acknowledgements and Publisher Confirms* và *Dead Letter Exchanges*. [Queues](https://www.rabbitmq.com/docs/3.13/queues) · [Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/3.13/confirms) · [Dead Letter Exchanges](https://www.rabbitmq.com/docs/3.13/dlx)
2. Spring AMQP, *Reference Documentation*, mục *AmqpTemplate* về correlated publisher confirms và returns. [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) · [AmqpTemplate](https://docs.spring.io/spring-amqp/reference/3.1/amqp/template.html)
3. Gregor Hohpe và Bobby Woolf, *Enterprise Integration Patterns: Designing, Building, and Deploying Messaging Solutions*. [Trang của các tác giả](https://www.enterpriseintegrationpatterns.com/)
4. Martin Kleppmann, *Designing Data-Intensive Applications*, O’Reilly Media, 2017. [Ấn bản tham chiếu](https://www.oreilly.com/library/view/designing-data-intensive-applications/9781491903063/)
