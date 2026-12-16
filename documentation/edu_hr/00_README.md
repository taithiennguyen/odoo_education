# Module Nhân sự `edu_hr` – Tổng quan

Module Odoo 19 Community cho ERP Education của trường đại học, mở rộng `hr` (không sửa core Odoo hay OpenEduCat).
Vị trí mã nguồn: `dev_addons\edu_hr` (+ `dev_addons\edu_hr_openeducat` cầu nối OpenEduCat).
Tiến độ thực tế: [STATUS.md](../../STATUS.md).

## Phạm vi theo đợt
| Đợt | Nội dung | Trạng thái |
|---|---|---|
| 1 | Danh mục đơn vị, hồ sơ nhân sự, mã nhân sự, loại nhân sự, trạng thái công tác, phân quyền, nhập Excel, nhật ký thay đổi | **Đã triển khai và kiểm thử** |
| 2 | Cấp/liên kết tài khoản, Trang cá nhân, đổi mật khẩu, bảng lương mẫu, chặn tự sửa hồ sơ | **Đã triển khai và kiểm thử** (chưa duyệt giao diện bằng mắt) |
| 3 | 8 nhóm quá trình, kiêm nhiệm, điều chuyển + engine ngày hiệu lực | **Đã triển khai và kiểm thử** |
| 4 | Báo cáo PDF (danh sách + sơ yếu lý lịch), module cầu nối OpenEduCat | **Đã triển khai và kiểm thử** |
| Tồn đọng | Các mục B2-*, B3-*, X-* (tab lương/chuyên môn trên OWL, khóa tài khoản khi nghỉ việc, báo cáo thống kê, in quyết định…) | Ghi lại tại [09_ton_dog_dot2_dot3.md](09_ton_dog_dot2_dot3.md) |

## Bộ tài liệu
| File | Nội dung |
|---|---|
| [01_nghiep_vu_workflow.md](01_nghiep_vu_workflow.md) | Workflow WF01–WF03, quyết định đã chốt, đối chiếu và mâu thuẫn đã xử lý |
| [02_to_chuc_va_du_lieu.md](02_to_chuc_va_du_lieu.md) | Cây đơn vị, thiết kế dữ liệu, ánh xạ cột Excel → trường |
| [03_phan_quyen.md](03_phan_quyen.md) | Nhóm quyền, ma trận quyền, hành vi Odoo đã kiểm chứng |
| [04_nhap_excel.md](04_nhap_excel.md) | Quy tắc nhập Excel đơn vị và nhân sự |
| [05_kiem_thu_nghiem_thu.md](05_kiem_thu_nghiem_thu.md) | Chạy test, danh sách test, hướng dẫn nghiệm thu |
| [06_cau_hoi_mo.md](06_cau_hoi_mo.md) | Câu hỏi còn mở, điểm chưa xác minh |
| [07_dot2_tai_khoan_trang_ca_nhan.md](07_dot2_tai_khoan_trang_ca_nhan.md) | Đợt 2: cấp tài khoản, trang cá nhân OWL, giới hạn |
| [08_dot3_qua_trinh_dieu_chuyen.md](08_dot3_qua_trinh_dieu_chuyen.md) | Đợt 3: 8 quá trình (từ 16/12/2026 có thêm quá trình thứ 9 **Xếp bậc**, A5), kiêm nhiệm, điều chuyển, engine ngày hiệu lực |
| [09_ton_dog_dot2_dot3.md](09_ton_dog_dot2_dot3.md) | Việc còn tồn đọng từ Đợt 2–3 để xử lý sau |
| [10_dot4_bao_cao_cau_noi.md](10_dot4_bao_cao_cau_noi.md) | Đợt 4: báo cáo PDF, sơ yếu lý lịch, cầu nối OpenEduCat |

## Cấu trúc module
```
dev_addons\edu_hr\            (module chính)
  __manifest__.py            depends: hr, mail
  models\                    catalog, hr_department, hr_employee, status_log, audit_log,
                             process (8 quá trình + Xếp bậc), concurrent, transfer, work_timeline,
                             report_service, personal_view, res_users
  wizard\                    import_wizard.py (+ import_utils.py), grant_user_wizard.py
  security\                  edu_hr_security.xml, ir.model.access.csv
  data\                      edu_hr_data.xml (danh mục), edu_hr_cron.xml (điều chuyển)
  views\                     list/form/search, wizard, menu, process_views, hr_employee_report
  report\                    edu_hr_reports.xml (QWeb PDF: danh sách + sơ yếu lý lịch)
  static\src\{js,xml,scss}\   Trang cá nhân OWL (personal_page)
  static\xls\                file mẫu (mau_*.xlsx) và dữ liệu mẫu (du_lieu_*.xlsx, nghiem_thu_*.xlsx)
  tests\                     12 nhóm test + common.py (101 test)
  tools\generate_samples.py  sinh lại các file Excel trong static\xls

dev_addons\edu_hr_openeducat\ (module cầu nối, depends: edu_hr, openeducat_core)
  models\bridge.py           edu.hr.dept.map (ánh xạ đơn vị), ràng buộc 1-1 op.faculty.emp_id
  views\bridge_views.xml     menu quản lý ánh xạ (trong Nhân sự trường)
  security\ir.model.access.csv
  tests\test_bridge.py       5 test (106 tổng khi chạy với -Bridge)
scripts\                     run_edu_hr_tests.ps1 (-Bridge), start_edu_hr_test_server.ps1,
                             seed_dot2_demo.py, seed_dot3_processes.py, check_reports.py,
                             smoke_personal.py, drop_edu_hr_test_db.py
```

## Quy tắc bắt buộc khi phát triển tiếp
1. Mọi trường mới thêm vào `hr.employee` phải có `groups="hr.group_hr_user"` (quy tắc trong docstring `hr.employee`); nếu không, người dùng thường đọc tên nhân viên cũng bị AccessError.
2. Hàm nội bộ đọc trường edu_hr dùng `sudo()` để không phụ thuộc quyền người gọi; thao tác ghi/lưu trữ vẫn dùng quyền thật.
3. Chỉ chạy test và cài đặt trên DB `edu_hr_test*`, không bao giờ trên `odoo_education`.
4. Không gửi email thật: server thử chạy `--max-cron-threads=0`, chỉ nghe `127.0.0.1`.
