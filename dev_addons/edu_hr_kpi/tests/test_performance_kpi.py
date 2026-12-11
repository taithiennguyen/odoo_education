"""GĐ6b: hiệu năng NCKH → KPI ở 2.000 nhân sự (mở kỳ sinh phiếu, duyệt NCKH cập nhật phiếu, dashboard, báo cáo, danh sách đơn vị, khóa kỳ).

Ngưỡng do tôi đặt, chưa được duyệt: thao tác của người dùng (duyệt một bản ghi, dashboard, báo cáo, danh sách) < 3 giây; thao tác hàng loạt
của Admin (mở kỳ, khóa kỳ) < 120 giây. Số truy vấn của thao tác một bản ghi không được tăng khi số phiếu từ 500 lên 2.000.

KHÔNG chạy trong bộ test thường (tốn vài phút, đo thời gian nên phụ thuộc máy và tải): bị bỏ qua trừ khi đặt biến môi trường
`EDU_HR_RUN_PERF=1`. Cách chạy: `$env:EDU_HR_RUN_PERF='1'; .\\scripts\\run_edu_hr_tests.ps1 -Modules edu_hr_research,edu_hr_kpi -Tags edu_hr_kpi_perf`.
(Thẻ `-standard` không đủ: thẻ module `/edu_hr_kpi` của lần chạy đầy đủ vẫn chọn test này; ngày 11/12/2026 nó chạy trong lần hồi quy
đầy đủ trên DB đã đầy dữ liệu của các test khác và vượt ngưỡng 3 giây ở dashboard.) Đo bằng đồng hồ thật của freezegun.
Đo ở quy mô thật trên DB có dữ liệu giao dịch: `scripts\\perf_kpi_clean.py`.
"""
import logging
import os
import unittest

import freezegun.api as freezegun_api

from odoo.tests import tagged

from .sheet_common import SheetCase

_logger = logging.getLogger(__name__)

SIZES = (500, 2000)
USER_LIMIT = 3.0
BULK_LIMIT = 120.0
QUIET = dict(tracking_disable=True, mail_notrack=True, mail_create_nolog=True)


@unittest.skipUnless(os.environ.get('EDU_HR_RUN_PERF') == '1', 'Đo hiệu năng: chỉ chạy khi đặt EDU_HR_RUN_PERF=1')
@tagged('post_install', '-at_install', '-standard', 'edu_hr_kpi_perf')
class TestPerformanceKpi(SheetCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.units = [cls.subject_a, cls.subject_a2, cls.subject_b, cls.center]
        cls.total = 0
        cls.report = cls.env['edu.hr.kpi.report']

    def measure(self, func):
        self.env.flush_all()
        self.env.invalidate_all()
        queries = self.env.cr.sql_log_count
        started = freezegun_api.real_perf_counter()
        func()
        return freezegun_api.real_perf_counter() - started, self.env.cr.sql_log_count - queries

    def grow_to(self, size):
        base, count = self.total, size - self.total
        employees = self.env['hr.employee'].with_context(**QUIET).create([{
            'name': 'Nguyễn Văn Thử %05d' % (base + i), 'staff_code': 'KP-%05d' % (base + i),
            'is_lecturer': i % 3 != 0, 'is_staff': i % 3 == 0 or i % 10 == 0,
            'department_id': self.units[i % len(self.units)].id} for i in range(count)])
        # Một phần ba người có công trình NCKH đã duyệt (mỗi người một công trình, duyệt cả lô một lần).
        records = self.env['edu.hr.research.record'].with_user(self.admin).with_context(**QUIET).create([{
            'year_id': self.year.id, 'activity_id': self.act_main.id, 'name': 'Công trình perf %d' % emp.id,
            'quantity': 1.0, 'total_people': 1, 'declarant_id': emp.id,
            'participant_ids': [(0, 0, {'employee_id': emp.id, 'role': 'main'})]} for emp in employees[::3]])
        records.action_submit()
        records.action_approve()
        self.env.flush_all()
        self.env.cr.execute('ANALYZE hr_employee, hr_version, edu_hr_research_record, edu_hr_research_participant, '
                            'edu_hr_research_summary')
        self.total = size

    def test_research_to_kpi_chain_at_500_and_2000_staff(self):
        results, order = {}, []

        def record(name, size, limit, outcome):
            if name not in order:
                order.append(name)
            results[(name, size)] = (limit, *outcome)

        for size in SIZES:
            self.grow_to(size)
            if size == SIZES[0]:
                record('mở kỳ, sinh phiếu', size, BULK_LIMIT, self.measure(self.period.action_open))
            else:
                record('sinh phiếu bổ sung (người mới)', size, BULK_LIMIT, self.measure(self.period.action_generate_sheets))
            employee, warm = self.env['hr.employee'].search([('staff_code', 'in', ('KP-00001', 'KP-00002'))], order='staff_code')
            self.approve_hours(warm, year=self.year, name='Công trình làm nóng %d' % size)      # làm nóng bộ đệm, không tính
            cases = [
                ('duyệt một công trình (đồng bộ phiếu)', lambda: self.approve_hours(
                    employee, year=self.year, name='Công trình đo %d' % size)),
                ('dashboard: Admin', lambda: self.report.with_user(self.admin).get_dashboard(self.period.id)),
                ('dashboard: Trưởng khoa', lambda: self.report.with_user(self.head_a).get_dashboard(self.period.id)),
                ('báo cáo: Admin', lambda: self.report.with_user(self.admin).get_report(self.period.id)),
                ('báo cáo: Trưởng khoa', lambda: self.report.with_user(self.head_a).get_report(self.period.id)),
                ('danh sách phiếu: Trưởng khoa', lambda: self.call_kpi(
                    self.head_a, 'list_unit_sheets', self.period.id, 'in_progress')),
                ('tổng quan: Admin', lambda: self.call_kpi(self.admin, 'get_overview', self.period.id)),
            ]
            for name, func in cases:
                if not name.startswith('duyệt'):
                    self.measure(func)                            # làm nóng bộ đệm đăng ký, không tính
                record(name, size, USER_LIMIT, self.measure(func))
        record('khóa kỳ (chụp giờ NCKH)', SIZES[1], BULK_LIMIT, self.measure(self.period.action_lock))
        lines = ['%-42s %8s %8s %8s %8s' % ('Tình huống', 't@500', 'q@500', 't@2000', 'q@2000')]
        problems = []
        for name in order:
            cells = []
            for size in SIZES:
                limit, elapsed, queries = results.get((name, size), (None, None, None))
                cells += ['%7.3fs' % elapsed if elapsed is not None else '       -',
                          '%8d' % queries if queries is not None else '       -']
                if limit is not None and elapsed >= limit:
                    problems.append('%s @%d: %.3fs ≥ %.0fs' % (name, size, elapsed, limit))
            lines.append('%-42s %s %s %s %s' % ((name,) + tuple(cells)))
            if name.startswith('duyệt') and results[(name, SIZES[1])][2] > results[(name, SIZES[0])][2]:
                problems.append('%s: số truy vấn tăng %d → %d' % (
                    name, results[(name, SIZES[0])][2], results[(name, SIZES[1])][2]))
        _logger.info('GĐ6b – hiệu năng NCKH → KPI:\n%s', '\n'.join(lines))
        self.assertFalse(problems, 'Vượt ngưỡng:\n%s\n\n%s' % ('\n'.join(problems), '\n'.join(lines)))
