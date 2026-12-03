# Tổ chức và thiết kế dữ liệu

## Cây đơn vị (theo sơ đồ tổ chức và Excel đơn vị)
```
TRUONG (Ban giám hiệu Trường)
├── 13 Khoa + 1 Viện (Sư phạm kỹ thuật)           nhóm hiển thị: Đào tạo
│     └── Bộ môn (mới có 5 bộ môn của Khoa Kinh tế)
├── 16 Phòng / Ban / Thư viện / Trạm Y tế          nhóm hiển thị: Chức năng
└── 12 Trung tâm & đơn vị hỗ trợ (phẳng)           nhóm hiển thị: Hỗ trợ (suy ra)
```
- Các Phòng và Trung tâm là con trực tiếp của Trường, **không** nối cấp trên–dưới với nhau.
- Thư ký khoa thuộc khoa (không thuộc bộ môn). "Ô gộp lãnh đạo" không hàm ý thẩm quyền ngang nhau.
- Chỉ thấy 20/≈43 dòng của Excel đơn vị; loại Ban/Trung tâm/Bộ môn và nhóm "Hỗ trợ" là suy ra từ sơ đồ.

## Nguồn dữ liệu gốc
| Dữ liệu | Model / trường | Ghi chú |
|---|---|---|
| Đơn vị | `hr.department` + `unit_code` (duy nhất), `unit_type_id`, `display_group_id`, `faculty_id` | `faculty_id` tự suy ra từ cây (khoa/viện chính nó, hoặc khoa/viện gần nhất phía trên); lưu trữ, cập nhật đệ quy |
| Loại đơn vị | `edu.hr.unit.type` (`is_faculty`) | Seed: Trường, Khoa, Viện, Bộ môn, Phòng, Ban, Trung tâm |
| Hồ sơ | `hr.employee` | Một hồ sơ duy nhất; không tạo model hồ sơ riêng |
| Công tác chính | `hr.version.department_id`, `job_id` (qua `hr.employee`) | Điều chuyển tạo version mới (Đợt 3) |
| Mã nhân sự | `staff_code` (duy nhất) | Giữ nguyên nếu Excel có; thiếu thì tự sinh |
| Số hiệu công chức | `civil_servant_no` (duy nhất nếu có) | Trường riêng |
| Loại nhân sự | `is_lecturer`, `is_staff`, `staff_role` (tính) | Lưu trên hồ sơ, độc lập với nhóm quyền |
| Trạng thái | `work_status`, `work_status_date`, `work_status_reason` + `edu.hr.status.log` | Đã nghỉ việc/hưu: lưu trữ hồ sơ (archive), vẫn tra cứu bằng bộ lọc "Đã lưu trữ" |
| Nhật ký thay đổi | `edu.hr.audit.log` | Chỉ ghi bằng mã, không sửa/xóa được qua giao diện |
| Danh mục cá nhân | `edu.hr.ethnicity`, `religion`, `degree`, `academic.rank`, `lecturer.type` | Tự tạo khi file Excel gặp giá trị mới |

Giới tính (`sex`) và CCCD (`identification_id`) nằm ở `hr.version` của Odoo 19 (có lịch sử theo ngày hiệu lực). Địa chỉ thường trú lưu ở `private_street`, điện thoại ở `private_phone`.

## Trạng thái công tác
Đang công tác · Tạm nghỉ · Đã nghỉ việc · Đã nghỉ hưu — tách khỏi hợp đồng/thử việc/viên chức/đăng nhập.
- Nghỉ việc/hưu: bắt buộc ngày hiệu lực và lý do → ghi `departure_date`, `departure_reason_id` chuẩn của Odoo → lưu trữ hồ sơ.
- Quay lại Đang công tác: khôi phục hồ sơ (Odoo xóa các trường nghỉ việc; lịch sử vẫn nằm trong `edu.hr.status.log`).
- Ngày hiệu lực trạng thái ở tương lai bị từ chối (cần engine của Đợt 3).
- Chính sách khóa tài khoản: thuộc Đợt 2 (đề xuất: khóa vào ngày hiệu lực khi nghỉ việc/hưu, sau xác nhận).

## Ánh xạ cột Excel nhân sự → trường
| Cột Excel | Trường |
|---|---|
| Mã nhân sự | `staff_code` |
| Họ và tên | `name` |
| Email | `work_email` (khóa đăng nhập ở Đợt 2) |
| Mã đơn vị / Khoa / Bộ môn | `department_id` (xem quy tắc D5) |
| Giảng viên (1/0), Chuyên viên (1/0) | `is_lecturer`, `is_staff` |
| Số hiệu công chức | `civil_servant_no` |
| Tên gọi khác | `alias_name` |
| Giới tính (Nam/Nữ/Khác) | `sex` |
| Ngày sinh (dd/mm/yyyy) | `birthday` |
| Nơi sinh / Quê quán | `place_of_birth` / `native_place` |
| CCCD | `identification_id` |
| Dân tộc / Tôn giáo | `ethnicity_id` / `religion_id` |
| Điện thoại | `private_phone` |
| Địa chỉ thường trú / liên lạc | `private_street` / `contact_address` |
| Chức vụ | `position_id` (danh mục `edu.hr.position`, nhóm quyền chỉ gợi ý); `position_title` là chữ cũ, đồng bộ theo danh mục |
| Chức danh | `job_id` (tạo `hr.job` nếu chưa có) |
| Học vị / Học hàm / Loại giảng viên | `degree_id` / `academic_rank_id` / `lecturer_type_id` |
| Số tài khoản + Tên ngân hàng | `res.partner.bank` liên kết `bank_account_ids` |
| Mã số thuế (trường còn trong DB, **ẩn khỏi form và không nhập qua Excel** từ 19.0.2.9.0), Chiều cao, Cân nặng, Tình trạng sức khỏe, Nhóm máu | `tax_code`, `height`, `weight`, `health_status`, `blood_group` (nhạy cảm) |
| Trạng thái nhân sự | `work_status` |
| Ngày hiệu lực trạng thái, Lý do trạng thái (cột bổ sung) | `work_status_date`, `work_status_reason` |
