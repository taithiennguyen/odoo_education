"""Đợt H7: sơ đồ tổ chức không được đọc phiên bản công tác của cả công ty chỉ để liệt kê một đơn vị
(số truy vấn khi mở một bộ môn tăng theo số hồ sơ: 3 → 15 → 26 ở 1.000 → 5.000 hồ sơ)."""
from datetime import timedelta
from unittest.mock import patch

from odoo.tests import tagged

from .scope_common import ScopeCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestChartQueryH7(ScopeCase):

    def profiles_model(self):
        return self.env['edu.hr.scoped.profile']

    def make(self, name, code, unit):
        return self.env['hr.employee'].create({
            'name': name, 'staff_code': code, 'is_lecturer': True, 'department_id': unit.id})

    def test_main_versions_can_be_limited_to_departments(self):
        stays = self.make('Ở lại A1', 'H7-STAY', self.subject_a)
        moved = self.make('Đã chuyển sang A2', 'H7-MOVED', self.subject_a)
        moved.create_version({'date_version': self.today + timedelta(days=0), 'department_id': self.subject_a2.id}).write(
            {'department_id': self.subject_a2.id})
        future = self.make('Sắp chuyển', 'H7-FUTURE', self.subject_a)
        future.create_version({'date_version': self.today + timedelta(days=10), 'department_id': self.subject_a2.id})
        found = self.profiles_model()._main_versions(
            self.env.company.id, self.today, department_ids=[self.subject_a.id])
        self.assertIn(stays.id, found)
        self.assertIn(future.id, found)                 # phiên bản tương lai chưa tính
        self.assertNotIn(moved.id, found)               # phiên bản hiện hành đã ở đơn vị khác
        self.assertNotIn(self.emp_b.id, found)          # người ở đơn vị khác hẳn
        self.assertEqual({v.department_id for v in found.values()}, {self.subject_a})
        everything = self.profiles_model()._main_versions(self.env.company.id, self.today)
        self.assertIn(self.emp_b.id, everything)        # không giới hạn: hành vi cũ giữ nguyên

    def test_branch_asks_only_for_the_versions_of_the_opened_unit(self):
        chart = self.env['edu.hr.organization.chart'].with_user(self.rector)
        Profiles = type(self.profiles_model())
        original = Profiles._main_versions
        calls = []

        def spy(model, company_id, today, employee_ids=None, **kwargs):
            calls.append((employee_ids, kwargs))
            return original(model, company_id, today, employee_ids, **kwargs)

        with patch.object(Profiles, '_main_versions', spy):
            result = chart.get_branch(self.subject_a.id)
        self.assertIn('F-A1', {m['staff_code'] for m in result['members']})
        self.assertTrue(calls)
        for employee_ids, kwargs in calls:
            self.assertEqual(kwargs.get('department_ids'), [self.subject_a.id], (employee_ids, kwargs))
