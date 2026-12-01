# Đợt 4 – Báo cáo, sơ yếu lý lịch, cầu nối OpenEduCat

Ngày hoàn thành: 2026-11-16. Kiểm thử: **106/106 test đạt** (101 edu_hr + 5 cầu nối).

## Phạm vi đã làm

### 1. Báo cáo PDF (module `edu_hr`)

| Báo cáo | Đối tượng | Ai dùng được |
|---|---|---|
| **Danh sách nhân sự (PDF)** | Nhiều hồ sơ (chọn từ danh sách) | Chỉ Phụ trách nhân sự |
| **Sơ yếu lý lịch (PDF)** | 1 hồ sơ | Chỉ Phụ trách nhân sự |

- Nguồn dữ liệu: dựng qua dịch vụ `edu.hr.report.service` (`get_resume_data`) và
  `edu.hr.work.timeline._edu_timeline_for` — **không** trùng lặp logic hiển thị của Trang cá nhân.
- Template: `report/edu_hr_reports.xml`; khai báo: `views/hr_employee_report.xml`.
- Chỉ dùng `web.html_container` + `web.external_layout` (đúng chuẩn Odoo 19).
- **Sơ yếu lý lịch** chỉ có các mục cố định đã thống nhất (WF02). Các mục "Quan hệ gia đình",
  "Đào tạo chi tiết", "Khen thưởng – Kỷ luật" trong ảnh ghi chú **chưa thống nhất (O1)** → bản in
  ghi chú rõ và để trống, không tự phỏng đoán.

### 2. Module cầu nối `edu_hr_openeducat`

Phụ thuộc `edu_hr` + `openeducat_core`. Làm **đúng hai việc**, không đồng bộ tự động:

- **Bảng ánh xạ `edu.hr.dept.map`**: liên kết `hr.department` ↔ `op.department`, ràng buộc
  **1–1 cả hai phía**. Nút **"Đề xuất ánh xạ theo mã"** so khớp `unit_code` với
  `op.department.code` rồi cho Phụ trách nhân sự xem trước và chọn từng dòng mới lưu.
  *Không* tự tạo khi cài module, *không* đồng bộ tự động hai chiều.
- **Liên kết giảng viên**: dùng trường `op.faculty.emp_id` có sẵn; thêm ràng buộc 1–1
  (`_check_emp_unique`), không khai báo trường tham chiếu OpenEduCat trong `edu_hr`.
- Menu quản lý nằm trong **Nhân sự trường** (chỉ Phụ trách nhân sự).

## Kiểm thử

- **106 test, 0 lỗi** (`run_edu_hr_tests.ps1 -Bridge` — DB sạch tạm, tự xóa).
- Kiểm thử render báo cáo trên DB thử (`scripts/check_reports.py`):
  - Danh sách nhân sự: HTML 20.399 ký tự + PDF 25.181 bytes.
  - Sơ yếu lý lịch: HTML 22.200 ký tự + PDF 31.184 bytes.
- Lỗi đã gặp và sửa:
  1. Template báo cáo thiếu wrapper `web.html_container` → lỗi `IndexError: //main`
     khi render PDF. Đã bọc lại theo chuẩn.
  2. Cảnh báo `alert-*` thiếu `role="alert"` trong view wizard cầu nối.
  3. Test cầu nối: `op.faculty` bắt buộc `gender`/`birth_date` (yêu cầu của OpenEduCat) —
     đã thêm dữ liệu đầy đủ vào fixture.
  4. Script test: thêm cờ `-Bridge` để bao gồm cả module cầu nối khi chạy test.

## Tồn đọng (chưa làm, ghi lại để xử lý sau)

Xem chi tiết trong [09_ton_dog_dot2_dot3.md](09_ton_dog_dot2_dot3.md):

- **Đợt 2**: tab "Thông tin lương", "Trình độ chuyên môn", "Hợp đồng lao động", "Quan hệ gia đình",
  "Giấy tờ hồ sơ" trên Trang cá nhân (B2-1 → B2-5).
- **Đợt 3**: engine ngày hiệu lực cho trạng thái công tác (B3-1); khóa tài khoản khi nghỉ việc/hưu
  (B3-2); báo cáo thống kê (B3-3); in quyết định điều chuyển/kiêm nhiệm (B3-4);
  nhật ký `hr.version` (B3-5); cảnh báo role lệch quyền (B3-6/B3-7).
- **Chung**: sơ yếu lý lịch đầy đủ theo mẫu (chờ O1); file Excel gốc (chờ O2); `vi.po`;
  duyệt giao diện bằng trình duyệt thật; SMTP; triển khai thật; rủi ro hạ tầng.
