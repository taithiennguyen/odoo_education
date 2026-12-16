\encoding UTF8
-- Kiểm SAU khi dọn dữ liệu minh họa bằng scripts\clean_demo_data.py (tài liệu 25, bước 7-8). CHỈ ĐỌC: luôn chạy với PGOPTIONS="-c default_transaction_read_only=on".
--   $env:PGOPTIONS='-c default_transaction_read_only=on'
--   $env:PGCLIENTENCODING='UTF8'
--   & 'C:\Program Files\Odoo 19.0.20261102\PostgreSQL\bin\psql.exe' --no-password -h localhost -U odoo_education -d <DB> -f scripts\check_after_cleanup.sql
-- Kiểm độc lập với script dọn (script tự kiểm bằng ORM; tệp này đọc thẳng bảng). Chỉ in SỐ ĐẾM và tên danh mục, không in tên người, email hay mã nhân sự.
-- Bảng của module chưa cài (edu_hr_research, edu_hr_kpi) làm psql in lỗi 'relation does not exist': bình thường, bỏ qua dòng đó.
\pset format aligned
\pset null '(null)'

\echo [C1] Bảng nghiệp vụ PHẢI RỖNG: MONG ĐỢI mọi số = 0.
SELECT (SELECT count(*) FROM edu_hr_role_assignment) AS vai_tro,
       (SELECT count(*) FROM edu_hr_scope_grant) AS quyen_pham_vi,
       (SELECT count(*) FROM edu_hr_appointment) AS bo_nhiem,
       (SELECT count(*) FROM edu_hr_transfer) AS dieu_chuyen,
       (SELECT count(*) FROM edu_hr_departure) AS nghi_viec,
       (SELECT count(*) FROM edu_hr_concurrent_post) AS kiem_nhiem;
SELECT (SELECT count(*) FROM edu_hr_kpi_line_research) AS kpi_gio_nckh,
       (SELECT count(*) FROM edu_hr_kpi_sheet_line) AS kpi_dong,
       (SELECT count(*) FROM edu_hr_kpi_sheet) AS kpi_phieu,
       (SELECT count(*) FROM edu_hr_research_participant) AS nckh_nguoi_tham_gia,
       (SELECT count(*) FROM edu_hr_research_record) AS nckh_ban_ghi,
       (SELECT count(*) FROM edu_hr_research_summary) AS nckh_tong_hop;

\echo [C2] Hồ sơ có mã nhân sự: MONG ĐỢI đúng 1 dòng (hồ sơ được giữ, mặc định mã 0007); số hồ sơ KHÔNG có mã giữ nguyên như trước dọn.
SELECT count(*) FILTER (WHERE staff_code IS NOT NULL) AS co_ma,
       count(*) FILTER (WHERE staff_code IS NULL) AS khong_ma,
       count(*) AS tong
FROM hr_employee;

\echo [C3] Toàn vẹn hr_version: MONG ĐỢI hr_version mồ côi = 0 và hồ sơ không có phiên bản nào = 0.
SELECT (SELECT count(*) FROM hr_version WHERE employee_id IS NULL
          OR NOT EXISTS (SELECT 1 FROM hr_employee e WHERE e.id = hr_version.employee_id)) AS hr_version_mo_coi,
       (SELECT count(*) FROM hr_employee e WHERE NOT EXISTS (SELECT 1 FROM hr_version v WHERE v.employee_id = e.id)) AS ho_so_khong_phien_ban;

\echo [C4] Danh mục PHẢI GIỮ NGUYÊN so với lần chụp trước dọn. Đối chiếu với số ghi ở bước chạy thử (dry-run). Mốc đợt 2.21: 24 chức vụ (lộ trình B giữ 2.20: 23), 56 VTVL, 5 bậc, 12 loại đơn vị.
SELECT (SELECT count(*) FROM hr_department) AS don_vi,
       (SELECT count(*) FROM hr_job) AS chuc_danh,
       (SELECT count(*) FROM edu_hr_unit_type) AS loai_don_vi,
       (SELECT count(*) FROM edu_hr_position) AS chuc_vu,
       (SELECT count(*) FROM edu_hr_vtvl) AS vtvl,
       (SELECT count(*) FROM edu_hr_grade) AS bac,
       (SELECT count(*) FROM edu_hr_grade_quota) AS ty_le_bac,
       (SELECT count(*) FROM edu_hr_vtvl_headcount) AS bien_che,
       (SELECT count(*) FROM edu_hr_academic_year) AS nam_hoc,
       (SELECT count(*) FROM edu_hr_kpi_template) AS bo_kpi,
       (SELECT count(*) FROM edu_hr_kpi_period) AS ky_kpi,
       (SELECT count(*) FROM edu_hr_dept_map) AS anh_xa_op;

\echo [C5] Tài khoản: MONG ĐỢI Admin (id 2) còn hoạt động; tài khoản đã lưu trữ do không xóa được có login dạng xoa-<id>@invalid.invalid (số dòng = số ở [B11b]).
SELECT (SELECT active FROM res_users WHERE id = 2) AS admin_hoat_dong,
       (SELECT count(*) FROM res_users WHERE login LIKE 'xoa-%@invalid.invalid') AS da_luu_tru_doi_login,
       (SELECT count(*) FROM res_users WHERE active) AS tai_khoan_dang_hoat_dong;

\echo [C6] Tác vụ định kỳ nhân sự: MONG ĐỢI 4 dòng (apply_departures, apply_transfers, resync_role_assignments, sync_concurrent), active = t như trước dọn.
SELECT d.name AS xml_id, c.active FROM ir_model_data d JOIN ir_cron c ON c.id = d.res_id
WHERE d.module = 'edu_hr' AND d.model = 'ir.cron' ORDER BY d.name;

\echo [C7] Tin nhắn/tệp đính kèm mồ côi của hồ sơ nhân sự và bản ghi edu.hr.*: MONG ĐỢI tin_nhan_mo_coi = 0, tep_mo_coi = 0 và mo_hinh_co_mo_coi trống.
SELECT 'SELECT count(*) AS so_mo_hinh_da_kiem, coalesce(sum(tin_nhan_mo_coi), 0) AS tin_nhan_mo_coi, '
       || 'coalesce(sum(tep_mo_coi), 0) AS tep_mo_coi, '
       || 'string_agg(model, '', '') FILTER (WHERE tin_nhan_mo_coi + tep_mo_coi > 0) AS mo_hinh_co_mo_coi FROM ('
       || string_agg(format('SELECT %L AS model, '
              '(SELECT count(*) FROM mail_message m WHERE m.model = %L AND NOT EXISTS (SELECT 1 FROM %I t WHERE t.id = m.res_id)) AS tin_nhan_mo_coi, '
              '(SELECT count(*) FROM ir_attachment a WHERE a.res_model = %L AND NOT EXISTS (SELECT 1 FROM %I t WHERE t.id = a.res_id)) AS tep_mo_coi',
              m.model, m.model, replace(m.model, '.', '_'), m.model, replace(m.model, '.', '_')), ' UNION ALL ')
       || ') x'
FROM ir_model m
WHERE (m.model LIKE 'edu.hr.%' OR m.model IN ('hr.employee', 'hr.version'))
  AND to_regclass(replace(m.model, '.', '_')) IS NOT NULL
\gexec

\echo [C8] Nhật ký kiểm toán: MONG ĐỢI đúng 1 dòng mốc 'Dọn dữ liệu minh họa' (nguồn cleanup), chỉ chứa số đếm.
SELECT count(*) AS so_dong, count(*) FILTER (WHERE source = 'cleanup') AS dong_moc FROM edu_hr_audit_log;
SELECT field_label, new_value FROM edu_hr_audit_log WHERE source = 'cleanup' ORDER BY id;

\echo [C9] Hàng đợi thư: script không được tạo thư. So số này với số đếm TRƯỚC khi dọn (cùng DB): MONG ĐỢI không tăng.
SELECT count(*) AS thu_cho_gui FROM mail_mail WHERE state = 'outgoing';
