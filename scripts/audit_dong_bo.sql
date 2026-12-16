\encoding UTF8
-- RÀ SOÁT ĐỒNG BỘ CHỨC VỤ - VAI TRÒ - BỔ NHIỆM - VTVL (edu_hr 19.0.2.21.0). CHỈ ĐỌC: toàn bộ là SELECT.
-- Chạy trong cửa sổ PowerShell, ép chế độ chỉ đọc cho chắc chắn:
--   $env:PGOPTIONS = '-c default_transaction_read_only=on'
--   $env:PGCLIENTENCODING = 'UTF8'
--   & 'C:\Program Files\Odoo 19.0.20261102\PostgreSQL\bin\psql.exe' --no-password -h localhost -U odoo_education -d odoo_education -f scripts\audit_dong_bo.sql
--   Remove-Item Env:PGOPTIONS
-- Kết quả không chứa mật khẩu. Có tên và mã nhân sự: đừng gửi ra ngoài. Ngày "hôm nay" tính theo giờ Bangkok.
-- Đã thử chạy (16/12/2026) trên DB tạm edu_hr_test_demo (chỉ đọc) để kiểm cú pháp; chưa chạy trên odoo_education.
-- Các bảng: hr_employee (chức vụ position_id nằm ở đây), hr_version (VTVL, bậc, đơn vị: lấy phiên bản hiện hành
-- hr_employee.current_version_id), edu_hr_role_assignment (Vai trò nhân sự), edu_hr_appointment (Bổ nhiệm),
-- edu_hr_scope_grant (Quyền theo phạm vi), edu_hr_concurrent_post (Kiêm nhiệm).
\pset format aligned
\pset null '(trống)'

\echo ========== [S0] SỐ ĐẾM TỪNG NGUỒN (mỗi nguồn một con số; các nguồn nên khớp nhau, xem ghi chú) ==========
SELECT
  (SELECT count(*) FROM hr_employee WHERE position_id IS NOT NULL) AS ho_so_co_chuc_vu,
  (SELECT count(*) FROM hr_employee WHERE position_id IS NOT NULL AND active AND COALESCE(staff_code, '') <> '') AS ho_so_co_chuc_vu_dang_hoat_dong,
  (SELECT count(*) FROM edu_hr_role_assignment WHERE active) AS vai_tro_dang_luu,
  (SELECT count(DISTINCT employee_id) FROM edu_hr_role_assignment WHERE active
     AND date_from <= (now() AT TIME ZONE 'Asia/Bangkok')::date
     AND (date_to IS NULL OR date_to >= (now() AT TIME ZONE 'Asia/Bangkok')::date)) AS nguoi_co_vai_hieu_luc,
  (SELECT count(*) FROM edu_hr_appointment) AS bo_nhiem,
  (SELECT count(*) FROM edu_hr_appointment WHERE assignment_id IS NOT NULL) AS bo_nhiem_sinh_tu_vai,
  (SELECT count(*) FROM edu_hr_scope_grant WHERE active) AS quyen_pham_vi_dang_dung,
  (SELECT count(*) FROM edu_hr_concurrent_post) AS kiem_nhiem,
  (SELECT count(*) FROM hr_version v JOIN hr_employee e ON e.current_version_id = v.id WHERE v.vtvl_id IS NOT NULL) AS ho_so_co_vtvl;

\echo
\echo ========== [A1] NGƯỜI CÓ CHỨC VỤ NHƯNG KHÔNG CÓ VAI TRÒ NÀO ĐANG HIỆU LỰC ==========
\echo Đây là nhóm "chức vụ cũ chưa có vai": sơ đồ tổ chức và thống kê VTVL vẫn hiện họ, Ma trận phân quyền thì không tick.
\echo Cột ly_do: "chưa từng có vai" hoặc "có vai nhưng đã kết thúc/chưa đến hạn". Nhóm loai_chuc_vu cho biết gợi ý quyền của chức vụ.
SELECT e.staff_code AS ma_nhan_su,
       e.name AS ho_ten,
       concat_ws(' – ', d.unit_code, COALESCE(d.name->>'vi_VN', d.name->>'en_US')) AS don_vi_hien_hanh,
       p.name AS chuc_vu,
       vt.code AS ma_ql_cua_chuc_vu,
       p.permission_hint AS goi_y_quyen,
       e.work_status AS trang_thai,
       (e.user_id IS NOT NULL) AS co_tai_khoan,
       CASE WHEN EXISTS (SELECT 1 FROM edu_hr_role_assignment a WHERE a.employee_id = e.id)
            THEN 'có vai nhưng đã kết thúc hoặc chưa đến hạn' ELSE 'chưa từng có vai' END AS ly_do
FROM hr_employee e
JOIN edu_hr_position p ON p.id = e.position_id
LEFT JOIN edu_hr_vtvl vt ON vt.id = p.vtvl_id
LEFT JOIN hr_version cur ON cur.id = e.current_version_id
LEFT JOIN hr_department d ON d.id = cur.department_id
WHERE NOT EXISTS (
        SELECT 1 FROM edu_hr_role_assignment a
         WHERE a.employee_id = e.id AND a.active
           AND a.date_from <= (now() AT TIME ZONE 'Asia/Bangkok')::date
           AND (a.date_to IS NULL OR a.date_to >= (now() AT TIME ZONE 'Asia/Bangkok')::date))
ORDER BY concat_ws(' – ', d.unit_code, COALESCE(d.name->>'vi_VN', d.name->>'en_US')), p.name, e.staff_code;

\echo
\echo ========== [A1b] TỔNG HỢP A1 THEO CHỨC VỤ (số người chưa có vai) ==========
SELECT p.name AS chuc_vu, vt.code AS ma_ql, p.permission_hint AS goi_y_quyen, count(*) AS so_nguoi_chua_co_vai
FROM hr_employee e
JOIN edu_hr_position p ON p.id = e.position_id
LEFT JOIN edu_hr_vtvl vt ON vt.id = p.vtvl_id
WHERE NOT EXISTS (
        SELECT 1 FROM edu_hr_role_assignment a
         WHERE a.employee_id = e.id AND a.active
           AND a.date_from <= (now() AT TIME ZONE 'Asia/Bangkok')::date
           AND (a.date_to IS NULL OR a.date_to >= (now() AT TIME ZONE 'Asia/Bangkok')::date))
GROUP BY p.name, vt.code, p.permission_hint
ORDER BY so_nguoi_chua_co_vai DESC, p.name;

\echo
\echo ========== [A2] VAI TRÒ CHƯA CÓ BỔ NHIỆM ĐI KÈM ==========
\echo Mỗi vai do Ma trận hoặc Điều chuyển tạo phải có một dòng Bổ nhiệm chỉ đọc (assignment_id). MONG ĐỢI 0 dòng.
SELECT a.id AS vai_id, e.staff_code AS ma_nhan_su, e.name AS ho_ten, a.role AS loai_vai,
       concat_ws(' – ', d.unit_code, COALESCE(d.name->>'vi_VN', d.name->>'en_US')) AS don_vi, a.date_from AS tu_ngay, a.date_to AS den_ngay, a.decision_no AS so_qd, a.source AS nguon
FROM edu_hr_role_assignment a
JOIN hr_employee e ON e.id = a.employee_id
LEFT JOIN hr_department d ON d.id = a.department_id
WHERE a.active
  AND NOT EXISTS (SELECT 1 FROM edu_hr_appointment b WHERE b.assignment_id = a.id)
ORDER BY a.date_from DESC, a.id;

\echo
\echo ========== [A3] NGƯỜI CÓ VTVL NHƯNG CHƯA CÓ BẬC ==========
\echo Chỉ tính VTVL có bậc riêng (grade_mode = own); VTVL "giữ bậc đang giữ" (HT55) không cần bậc. Phiên bản hiện hành.
SELECT e.staff_code AS ma_nhan_su, e.name AS ho_ten, concat_ws(' – ', d.unit_code, COALESCE(d.name->>'vi_VN', d.name->>'en_US')) AS don_vi, vt.code AS ma_vtvl, vt.title AS vtvl,
       (SELECT string_agg(g.level::text, ', ' ORDER BY g.level)
          FROM edu_hr_vtvl_grade_rel r JOIN edu_hr_grade g ON g.id = r.grade_id WHERE r.vtvl_id = vt.id) AS cac_bac_hop_le,
       e.work_status AS trang_thai
FROM hr_employee e
JOIN hr_version cur ON cur.id = e.current_version_id
JOIN edu_hr_vtvl vt ON vt.id = cur.vtvl_id
LEFT JOIN hr_department d ON d.id = cur.department_id
WHERE cur.grade_id IS NULL
  AND vt.grade_mode = 'own'
  AND EXISTS (SELECT 1 FROM edu_hr_vtvl_grade_rel r WHERE r.vtvl_id = vt.id)
ORDER BY vt.code, e.staff_code;

\echo
\echo ========== [A4] HỒ SƠ CÓ CHỨC VỤ NHƯNG VTVL (VỊ TRÍ VIỆC LÀM) TRÊN HỒ SƠ TRỐNG ==========
\echo Lưu ý: chức vụ quản lý có mã QL riêng (cột ma_ql_cua_chuc_vu); "Vị trí việc làm" trên hồ sơ chỉ nhận mã CM/HT. Hai cột khác ý nghĩa,
\echo nên người quản lý có thể hợp lệ khi VTVL hồ sơ trống. Danh sách này để quyết định có cần điền VTVL chuyên môn cho họ không.
SELECT e.staff_code AS ma_nhan_su, e.name AS ho_ten, concat_ws(' – ', d.unit_code, COALESCE(d.name->>'vi_VN', d.name->>'en_US')) AS don_vi, p.name AS chuc_vu,
       vt.code AS ma_ql_cua_chuc_vu, e.is_lecturer AS giang_vien, e.is_staff AS chuyen_vien, e.work_status AS trang_thai
FROM hr_employee e
JOIN edu_hr_position p ON p.id = e.position_id
LEFT JOIN edu_hr_vtvl vt ON vt.id = p.vtvl_id
LEFT JOIN hr_version cur ON cur.id = e.current_version_id
LEFT JOIN hr_department d ON d.id = cur.department_id
WHERE cur.vtvl_id IS NULL
ORDER BY concat_ws(' – ', d.unit_code, COALESCE(d.name->>'vi_VN', d.name->>'en_US')), e.staff_code;

\echo
\echo ========== [B1] (BỔ SUNG) HAI NGƯỜI CÙNG GIỮ CHỨC VỤ MỘT NGƯỜI Ở MỘT ĐƠN VỊ, CHƯA CÓ VAI ==========
\echo Cần xử lý trước khi tạo vai hàng loạt từ chức vụ cũ: máy chủ chỉ cho một Trưởng đơn vị tại một thời điểm. MONG ĐỢI 0 dòng.
SELECT concat_ws(' – ', d.unit_code, COALESCE(d.name->>'vi_VN', d.name->>'en_US')) AS don_vi, p.name AS chuc_vu, count(*) AS so_nguoi, string_agg(e.staff_code, ', ' ORDER BY e.staff_code) AS cac_ma
FROM hr_employee e
JOIN edu_hr_position p ON p.id = e.position_id AND p.permission_hint = 'truong_don_vi'
JOIN hr_version cur ON cur.id = e.current_version_id
JOIN hr_department d ON d.id = cur.department_id
WHERE e.active
  AND NOT EXISTS (SELECT 1 FROM edu_hr_role_assignment a WHERE a.employee_id = e.id AND a.active)
GROUP BY concat_ws(' – ', d.unit_code, COALESCE(d.name->>'vi_VN', d.name->>'en_US')), p.name
HAVING count(*) > 1
ORDER BY concat_ws(' – ', d.unit_code, COALESCE(d.name->>'vi_VN', d.name->>'en_US'));

\echo
\echo ========== [B2] (BỔ SUNG) CHỨC VỤ CÒN TRÊN HỒ SƠ NHƯNG NGƯỜI ĐÃ NGHỈ VIỆC / NGHỈ HƯU / LƯU TRỮ ==========
SELECT e.staff_code AS ma_nhan_su, e.name AS ho_ten, p.name AS chuc_vu, e.work_status AS trang_thai, e.active AS dang_hoat_dong
FROM hr_employee e
JOIN edu_hr_position p ON p.id = e.position_id
WHERE e.work_status IN ('resigned', 'retired') OR NOT e.active
ORDER BY e.staff_code;

\echo
\echo ========== [B3] (BỔ SUNG) QUYỀN PHẠM VI ĐANG DÙNG KHÔNG GẮN VỚI VAI TRÒ NÀO (cấp tay hoặc di sản) ==========
SELECT g.id AS quyen_id, u.login AS tai_khoan, g.role AS loai_vai, concat_ws(' – ', d.unit_code, COALESCE(d.name->>'vi_VN', d.name->>'en_US')) AS don_vi,
       g.date_from AS tu_ngay, g.date_to AS den_ngay
FROM edu_hr_scope_grant g
JOIN res_users u ON u.id = g.user_id
LEFT JOIN hr_department d ON d.id = g.department_id
WHERE g.active
  AND NOT EXISTS (SELECT 1 FROM edu_hr_role_assignment a WHERE a.grant_id = g.id)
ORDER BY u.login, g.id;

\echo
\echo ========== [B4] (BỔ SUNG) CHỨC VỤ TRÊN HỒ SƠ ĐƯỢC GHI TỪ ĐÂU: nhật ký thay đổi theo nguồn (để biết chức vụ cũ từ nhập Excel, sửa tay hay vai trò) ==========
SELECT l.source AS nguon, l.field_name AS truong, count(*) AS so_lan, min(l.create_date)::date AS som_nhat, max(l.create_date)::date AS muon_nhat
FROM edu_hr_audit_log l
WHERE l.field_name IN ('position_id', 'position_title')
GROUP BY l.source, l.field_name
ORDER BY so_lan DESC;
