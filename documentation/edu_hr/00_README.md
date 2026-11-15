# Module Nhân sự `edu_hr` – Tổng quan

Module Odoo 19 Community cho ERP Education của trường đại học, mở rộng `hr` (không sửa core Odoo hay OpenEduCat).
Vị trí mã nguồn: `dev_addons\edu_hr`. Tiến độ thực tế: [STATUS.md](../../STATUS.md).

## Phạm vi theo đợt
| Đợt | Nội dung | Trạng thái |
|---|---|---|
| 1 | Danh mục đơn vị, hồ sơ nhân sự, mã nhân sự, loại nhân sự, trạng thái công tác, phân quyền, nhập Excel, nhật ký thay đổi | **Đã triển khai và kiểm thử** |
| 2 | Cấp/liên kết tài khoản, Trang cá nhân, đổi mật khẩu, bảng lương mẫu, chặn tự sửa hồ sơ | **Đã triển khai và kiểm thử** (chưa duyệt giao diện bằng mắt) |
| 3 | 8 nhóm quá trình, kiêm nhiệm, điều chuyển + engine ngày hiệu lực, báo cáo, module cầu nối OpenEduCat | Chưa làm |

## Bộ tài liệu
| File | Nội dung |
|---|---|
| [01_nghiep_vu_workflow.md](01_nghiep_vu_workflow.md) | Workflow WF01–WF03, quyết định đã chốt, đối chiếu và mâu thuẫn đã xử lý |
| [02_to_chuc_va_du_lieu.md](02_to_chuc_va_du_lieu.md) | Cây đơn vị, thiết kế dữ liệu, ánh xạ cột Excel → trường |
| [03_phan_quyen.md](03_phan_quyen.md) | Nhóm quyền, ma trận quyền, hành vi Odoo đã kiểm chứng |
| [04_nhap_excel.md](04_nhap_excel.md) | Quy tắc nhập Excel đơn vị và nhân sự |
| [05_kiem_thu_nghiem_thu.md](05_kiem_thu_nghiem_thu.md) | Chạy test, danh sách test, hướng dẫn nghiệm thu |
| [06_cau_hoi_mo.md](06_cau_hoi_mo.md) | Câu hỏi còn mở, điểm chưa xác minh |
| [07_dot2_tai_khoan_trang_ca_nhan.md](07_dot2_tai_khoan_trang_ca_nhan.md) | Đợt 2: cấp tài khoản, trang cá nhân, giới hạn |

## Cấu trúc module
```
dev_addons\edu_hr\
  __manifest__.py            depends: hr, mail
  models\                    catalog, hr_department, hr_employee, status_log, audit_log
  wizard\                    import_wizard.py (+ import_utils.py)
  security\                  edu_hr_security.xml, ir.model.access.csv
  data\edu_hr_data.xml       danh mục khởi tạo
  views\                     list/form/search, wizard, menu
  static\xls\                file mẫu (mau_*.xlsx) và dữ liệu mẫu (du_lieu_*.xlsx, nghiem_thu_*.xlsx)
  tests\                     5 nhóm test + common.py
  tools\generate_samples.py  sinh lại các file Excel trong static\xls
scripts\                     run_edu_hr_tests.ps1, start_edu_hr_test_server.ps1,
                             setup_edu_hr_test_users.py, smoke_http.py
```

## Quy tắc bắt buộc khi phát triển tiếp
1. Mọi trường mới thêm vào `hr.employee` phải có `groups="hr.group_hr_user"` (quy tắc trong docstring `hr.employee`); nếu không, người dùng thường đọc tên nhân viên cũng bị AccessError.
2. Hàm nội bộ đọc trường edu_hr dùng `sudo()` để không phụ thuộc quyền người gọi; thao tác ghi/lưu trữ vẫn dùng quyền thật.
3. Chỉ chạy test và cài đặt trên DB `edu_hr_test*`, không bao giờ trên `odoo_education`.
4. Không gửi email thật: server thử chạy `--max-cron-threads=0`, chỉ nghe `127.0.0.1`.
