# -*- coding: utf-8 -*-
"""Di chuyển dữ liệu cho Đợt E (19.0.2.12.0). Idempotent, KHÔNG kích hoạt gì và KHÔNG sửa dữ liệu cũ.

- Bỏ ràng buộc unique cũ `(employee_id, effective_date)` của điều chuyển (nay là chỉ mục unique một phần
  bỏ qua quyết định đã hủy/bị thay thế). Chỉ bỏ ràng buộc, không đụng dòng nào.
- Điều chuyển cũ: `transfer_type` = 'unit' khi còn trống.
- Kiêm nhiệm cũ: `legacy_post` = TRUE (không nhận dấu cấp chuyển giao, không giữ vai trò cho kiêm nhiệm mới);
  `state` suy từ ngày (giờ Bangkok) bằng SQL, KHÔNG gọi kích hoạt/thu hồi, nên không đổi cờ
  hay nhóm của ai; dấu cấp (`staff_role_granted`, `staff_group_granted`) = False, tức kiêm nhiệm cũ không
  bao giờ bị tự thu hồi.
- Chỉ ĐẾM và ghi WARNING các dữ liệu xấu (thiếu số quyết định, kiêm nhiệm của người không phải giảng viên,
  kiêm nhiệm trùng đơn vị chính, điều chuyển trùng ngày); không sửa, không xóa.
Không thêm SQL NOT NULL/CHECK lên cột cũ.
"""
import logging

from ..dates import bangkok_today

_logger = logging.getLogger(__name__)

OLD_UNIQUE = 'edu_hr_transfer_transfer_unique_effective'


def drop_legacy_transfer_unique(cr):
    """Bỏ ràng buộc unique cũ nếu còn (pre-migrate). Trả True nếu đã bỏ."""
    cr.execute("""
        SELECT 1 FROM pg_constraint c JOIN pg_class t ON t.oid = c.conrelid
         WHERE t.relname = 'edu_hr_transfer' AND c.conname = %s
    """, [OLD_UNIQUE])
    if not cr.fetchone():
        return False
    cr.execute('ALTER TABLE edu_hr_transfer DROP CONSTRAINT "%s"' % OLD_UNIQUE)
    _logger.info('edu_hr 2.12.0: đã bỏ ràng buộc unique cũ %s (không đổi dữ liệu).', OLD_UNIQUE)
    return True


def _count(cr, query, params=None):
    cr.execute(query, params or [])
    return cr.fetchone()[0]


def migrate_dot_e(env):
    cr = env.cr
    today = bangkok_today(env)
    result = {}

    cr.execute("UPDATE edu_hr_transfer SET transfer_type = 'unit' WHERE transfer_type IS NULL")
    result['transfer_type_set'] = cr.rowcount

    cr.execute("""
        UPDATE edu_hr_concurrent_post SET state = CASE
            WHEN COALESCE(ended_by_scope, FALSE) OR (date_to IS NOT NULL AND date_to < %(today)s) THEN 'ended'
            WHEN date_from > %(today)s THEN 'pending'
            ELSE 'running' END
         WHERE state IS NULL
    """, {'today': today})
    result['state_set'] = cr.rowcount

    cr.execute("""
        UPDATE edu_hr_concurrent_post
           SET staff_role_granted = COALESCE(staff_role_granted, FALSE),
               staff_group_granted = COALESCE(staff_group_granted, FALSE)
         WHERE staff_role_granted IS NULL OR staff_group_granted IS NULL
    """)
    result['markers_reset'] = cr.rowcount

    # Đánh dấu kiêm nhiệm có từ trước Đợt E (chỉ dòng chưa có giá trị): kiêm nhiệm mới luôn được ORM ghi False.
    cr.execute("UPDATE edu_hr_concurrent_post SET legacy_post = TRUE WHERE legacy_post IS NULL")
    result['legacy_marked'] = cr.rowcount

    # --- Chỉ đếm và báo: dữ liệu xấu được giữ nguyên ---
    result['transfer_no_decision'] = _count(
        cr, "SELECT count(*) FROM edu_hr_transfer WHERE decision_no IS NULL OR btrim(decision_no) = ''")
    result['post_no_decision'] = _count(
        cr, "SELECT count(*) FROM edu_hr_concurrent_post WHERE decision_no IS NULL OR btrim(decision_no) = ''")
    result['post_no_position'] = _count(
        cr, "SELECT count(*) FROM edu_hr_concurrent_post WHERE position_id IS NULL")
    result['post_not_lecturer'] = _count(cr, """
        SELECT count(*) FROM edu_hr_concurrent_post p JOIN hr_employee e ON e.id = p.employee_id
         WHERE NOT COALESCE(e.is_lecturer, FALSE)""")
    result['post_same_as_main'] = _count(cr, """
        SELECT count(*) FROM edu_hr_concurrent_post p
          JOIN hr_employee e ON e.id = p.employee_id
          JOIN hr_version v ON v.id = e.current_version_id
         WHERE v.department_id = p.department_id""")
    result['transfer_duplicate_date'] = _count(cr, """
        SELECT count(*) FROM (
            SELECT 1 FROM edu_hr_transfer WHERE state NOT IN ('cancelled', 'superseded')
             GROUP BY employee_id, effective_date HAVING count(*) > 1) d""")
    for key in ('transfer_no_decision', 'post_no_decision', 'post_no_position', 'post_not_lecturer',
                'post_same_as_main', 'transfer_duplicate_date'):
        if result[key]:
            _logger.warning('edu_hr 2.12.0: %s = %s (giữ nguyên, cần người phụ trách xem lại).', key, result[key])
    _logger.info(
        'edu_hr 2.12.0: điều chuyển cũ đặt loại đơn vị %s; trạng thái kiêm nhiệm suy từ ngày %s; dấu cấp đặt lại %s; '
        'kiêm nhiệm cũ đánh dấu legacy_post %s.',
        result['transfer_type_set'], result['state_set'], result['markers_reset'], result['legacy_marked'])
    return result
