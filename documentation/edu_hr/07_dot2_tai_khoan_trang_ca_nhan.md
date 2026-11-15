# Đợt 2 – Tài khoản và Trang cá nhân

## Phạm vi đã làm
| Hạng mục | File / cơ chế |
|---|---|
| Cấp/liên kết tài khoản theo loại nhân sự | `wizard/grant_user_wizard.py` (`edu.hr.grant.user.wizard`, `edu.hr.grant.user.line`), menu **Nhập dữ liệu → 3. Cấp tài khoản** |
| Trang cá nhân (Hồ sơ / Quá trình / Bảng lương mẫu) | `models/personal_view.py` (`edu.hr.personal.view`, TransientModel), `views/personal_view_views.xml`, menu **Thông tin cá nhân** |
| Đổi mật khẩu | nút **Đổi mật khẩu** trên Trang cá nhân → `change.password.wizard` chuẩn (yêu cầu mật khẩu cũ) |
| Chặn nhân sự tự sửa hồ sơ | `models/res_users.py`: loại `work_email`, địa chỉ, ngân hàng, `barcode`, `pin` khỏi `_self_accessible_fields` |

## Cấp tài khoản
- Trang thái: chọn nhân sự → **Chuẩn bị danh sách** (xem trước) → **Cấp tài khoản**.
- Login = email công việc (lowercase). Mật khẩu **ngẫu nhiên 20 ký tự**, không hiển thị; gửi email mời qua `action_reset_password` (nếu SMTP chưa cấu hình, lỗi bị nuốt để không chặn).
- Nhóm quyền **chỉ từ whitelist**: `base.group_user` + `group_edu_hr_lecturer` (nếu `is_lecturer`) + `group_edu_hr_staff` (nếu `is_staff`). Không bao giờ gán `base.group_system`, `group_erp_manager`, OpenEduCat Manager, `group_edu_hr_manager`.
- **Bỏ qua**: đã có tài khoản; **từ chối**: Tạm nghỉ / Đã nghỉ việc / Đã nghỉ hưu; thiếu email; email đã là login của tài khoản khác.
- **Liên kết tài khoản có sẵn** chỉ khi người phụ trách chọn thủ công từng dòng; không tự liên kết theo email trùng; từ chối nếu tài khoản đã gắn nhân sự khác.
- Một hồ sơ ↔ một tài khoản (ràng buộc chuẩn `unique(user_id, company_id)` của Odoo).

## Trang cá nhân
- Xác định nhân sự **từ phiên đăng nhập phía máy chủ** (`env.user.employee_id`), luôn bằng `sudo` nhưng chỉ đọc bản ghi của chính mình; mọi giá trị client gửi lên (kể cả `staff_code`, `employee_id`, `name`) đều **bị bỏ qua** (`create()` luôn dựng lại từ `default_get`).
- Trả **danh sách trường whitelist** (không trả ngân hàng, giấy tờ, phụ cấp, kỷ luật…).
- Tab:
  - **Hồ sơ**: mã nhân sự, số hiệu công chức, họ tên, tên gọi khác, giới tính, ngày sinh, nơi sinh, quê quán, dân tộc, quốc tịch, CCCD, chiều cao, cân nặng, sức khỏe, nhóm máu, liên hệ, đơn vị, khoa, chức danh, chức vụ, loại nhân sự, trạng thái.
  - **Quá trình**: thông báo đang xây dựng (Đợt 3).
  - **Bảng lương**: bảng **MINH HỌA** cố định, không lấy dữ liệu thật, chưa tính lương/chọn kỳ/in/công bố.
- Người dùng không có hồ sơ liên kết → `AccessError` ("Tài khoản của bạn chưa được liên kết với hồ sơ nhân sự").
- Nút **Đổi mật khẩu**: mở wizard chuẩn Odoo, chỉ đổi mật khẩu của chính mình.

## Phân quyền thêm
- `edu.hr.personal.view`: ACL cho `base.group_user` (transient, mỗi người chỉ dùng được theo phiên).
- `edu.hr.grant.user.wizard` / `.line`: chỉ `group_edu_hr_manager`; mọi method kiểm `has_group` ở server.
- Menu "Thông tin cá nhân" chỉ cho nhóm Giảng viên/Chuyên viên; menu "Nhân sự trường" giữ nguyên chỉ cho Phụ trách nhân sự.

## Hạn chế đã biết
- Chưa phải OWL client action như ảnh minh hoạ: dùng form/tab chuẩn Odoo 19 (đủ tab, chỉ đọc, tiếng Việt). Giao diện trong ảnh có menu trái riêng (KPIs, Chấm công, E-Office, UIS) — các mục đó **không thuộc edu_hr** và chưa được xây dựng.
- Tông màu navy/xanh dương chưa áp dụng (dùng theme mặc định); chưa có file SCSS tùy biến.
- Chưa có tab "Thông tin lương / Trình độ chuyên môn / Hợp đồng lao động / Quan hệ gia đình / Giấy tờ hồ sơ" như trong ảnh — thuộc Đợt 3 cùng 8 quá trình và sơ yếu lý lịch.
- Chưa duyệt giao diện bằng mắt; đã kiểm chứng qua HTTP/JSON-RPC (31/31) và test tự động.
