\encoding UTF8
-- Kiểm trước/sau nâng cấp edu_hr lên 19.0.2.21.0 (tài liệu 22, 25). CHỈ ĐỌC: luôn chạy với PGOPTIONS="-c default_transaction_read_only=on".
--   $env:PGOPTIONS='-c default_transaction_read_only=on'
--   $env:PGCLIENTENCODING='UTF8'
--   & 'C:\Program Files\Odoo 19.0.20261102\PostgreSQL\bin\psql.exe' --no-password -h localhost -U odoo_education -d <DB> -f scripts\check_after_upgrade.sql
-- Phần [U0] và [U10] chạy được TRƯỚC khi nâng cấp (ghi lại số đếm, kiểm điều kiện); các phần còn lại chỉ có ý nghĩa SAU nâng cấp (trước đó psql in lỗi 'relation/column does not exist' ở [U2]-[U5]: bình thường). Không đọc cột bí mật.
-- Lên 2.21.0 CHỈ thêm một chức vụ nền "Chuyên viên" (23 -> 24): [U0] trước/sau phải giống hệt NGOẠI TRỪ chuc_vu (+1). Không có migration, không đổi cấu trúc bảng.
-- Đã chạy thử trên DB tạm edu_hr_test_*: xem kết quả diễn tập ở STATUS.md. Chưa chạy trên odoo_education.
\pset format aligned
\pset null '(null)'

\echo [U0] SỐ ĐẾM BẢNG HIỆN CÓ - chạy TRƯỚC và SAU nâng cấp, hai lần PHẢI GIỐNG HỆT, trừ chuc_vu tăng đúng 1 (23 -> 24, thêm "Chuyên viên"). Các bảng khác không được mất hay thêm dữ liệu.
SELECT (SELECT count(*) FROM hr_employee) AS hr_employee,
       (SELECT count(*) FROM hr_version) AS hr_version,
       (SELECT count(*) FROM hr_department) AS hr_department,
       (SELECT count(*) FROM res_users) AS res_users,
       (SELECT count(*) FROM edu_hr_transfer) AS dieu_chuyen,
       (SELECT count(*) FROM edu_hr_concurrent_post) AS kiem_nhiem,
       (SELECT count(*) FROM edu_hr_appointment) AS bo_nhiem,
       (SELECT count(*) FROM edu_hr_scope_grant) AS quyen_pham_vi,
       (SELECT count(*) FROM edu_hr_audit_log) AS audit_log,
       (SELECT count(*) FROM edu_hr_position) AS chuc_vu,
       (SELECT count(*) FROM edu_hr_unit_type) AS loai_don_vi,
       (SELECT count(*) FROM ir_attachment WHERE res_model LIKE 'edu.hr.%') AS tep_edu_hr;

\echo [U1] Phiên bản module: SAU nâng cấp MONG ĐỢI edu_hr 19.0.2.21.0; trên odoo_education cả bốn module installed (research 19.0.1.2.1, kpi 19.0.1.3.1, openeducat 19.0.1.0.0); DB thử chỉ cài edu_hr thì ba module kia uninstalled.
SELECT name, state, latest_version FROM ir_module_module
WHERE name IN ('edu_hr', 'edu_hr_openeducat', 'edu_hr_research', 'edu_hr_kpi') ORDER BY name;

\echo [U2] Danh mục VTVL nạp mới: MONG ĐỢI 56 mã (QL 22, CM 8, HT 26), 5 bậc, 328 tỷ lệ đang dùng, 125 dòng biên chế minh họa.
SELECT (SELECT count(*) FROM edu_hr_vtvl) AS vtvl,
       (SELECT count(*) FROM edu_hr_vtvl WHERE vtvl_group = 'QL') AS ql,
       (SELECT count(*) FROM edu_hr_vtvl WHERE vtvl_group = 'CM') AS cm,
       (SELECT count(*) FROM edu_hr_vtvl WHERE vtvl_group = 'HT') AS ht,
       (SELECT count(*) FROM edu_hr_grade) AS bac,
       (SELECT count(*) FROM edu_hr_grade_quota WHERE active) AS ty_le_dang_dung,
       (SELECT count(*) FROM edu_hr_vtvl_headcount) AS bien_che;

\echo [U3] Chức vụ gắn mã QL: MONG ĐỢI 24 chức vụ, 22 có vtvl_id; đúng 2 chức vụ không có mã QL là "Thư ký khoa" và "Chuyên viên" ("Chuyên viên" có nhóm quyền gợi ý khac).
SELECT count(*) AS so_chuc_vu, count(vtvl_id) AS co_ma_ql FROM edu_hr_position;
SELECT p.name, p.permission_hint FROM edu_hr_position p WHERE p.vtvl_id IS NULL ORDER BY p.name;

\echo [U4] Bảng mới của 2.16-2.20 phải tồn tại và rỗng (trừ lịch sử nhập): role_assignment, grade_decision, quota_import_history.
SELECT to_regclass('edu_hr_role_assignment') AS role_assignment,
       to_regclass('edu_hr_grade_decision') AS grade_decision,
       to_regclass('edu_hr_quota_import_history') AS quota_import_history,
       to_regclass('edu_hr_quota_import_wizard') AS quota_import_wizard;
SELECT (SELECT count(*) FROM edu_hr_role_assignment) AS vai_tro_nhan_su,
       (SELECT count(*) FROM edu_hr_grade_decision) AS xep_bac,
       (SELECT count(*) FROM edu_hr_quota_import_history) AS lich_su_nhap;

\echo [U5] Cột mới trên hồ sơ: MONG ĐỢI vtvl_id và grade_id có trong hr_version (đếm hồ sơ đã có VTVL: 0 nếu chưa nhập).
SELECT count(*) FILTER (WHERE vtvl_id IS NOT NULL) AS co_vtvl, count(*) FILTER (WHERE grade_id IS NOT NULL) AS co_bac FROM hr_version;

\echo [U6] Thành viên nhóm Phụ trách nhân sự: MONG ĐỢI giữ nguyên các tài khoản đã có nhóm trước nâng cấp (so với lần chụp trước); tài khoản hệ thống __system__ (active = f) luôn có mặt.
SELECT u.login, u.active
FROM res_users u
JOIN res_groups_users_rel r ON r.uid = u.id
JOIN ir_model_data d ON d.model = 'res.groups' AND d.res_id = r.gid AND d.module = 'edu_hr' AND d.name = 'group_edu_hr_manager'
ORDER BY u.id;

\echo [U7] Cron nhân sự: MONG ĐỢI 4 dòng (apply_departures, apply_transfers, resync_role_assignments, sync_concurrent), active = t. DB đã neutralize (bản diễn tập) có thể có dòng active = f: bình thường.
SELECT d.name AS xml_id, c.active FROM ir_model_data d JOIN ir_cron c ON c.id = d.res_id
WHERE d.module = 'edu_hr' AND d.model = 'ir.cron' ORDER BY d.name;

\echo [U8] Toàn vẹn: hr_version mồ côi (employee_id rỗng) MONG ĐỢI 0; máy chủ thư: odoo_education MONG ĐỢI 0 (không đổi so với trước); bản diễn tập đã neutralize hiện 1 (máy chủ giả do neutralize tạo): bình thường.
SELECT (SELECT count(*) FROM hr_version WHERE employee_id IS NULL) AS hr_version_mo_coi,
       (SELECT count(*) FROM ir_mail_server) AS may_chu_thu;

\echo [U9] Module edu_hr* không ở trạng thái lạ: MONG ĐỢI 0 dòng (không có to upgrade / to install / to remove).
SELECT name, state FROM ir_module_module WHERE name LIKE 'edu_hr%' AND state NOT IN ('installed', 'uninstalled');

\echo [U10] ĐIỀU KIỆN TRƯỚC `-u`: chưa có chức vụ nào tên "Chuyên viên" (không phân biệt hoa/thường, dấu cách thừa, dạng mã hóa NFC/NFD). TRƯỚC nâng cấp MONG ĐỢI 0 dòng; SAU nâng cấp MONG ĐỢI đúng 1 dòng có xml_id = position_chuyen_vien.
\echo Nếu TRƯỚC nâng cấp ra 1 dòng (xml_id trống): chức vụ trùng tên đã tồn tại, `-u` sẽ báo "đã tồn tại trong danh mục" và dừng. DỪNG, không nâng cấp, báo người phụ trách quyết định (đổi tên hoặc dùng lại bản ghi đó).
SELECT p.id AS chuc_vu_id, p.name AS ten, p.permission_hint AS goi_y_quyen, p.vtvl_id AS ma_ql, p.active AS dang_dung,
       (SELECT d.module || '.' || d.name FROM ir_model_data d
         WHERE d.model = 'edu.hr.position' AND d.res_id = p.id AND d.name = 'position_chuyen_vien') AS xml_id
FROM edu_hr_position p
WHERE lower(normalize(btrim(regexp_replace(p.name, '\s+', ' ', 'g')), NFC)) = lower(normalize('Chuyên viên', NFC));

\echo [U11] SAU `-u`: "Chuyên viên" chỉ dùng cho kiêm nhiệm, nên MONG ĐỢI 0 ở mọi nơi khác (vai trò nhân sự, bổ nhiệm sinh từ vai, điều chuyển, chức vụ trên hồ sơ). Kiêm nhiệm có thể > 0 sau khi người dùng nhập.
SELECT (SELECT count(*) FROM edu_hr_role_assignment a JOIN ir_model_data d ON d.model = 'edu.hr.position' AND d.res_id = a.position_id AND d.name = 'position_chuyen_vien') AS vai_tro_nhan_su,
       (SELECT count(*) FROM edu_hr_appointment b JOIN ir_model_data d ON d.model = 'edu.hr.position' AND d.res_id = b.position_id AND d.name = 'position_chuyen_vien') AS bo_nhiem,
       (SELECT count(*) FROM edu_hr_transfer t JOIN ir_model_data d ON d.model = 'edu.hr.position' AND d.res_id = t.position_to_id AND d.name = 'position_chuyen_vien') AS dieu_chuyen_chuc_vu_moi,
       (SELECT count(*) FROM hr_employee e JOIN ir_model_data d ON d.model = 'edu.hr.position' AND d.res_id = e.position_id AND d.name = 'position_chuyen_vien') AS ho_so_giu_chuc_vu,
       (SELECT count(*) FROM edu_hr_concurrent_post c JOIN ir_model_data d ON d.model = 'edu.hr.position' AND d.res_id = c.position_id AND d.name = 'position_chuyen_vien') AS kiem_nhiem;
