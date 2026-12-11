"""Đo hiệu năng NCKH → KPI ở quy mô hàng nghìn nhân sự trên DB THỬ NGHIỆM đã có dữ liệu `seed_kpi_demo.py` (có COMMIT thật).

  & "C:\\Program Files\\Odoo 19.0.20261102\\python\\python.exe" -I -X utf8 scripts\\perf_kpi_clean.py edu_hr_test_clean 1000,3000,5000

Khác `edu_hr_kpi/tests/test_performance_kpi.py` (giao dịch không commit, DB trống): ở đây dữ liệu được ghi thật, mỗi thao tác đo gồm cả
`flush` và `commit`, có chỉ mục và ANALYZE như DB thật, trên nền 64 nhân sự + 3 kỳ của seed. Dùng kỳ 2026-2027 (kỳ nháp của seed).
Chỉ chạy trên `edu_hr_test*` (từ chối `edu_hr_test_copy`). Mỗi quy mô cộng dồn vào quy mô trước (thêm người, thêm công trình đã duyệt
cho một phần ba số người mới). Sau khi đo xong DB đầy dữ liệu giả: xóa DB thử bằng `drop_edu_hr_test_db.py`.
"""
import os
import sys
import time

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'
if len(sys.argv) not in (2, 3):
    raise SystemExit('Cách dùng: perf_kpi_clean.py <DB edu_hr_test*> [quy mô, ví dụ 1000,3000,5000]')
DB = sys.argv[1]
SIZES = [int(x) for x in (sys.argv[2] if len(sys.argv) == 3 else '1000,3000,5000').split(',')]
if not DB.startswith('edu_hr_test') or DB == 'edu_hr_test_copy':
    raise SystemExit('Từ chối: chỉ chạy trên DB thử nghiệm sạch (edu_hr_test*, không phải edu_hr_test_copy).')

sys.path.insert(0, SERVER)
import odoo  # noqa: E402
from odoo import api  # noqa: E402
from odoo.tools import config  # noqa: E402

os.makedirs(os.path.join(os.environ['TEMP'], 'edu_hr_test'), exist_ok=True)
config.parse_config([
    '-c', os.path.join(SERVER, 'odoo.conf'),
    '--addons-path', r'%s\odoo\addons,D:\ERP_EDUCATION\dev_addons' % SERVER,
    '-d', DB,
    '--logfile', os.path.join(os.environ['TEMP'], 'edu_hr_test', 'perf_kpi_clean.log'),
])
from odoo.modules.registry import Registry  # noqa: E402

QUIET = dict(tracking_disable=True, mail_notrack=True, mail_create_nolog=True, mail_create_nosubscribe=True,
             no_reset_password=True)
USER_LIMIT, BULK_LIMIT = 3.0, 120.0       # ngưỡng của test_performance_kpi (do tôi đặt, chưa được duyệt)


def measure(registry, uid, func):
    """Chạy `func(env)` trong một cursor mới, tính cả flush + commit; trả (giây, số truy vấn)."""
    with registry.cursor() as cr:
        env = api.Environment(cr, uid, {})
        env.invalidate_all()
        queries = getattr(cr, 'sql_log_count', 0)
        started = time.perf_counter()
        func(env)
        env.flush_all()
        cr.commit()
        return time.perf_counter() - started, getattr(cr, 'sql_log_count', 0) - queries


def main():
    registry = Registry(DB)
    with registry.cursor() as cr:
        env = api.Environment(cr, odoo.SUPERUSER_ID, {})
        if not env['hr.employee'].search_count([('staff_code', '=like', 'KD-%')]):
            raise SystemExit('Chưa có dữ liệu seed: chạy scripts\\seed_kpi_demo.py %s trước.' % DB)
        admin = env['res.users'].search([('login', '=', 'kd_admin@example.invalid')], limit=1)
        head = env['res.users'].search([('login', '=', 'kd_head_ck@example.invalid')], limit=1)
        period = env['edu.hr.kpi.period'].search([('name', 'like', '2026-2027')], limit=1)
        year = period.year_id
        subjects = env['hr.department'].search([('unit_code', '=like', 'KD-%-BM%')], order='id')
        activity = env['edu.hr.research.activity'].search([('standard_hours', '>', 0)], limit=1)
        if not (admin and head and period and subjects and activity):
            raise SystemExit('Thiếu dữ liệu seed cần thiết (admin, trưởng khoa, kỳ 2026-2027, bộ môn, loại hoạt động).')
        admin_id, head_id, period_id, year_id = admin.id, head.id, period.id, year.id
        subject_ids, activity_id = subjects.ids, activity.id
        total = env['hr.employee'].search_count([])
        print('Nền hiện có: %d hồ sơ; kỳ "%s" (%s), %d phiếu.' % (total, period.name, period.state, len(period.sheet_ids)))
    results, order = {}, []

    def record(name, size, limit, outcome):
        if name not in order:
            order.append(name)
        results[(name, size)] = (limit, *outcome)

    created = 0
    for size in SIZES:
        # --- thêm người và công trình đã duyệt (không tính vào số đo)
        base = total + created
        count = size - base
        if count > 0:
            with registry.cursor() as cr:
                env = api.Environment(cr, odoo.SUPERUSER_ID, dict(QUIET))
                employees = env['hr.employee'].create([{
                    'name': 'Nhân sự hiệu năng %05d' % (created + i), 'staff_code': 'KP-%05d' % (created + i),
                    'is_lecturer': i % 3 != 0, 'is_staff': i % 3 == 0 or i % 10 == 0,
                    'department_id': subject_ids[i % len(subject_ids)]} for i in range(count)])
                as_admin = env(user=admin_id, context=dict(QUIET))
                records = as_admin['edu.hr.research.record'].create([{
                    'year_id': year_id, 'activity_id': activity_id, 'name': 'Công trình hiệu năng %d' % emp.id,
                    'quantity': 1.0, 'total_people': 1, 'declarant_id': emp.id,
                    'participant_ids': [(0, 0, {'employee_id': emp.id, 'role': 'main'})]} for emp in employees[::3]])
                records.action_submit()
                records.action_approve()
                env.flush_all()
                cr.execute('ANALYZE hr_employee, hr_version, edu_hr_research_record, edu_hr_research_participant, '
                           'edu_hr_research_summary, edu_hr_kpi_sheet, edu_hr_kpi_sheet_line')
                cr.commit()
            created += count
        print('--- quy mô %d hồ sơ ---' % size, flush=True)
        # --- mở kỳ lần đầu hoặc sinh phiếu bổ sung
        if size == SIZES[0]:
            record('mở kỳ, sinh phiếu', size, BULK_LIMIT, measure(registry, admin_id, lambda e: e['edu.hr.kpi.period'].browse(period_id).action_open()))
        else:
            record('sinh phiếu bổ sung (người mới)', size, BULK_LIMIT,
                   measure(registry, admin_id, lambda e: e['edu.hr.kpi.period'].browse(period_id).action_generate_sheets()))
        report = 'edu.hr.kpi.report'
        service = 'edu.hr.kpi.service'
        cases = [
            ('dashboard: Admin', admin_id, lambda e: e[report].get_dashboard(period_id)),
            ('dashboard: Trưởng khoa', head_id, lambda e: e[report].get_dashboard(period_id)),
            ('báo cáo: Admin', admin_id, lambda e: e[report].get_report(period_id)),
            ('báo cáo: Trưởng khoa', head_id, lambda e: e[report].get_report(period_id)),
            ('danh sách phiếu: Trưởng khoa', head_id, lambda e: e[service].list_unit_sheets(period_id, 'in_progress')),
            ('tổng quan: Admin', admin_id, lambda e: e[service].get_overview(period_id)),
        ]
        for name, uid, func in cases:
            measure(registry, uid, func)                        # làm nóng bộ đệm đăng ký, không tính
            record(name, size, USER_LIMIT, measure(registry, uid, func))

        def approve_one(env, size=size):
            employee = env['hr.employee'].search([('staff_code', '=', 'KP-00001')], limit=1)
            rec = env['edu.hr.research.record'].create({
                'year_id': year_id, 'activity_id': activity_id, 'name': 'Công trình đo %d lúc %.3f' % (size, time.time()),
                'quantity': 1.0, 'total_people': 1, 'declarant_id': employee.id,
                'participant_ids': [(0, 0, {'employee_id': employee.id, 'role': 'main'})]})
            rec.action_submit()
            rec.action_approve()
        measure(registry, admin_id, approve_one)                # làm nóng
        record('duyệt một công trình (đồng bộ phiếu)', size, USER_LIMIT, measure(registry, admin_id, approve_one))
    # --- khóa năm NCKH rồi kỳ KPI ở quy mô cuối
    record('khóa năm NCKH', SIZES[-1], BULK_LIMIT, measure(registry, admin_id, lambda e: e['edu.hr.academic.year'].browse(year_id).action_lock()))
    record('khóa kỳ (chụp giờ NCKH)', SIZES[-1], BULK_LIMIT, measure(registry, admin_id, lambda e: e['edu.hr.kpi.period'].browse(period_id).action_lock()))

    header = '%-42s' % 'Tình huống' + ''.join(' %9s %7s' % ('t@%d' % s, 'q@%d' % s) for s in SIZES)
    print('\n' + header)
    problems = []
    for name in order + ['khóa năm NCKH', 'khóa kỳ (chụp giờ NCKH)']:
        cells = ''
        for size in SIZES:
            limit, elapsed, queries = results.get((name, size), (None, None, None))
            cells += ' %8.3fs %7d' % (elapsed, queries) if elapsed is not None else ' %9s %7s' % ('-', '-')
            if limit is not None and elapsed is not None and elapsed >= limit:
                problems.append('%s @%d: %.3fs ≥ %.0fs' % (name, size, elapsed, limit))
        print('%-42s%s' % (name, cells))
    print('\nVượt ngưỡng (người dùng < %.0fs, hàng loạt < %.0fs): %s' % (USER_LIMIT, BULK_LIMIT, problems or 'không'))
    sys.exit(1 if problems else 0)


main()
