# Câu hỏi còn mở và điểm chưa xác minh

## Cần bạn chốt (kèm đề xuất đang áp dụng)
| # | Câu hỏi | Đề xuất / đang áp dụng |
|---|---|---|
| O1 | **Sơ yếu lý lịch**: danh sách trường ("ảnh ghi chú") — câu trả lời đã gửi bị trùng với câu hỏi khác | Chưa làm; cần bạn gửi ảnh ghi chú |
| O2 | Excel đơn vị đầy đủ (từ dòng 21) và file nhân sự `.xlsx` gốc | Đang dùng file dựng lại; loại Ban/Trung tâm/Bộ môn và nhóm "Hỗ trợ" là suy ra |
| O3 | Tạm nghỉ và quay lại làm việc | Đã chốt đổi trạng thái trực tiếp trên hồ sơ. Khi tạm nghỉ, tài khoản tiếp tục truy cập theo quyền hiện có. Khi đi làm lại, chọn **Đang công tác**. |
| O4 | Xác nhận D8 (nhóm quyền không tự đổi theo kiêm nhiệm) ghi đè trả lời vòng 1; quy tắc hiển thị trang ở Đợt 2 | Trang hiển thị khi có **cả cờ role lẫn nhóm quyền**; lệch thì cảnh báo người phụ trách |
| O5 | Trường riêng của Chuyên viên và nội dung khác nhau giữa trang Giảng viên/Chuyên viên | Đợt 2 |
| O6 | "Số hiệu" trong WF có phải mã nhân sự? | Giả định đúng; số hiệu công chức là trường riêng; tìm kiếm chấp nhận cả hai |
| O7 | Quy tắc sinh mã khi thiếu; ký hiệu xóa dữ liệu; ô mã dạng số | Số lớn nhất + 1 (≥ 4 chữ số); `[XOA]`; ô số báo lỗi |
| O8 | Nhân sự có xem lịch sử chỉnh sửa của mình không | Không; chỉ người phụ trách |
| O9 | "Thông tin công tác" làm tách giai đoạn gồm gì | Đơn vị, chức danh, chức vụ; không gồm lương/hợp đồng |
| O10 | Ai xem chiều cao/cân nặng/sức khỏe/nhóm máu/MST | Chỉ bản thân + người phụ trách |

## Chưa xác minh
- U1: Trạng thái cài đặt thật trong DB `odoo_education` (chưa truy cập; DB thật không bị đụng). Câu SELECT chỉ đọc để bạn tự chạy: `SELECT name, state FROM ir_module_module WHERE name LIKE 'openeducat%' OR name = 'hr';`
- U2: Cấu hình SMTP/`ir.mail_server` của hệ thống thật (log cũ có dấu hiệu lỗi kết nối SMTP) — cần trước Đợt 2.
- U5: Hành vi `hr.employee.public` với trường mới đã kiểm: không lộ (xem test_security). Phần còn lại chưa phát sinh.
- Giao diện trên trình duyệt thật: chỉ kiểm tra dựng view và luồng RPC phía máy chủ; chưa có công cụ kiểm bằng mắt trong phiên làm việc này.
- OpenEduCat thật chạy từ bản copy trong `C:\Program Files\Odoo 19.0.20261102\server\odoo\addons`; `addons_path` thật chưa có `dev_addons` → khi triển khai thật phải bổ sung (sau khi bạn duyệt).

## Rủi ro đã biết
Xem [03_phan_quyen.md](03_phan_quyen.md) mục "Rủi ro đã biết". Ngoài ra: mật khẩu DB đang nằm dạng văn bản trong `backups\odoo.conf.backup` (đã báo trước, nên đổi mật khẩu và đưa bản sao lưu ra ngoài thư mục dự án).
