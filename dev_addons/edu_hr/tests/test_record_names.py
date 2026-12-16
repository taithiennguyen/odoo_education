"""Tên hiển thị của bản ghi trong các màn hình MỚI không lộ tên kỹ thuật.

Lỗi nhìn thấy: báo cáo "Kiểm tra tỷ lệ bậc nghề nghiệp" hiện `edu.hr.grade.report,NewId_0x…` ở tiêu đề.
"""
import re

from odoo.tests import TransactionCase, tagged

TECHNICAL_NAME = re.compile(r'^edu\.hr\.[\w.]+,|NewId')


@tagged('post_install', '-at_install', 'edu_hr')
class TestRecordNamesAreReadable(TransactionCase):

    def assertReadable(self, record, expected=None):
        name = record.display_name
        self.assertFalse(TECHNICAL_NAME.search(name or ''), 'Tên hiển thị lộ tên kỹ thuật: %r' % name)
        self.assertTrue(name and name.strip(' –·'), 'Tên hiển thị trống: %r' % name)
        if expected:
            self.assertEqual(name, expected)

    def test_the_check_report_has_a_vietnamese_title(self):
        report = self.env['edu.hr.grade.report'].create({})
        self.assertReadable(report, 'Kiểm tra tỷ lệ bậc nghề nghiệp')
        self.assertReadable(self.env['edu.hr.grade.report'].new({}), 'Kiểm tra tỷ lệ bậc nghề nghiệp')

    def test_the_import_wizard_and_history_have_vietnamese_names(self):
        self.assertReadable(self.env['edu.hr.quota.import.wizard'].create({}), 'Nhập tỷ lệ bậc và biên chế (Excel)')
        history = self.env['edu.hr.quota.import.history'].sudo().create({'version': 'Bản thử', 'filename': 'x.xlsx'})
        self.assertReadable(history)
        self.assertIn('Bản thử', history.display_name)

    def test_quota_and_headcount_names_say_which_vtvl_grade_and_year(self):
        vtvl = self.env.ref('edu_hr.vtvl_ht49')
        grade = self.env.ref('edu_hr.grade_3')
        quota = self.env['edu.hr.grade.quota'].new({'vtvl_id': vtvl.id, 'grade_id': grade.id, 'year': 2027})
        self.assertReadable(quota, 'HT49 · Bậc 3 · 2027')
        head = self.env['edu.hr.vtvl.headcount'].new({'vtvl_id': vtvl.id, 'year': 2027})
        self.assertReadable(head, 'HT49 · 2027')

    def test_a_role_assignment_names_the_person_role_and_unit(self):
        employee = self.env['hr.employee'].create({'name': 'Nguyễn Văn Thử', 'is_lecturer': True})
        unit = self.env['hr.department'].create({'name': 'Khoa Thử tên'})
        record = self.env['edu.hr.role.assignment'].new({'employee_id': employee.id, 'role': 'head_faculty', 'department_id': unit.id})
        self.assertReadable(record)
        for part in ('Nguyễn Văn Thử', 'Khoa Thử tên'):
            self.assertIn(part, record.display_name)
        self.assertReadable(self.env['edu.hr.role.assignment'].new({}), 'Vai trò nhân sự')

    def test_the_read_only_screens_have_names(self):
        self.assertReadable(self.env['edu.hr.capability.screen'].new({}), 'Bảng quyền theo vai')
