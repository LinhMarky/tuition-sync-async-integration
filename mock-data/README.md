# Dữ liệu học phí giả lập

`sample_enrollments.json` có 35 hồ sơ hư cấu với mã `B24DCCN901` đến `B24DCCN935`. Mỗi phần tử là nội dung cho `POST /api/academic/tuitions/sync` hoặc `POST /api/academic/tuitions/async`.

| Trường | Kiểu | Ví dụ |
| --- | --- | --- |
| `requestId` | Chuỗi tối đa 64 ký tự | `sample-b24-901` |
| `studentCode` | Chuỗi | `B24DCCN901` |
| `studentName` | Chuỗi | Nguyễn Hoài An |
| `courseCode` | Chuỗi | `INT1307` |
| `credits` | Số nguyên | `2` |
| `amount` | Số tiền VND, tối đa hai chữ số thập phân | `1000000` |

- **Hoạt động bình thường.** Có 32 dòng số tiền dương với 30 `requestId` khác nhau.
- **DLQ.** Gửi 913 (`-500000`), 914 (`0`) và 932 (`-1000000`) qua ASYNC. Đối chiếu audit `REJECTED_DLQ` theo ID và số Ready của `tuition.dlq`.
- **Idempotency.** Gửi dòng 901 trước 915 để thử `sample-b24-901`, rồi gửi dòng 916 trước 935 để thử `sample-b24-916`. Finance giữ hóa đơn của lần xử lý đầu và ghi `DUPLICATE_IGNORED` cho lần gửi lại.

Để mở rộng bộ mẫu, thêm mã hư cấu từ `B24DCCN936` và dùng ID mới cho các dòng bình thường. Benchmark chọn các dòng số tiền dương, giữ dòng đầu của mỗi ID mẫu và tạo ID mới cho từng yêu cầu khi gửi. [Mã benchmark](../benchmark/run_benchmark.py)
