GHI CHÚ CHẠY LẠI README – Bùi Thị Thái An
Máy: Windows 11, Docker Desktop 4.101.0. Ngày chạy: 03–04/12/2026.

KẾT QUẢ
README chạy đúng cả 5 kịch bản 01–05. Mọi request trong bộ Postman đều PASSED.
Ảnh minh chứng nằm trong thư mục KiemThu_Postman_An (xem DanhSach_MinhChung.txt).

ĐỀ XUẤT BỔ SUNG VÀO README
1. Windows cần cài WSL trước khi dùng Docker Desktop: chạy "wsl --install"
   bằng PowerShell quyền Administrator, rồi khởi động lại máy. Nếu không,
   Docker Desktop báo "WSL not installed".
2. Sau khi tắt máy, chỉ cần "docker compose up -d" (không cần --build).
3. Kịch bản 02: nên bấm Reset dữ liệu demo khi Finance còn ONLINE.
   Reset lúc Finance đã dừng chỉ xóa được dữ liệu Academic, các dòng cũ còn
   lại sẽ hiện WAITING gây hiểu nhầm.
4. Kịch bản 02: lần gọi SYNC đầu tiên khi Finance dừng mất khoảng 4 giây mới
   báo lỗi (tra tên finance-service trong mạng Docker), các lần sau khoảng 10 ms.
5. Postman bản mới tự gợi ý "Apply" để AI sửa test hoặc thêm mô tả. Nên bấm
   Decline để giữ nguyên collection.
6. Kịch bản 05: lỗi 400 của luồng SYNC không được ghi vào audit Finance;
   chỉ luồng ASYNC có sự kiện REJECTED_DLQ.

SỐ LIỆU ĐÁNG CHÚ Ý (dùng cho Chương 3)
- Kịch bản 02: 5 yêu cầu ASYNC chờ trong queue khoảng 618.000 ms (~10 phút)
  trong lúc Finance dừng, vẫn còn sau khi RabbitMQ khởi động lại, và đều có
  hóa đơn khi Finance chạy lại. 5 yêu cầu SYNC thất bại, không có hóa đơn.
- Kịch bản 03 (Finance trễ 300 ms): phản hồi Academic SYNC 326–344 ms,
  ASYNC 11–24 ms; chờ queue ASYNC tăng dần 21 → 312 → 621 → 925 → 1233 ms.
