# -*- coding: utf-8 -*-
"""Di chuyển dữ liệu quá trình cho Đợt D (19.0.2.11.0). Idempotent.

- Lịch sử bản thân / Đào tạo: cột năm cũ (`year_*`, giữ 1 phiên bản nhờ vẫn khai báo trường chỉ đọc) ->
  ngày (từ = 01/01, đến = 31/12) kèm `date_approx = true`. Năm ngoài 1900–2100 (kể cả 0) KHÔNG chuyển.
- Bổ nhiệm: `date_from := date_enjoyed hoặc date`; `department_id` lấy từ bản ghi công tác (hr.version)
  mới nhất có ngày <= `date_from`; không xác định được thì để trống và ghi một dòng vào `note`.
Chỉ đụng các dòng chưa có ngày mới; dòng đã có ngày/đơn vị giữ nguyên. Không xóa dòng, không xóa cột.
"""
import logging

_logger = logging.getLogger(__name__)

YEAR_MIN, YEAR_MAX = 1900, 2100
NOTE_MARKER = 'Chưa xác định đơn vị khi chuyển dữ liệu sang bổ nhiệm theo ngày (Đợt D).'

# (bảng, cột năm bắt đầu, cột năm kết thúc, cột ngày bắt đầu, cột ngày kết thúc, khóa kết quả)
YEAR_TABLES = (
    ('edu_hr_personal_history', 'year_from', 'year_to', 'date_from', 'date_to', 'personal_history'),
    ('edu_hr_training', 'year_start', 'year_end', 'date_start', 'date_end', 'training'),
)


def _has_column(cr, table, column):
    cr.execute("""SELECT 1 FROM information_schema.columns
                  WHERE table_schema = current_schema() AND table_name = %s AND column_name = %s""",
               [table, column])
    return bool(cr.fetchone())


def _convert_years(cr, table, year_start, year_end, date_start, date_end):
    """Trả (số dòng đã chuyển, số giá trị năm không hợp lệ bị bỏ qua)."""
    if not all(_has_column(cr, table, col) for col in (year_start, year_end, date_start, date_end)):
        return 0, 0
    cr.execute("""
        UPDATE {t} SET
            {ds} = CASE WHEN {ds} IS NULL AND {ys} BETWEEN %(lo)s AND %(hi)s
                        THEN make_date({ys}, 1, 1) ELSE {ds} END,
            {de} = CASE WHEN {de} IS NULL AND {ye} BETWEEN %(lo)s AND %(hi)s
                        THEN make_date({ye}, 12, 31) ELSE {de} END,
            date_approx = true
        WHERE ({ds} IS NULL AND {ys} BETWEEN %(lo)s AND %(hi)s)
           OR ({de} IS NULL AND {ye} BETWEEN %(lo)s AND %(hi)s)
    """.format(t=table, ys=year_start, ye=year_end, ds=date_start, de=date_end),
        {'lo': YEAR_MIN, 'hi': YEAR_MAX})
    converted = cr.rowcount
    cr.execute("""
        SELECT COALESCE(SUM((({ys} IS NOT NULL AND {ys} NOT BETWEEN %(lo)s AND %(hi)s)::int
                           + ({ye} IS NOT NULL AND {ye} NOT BETWEEN %(lo)s AND %(hi)s)::int)), 0),
               array_agg(id) FILTER (WHERE ({ys} IS NOT NULL AND {ys} NOT BETWEEN %(lo)s AND %(hi)s)
                                       OR ({ye} IS NOT NULL AND {ye} NOT BETWEEN %(lo)s AND %(hi)s))
        FROM {t}
    """.format(t=table, ys=year_start, ye=year_end), {'lo': YEAR_MIN, 'hi': YEAR_MAX})
    skipped, ids = cr.fetchone()
    if skipped:
        _logger.warning(
            'edu_hr 2.11.0: %s giá trị năm ngoài %s–%s ở %s KHÔNG được chuyển thành ngày (id dòng: %s). '
            'Cần người phụ trách nhập ngày thủ công.', skipped, YEAR_MIN, YEAR_MAX, table, ids)
    return converted, int(skipped)


def _migrate_appointments(cr):
    """Trả số bổ nhiệm đã được điền `date_from`."""
    cr.execute("""
        UPDATE edu_hr_appointment SET date_from = COALESCE(date_enjoyed, date)
        WHERE date_from IS NULL AND COALESCE(date_enjoyed, date) IS NOT NULL
        RETURNING id
    """)
    filled = [row[0] for row in cr.fetchall()]
    if not filled:
        return 0
    # Đơn vị: chỉ cho các dòng vừa được điền ngày ở lần chạy này, theo bản ghi công tác mới nhất tới ngày đó.
    cr.execute("""
        UPDATE edu_hr_appointment a SET department_id = latest.department_id
        FROM (
            SELECT DISTINCT ON (ap.id) ap.id AS appointment_id, v.department_id
            FROM edu_hr_appointment ap
            JOIN hr_version v ON v.employee_id = ap.employee_id AND v.active
                             AND v.date_version <= ap.date_from
            WHERE ap.id = ANY(%s)
            ORDER BY ap.id, v.date_version DESC, v.id DESC
        ) latest
        WHERE a.id = latest.appointment_id AND a.department_id IS NULL
          AND latest.department_id IS NOT NULL
    """, [filled])
    cr.execute("""
        UPDATE edu_hr_appointment SET note = CASE
            WHEN note IS NULL OR note = '' THEN %(m)s ELSE note || E'\n' || %(m)s END
        WHERE id = ANY(%(ids)s) AND department_id IS NULL
          AND (note IS NULL OR position(%(m)s IN note) = 0)
    """, {'m': NOTE_MARKER, 'ids': filled})
    if cr.rowcount:
        _logger.warning(
            'edu_hr 2.11.0: %s bổ nhiệm không xác định được đơn vị (để trống, đã ghi chú vào "Ghi chú").',
            cr.rowcount)
    return len(filled)


def migrate_process_dates(env):
    cr = env.cr
    result = {'skipped_invalid_years': 0}
    for table, y_from, y_to, d_from, d_to, key in YEAR_TABLES:
        result[key], skipped = _convert_years(cr, table, y_from, y_to, d_from, d_to)
        result['skipped_invalid_years'] += skipped
    result['appointment'] = _migrate_appointments(cr)
    env.invalidate_all()
    _logger.info(
        'edu_hr 2.11.0: chuyển năm -> ngày: lịch sử bản thân %(personal_history)s dòng, đào tạo %(training)s '
        'dòng, giá trị năm không hợp lệ bỏ qua %(skipped_invalid_years)s; bổ nhiệm điền từ ngày %(appointment)s dòng.',
        result)
    return result
