\encoding UTF8
-- Dòng trên PHẢI ở đầu tệp: ép psql đọc tệp và các chuỗi tiếng Việt trong WHERE bằng UTF-8, không phụ thuộc bảng mã console (trước đây console WIN1252 làm G2b luôn trả 0 dòng và dòng chọn tên chức vụ báo lỗi chuyển mã).
-- Kiểm sau khi dựng DB sạch (chặng 3, bước g). CHỈ ĐỌC: luôn chạy với PGOPTIONS="-c default_transaction_read_only=on".
--   $env:PGOPTIONS='-c default_transaction_read_only=on'
--   & 'C:\Program Files\Odoo 19.0.20261102\PostgreSQL\bin\psql.exe' --no-password -h localhost -U odoo_education -d <DB> -f scripts\check_after_build.sql
-- Mỗi câu in nhãn "[Gx]" và kết quả mong đợi ngay trên dòng nhãn. Không in giá trị bí mật (không đụng cột password/token/secret).
\pset format aligned
\pset null '(null)'

\echo [G1] Tài khoản đang hoạt động: MONG ĐỢI đúng 1 dòng (quản trị). Các dòng không hoạt động (OdooBot, public, mẫu) là của Odoo.
SELECT id, login, active FROM res_users ORDER BY id;

\echo [G2] Chức vụ: MONG ĐỢI 23 dòng (căn chỉnh Phụ lục I, 12/12/2026), tất cả có xml_id của edu_hr, không có dòng nhập tay.
SELECT count(*) AS so_chuc_vu, count(*) FILTER (WHERE d.id IS NOT NULL) AS co_xml_id
FROM edu_hr_position p LEFT JOIN ir_model_data d ON d.model = 'edu.hr.position' AND d.res_id = p.id AND d.module = 'edu_hr';
SELECT p.name, p.permission_hint FROM edu_hr_position p ORDER BY p.name;
\echo [G2b] Tên chức vụ cũ đã đổi: MONG ĐỢI 0 dòng (Phó khoa, Phó phòng, Phó bộ môn, Viện phó, Giám đốc trung tâm, Phó giám đốc trung tâm viết theo tên cũ).
SELECT name FROM edu_hr_position
WHERE name IN ('Phó khoa', 'Phó phòng', 'Phó bộ môn', 'Viện phó', 'Giám đốc trung tâm', 'Phó giám đốc trung tâm') ORDER BY name;

\echo [G3] Loại đơn vị: MONG ĐỢI 12 dòng (7 có sẵn + Thư viện, Trạm Y tế, BGH, Phân hiệu, Tạp chí).
SELECT count(*) AS so_loai_don_vi FROM edu_hr_unit_type;
SELECT name FROM edu_hr_unit_type WHERE name IN ('Thư viện', 'Trạm Y tế', 'BGH', 'Phân hiệu', 'Tạp chí') ORDER BY name;

\echo [G4] Cron nhân sự: MONG ĐỢI 3 dòng, active = t.
SELECT d.name AS xml_id, c.active FROM ir_model_data d JOIN ir_cron c ON c.id = d.res_id
WHERE d.module = 'edu_hr' AND d.model = 'ir.cron' ORDER BY d.name;

\echo [G5] partner_autocomplete: MONG ĐỢI uninstalled; iap, iap_mail, snailmail, sms: installed (giữ có chủ ý).
SELECT name, state FROM ir_module_module
WHERE name IN ('partner_autocomplete', 'iap', 'iap_mail', 'snailmail', 'sms') ORDER BY name;

\echo [G6] Phiên bản module chính: MONG ĐỢI edu_hr 19.0.2.15.0, edu_hr_research 19.0.1.2.1, edu_hr_kpi 19.0.1.3.1, edu_hr_openeducat 19.0.1.0.0, đều installed.
SELECT name, state, latest_version FROM ir_module_module
WHERE name IN ('edu_hr', 'edu_hr_research', 'edu_hr_kpi', 'edu_hr_openeducat') ORDER BY name;

\echo [G7] OpenEduCat: MONG ĐỢI 13 module openeducat_* installed (dữ liệu OpenEduCat rỗng).
SELECT count(*) AS so_module_openeducat_installed FROM ir_module_module WHERE name LIKE 'openeducat%' AND state = 'installed';
SELECT (SELECT count(*) FROM op_faculty) AS op_faculty, (SELECT count(*) FROM op_student) AS op_student, (SELECT count(*) FROM op_department) AS op_department;

\echo [G8] Tổng module installed: MONG ĐỢI 98. Module không phải installed (trừ uninstalled sẵn có) không nên có to install/to upgrade/to remove.
SELECT count(*) AS installed FROM ir_module_module WHERE state = 'installed';
SELECT state, count(*) FROM ir_module_module WHERE state NOT IN ('installed', 'uninstalled', 'uninstallable') GROUP BY state;

\echo [G9] Không có dữ liệu thử: MONG ĐỢI hồ sơ 1 (quản trị), phòng ban 1 (đơn vị "Quản trị": đơn vị gốc mặc định của module hr, mã trống, không theo công ty; lưu trữ khi nhập đơn vị thật), mọi bảng nghiệp vụ còn lại 0.
SELECT (SELECT count(*) FROM hr_employee) AS hr_employee,
       (SELECT count(*) FROM hr_department) AS hr_department,
       (SELECT count(*) FROM edu_hr_transfer) AS dieu_chuyen,
       (SELECT count(*) FROM edu_hr_concurrent_post) AS kiem_nhiem,
       (SELECT count(*) FROM edu_hr_scope_grant) AS quyen_pham_vi,
       (SELECT count(*) FROM edu_hr_research_record) AS nckh_cong_trinh,
       (SELECT count(*) FROM edu_hr_kpi_period) AS ky_kpi,
       (SELECT count(*) FROM edu_hr_audit_log) AS audit_log,
       (SELECT count(*) FROM ir_attachment WHERE res_model IS NOT NULL AND res_model LIKE 'edu.hr.%') AS tep_edu_hr;

\echo [G10] hr_version mồ côi: MONG ĐỢI 0.
SELECT count(*) AS hr_version_khong_co_ho_so FROM hr_version WHERE employee_id IS NULL;

\echo [G11] Máy chủ thư: MONG ĐỢI 0 (SMTP tắt). Thư trong hàng đợi (thư bảo mật do đặt mật khẩu quản trị) sẽ không gửi đi.
SELECT (SELECT count(*) FROM ir_mail_server) AS may_chu_thu, (SELECT count(*) FROM mail_mail) AS thu_trong_hang_doi;

\echo [G12] Công ty và ngôn ngữ: tên công ty còn "My Company" cho tới khi nhập thật (bước C3); ngôn ngữ vi_VN đã bật.
SELECT id, name FROM res_company;
SELECT code, active FROM res_lang WHERE code = 'vi_VN';
SELECT u.login, u.active, p.lang AS partner_lang, p.tz AS partner_tz FROM res_users u JOIN res_partner p ON p.id = u.partner_id WHERE u.id = 2;
