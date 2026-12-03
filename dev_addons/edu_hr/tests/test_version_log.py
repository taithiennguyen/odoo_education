from datetime import timedelta

from odoo import fields
from odoo.tests import tagged

from .common import EduHrCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestVersionLog(EduHrCase):
    """Nhật ký thay đổi hr.version: đơn vị, chức danh, ngày hiệu lực (hạng mục B3-5)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Dept = cls.env['hr.department']
        cls.dept_a = Dept.create({'name': 'Phòng nhật ký A'})
        cls.dept_b = Dept.create({'name': 'Phòng nhật ký B'})
        cls.dept_c = Dept.create({'name': 'Phòng nhật ký C'})
        cls.job_a, cls.job_b = cls.env['hr.job'].create([
            {'name': 'Chức danh nhật ký A'}, {'name': 'Chức danh nhật ký B'},
        ])
        cls.employee = cls.env['hr.employee'].create({
            'name': 'Nhân sự nhật ký công tác', 'staff_code': 'VLOG-1', 'is_staff': True,
            'department_id': cls.dept_a.id, 'job_id': cls.job_a.id,
        })

    def _rows(self, field_name, employee=None):
        return self.env['edu.hr.audit.log'].search([
            ('employee_id', '=', (employee or self.employee).id), ('field_name', '=', field_name),
        ])

    def test_employee_creation_adds_no_version_rows(self):
        self.assertEqual(self._rows('version.create'), self.env['edu.hr.audit.log'])
        self.assertEqual(self._rows('version.department_id'), self.env['edu.hr.audit.log'])

    def test_change_through_employee_is_logged_once_not_twice(self):
        self.employee.write({'department_id': self.dept_b.id})
        self.assertEqual(len(self._rows('department_id')), 1)
        self.assertEqual(self._rows('version.department_id'), self.env['edu.hr.audit.log'])

    def test_new_version_is_logged_with_effective_date(self):
        """create_version sao chép bản cũ rồi mới ghi giá trị mới: có 1 dòng tạo + các dòng đổi giá trị."""
        effective = fields.Date.today() + timedelta(days=5)
        self.employee.create_version({
            'date_version': effective, 'department_id': self.dept_b.id, 'job_id': self.job_b.id,
        })
        created = self._rows('version.create')
        self.assertEqual(len(created), 1)
        self.assertEqual(created.effective_date, effective)
        self.assertEqual(created.user_id, self.env.user)
        department = self._rows('version.department_id')
        self.assertEqual((department.old_value, department.new_value), (self.dept_a.name, self.dept_b.name))
        self.assertEqual(department.effective_date, effective)
        job = self._rows('version.job_id')
        self.assertEqual((job.old_value, job.new_value), (self.job_a.name, self.job_b.name))

    def test_direct_version_creation_records_its_values(self):
        effective = fields.Date.today() + timedelta(days=9)
        self.env['hr.version'].create({
            'employee_id': self.employee.id, 'date_version': effective,
            'department_id': self.dept_c.id, 'job_id': self.job_b.id,
        })
        row = self._rows('version.create')
        self.assertEqual(len(row), 1)
        self.assertIn(self.dept_c.name, row.new_value)
        self.assertIn(self.job_b.name, row.new_value)
        self.assertEqual(row.effective_date, effective)

    def test_direct_version_edit_logs_before_after(self):
        version = self.employee.version_ids.sorted('date_version')[-1]
        version.write({'department_id': self.dept_c.id, 'job_id': self.job_b.id})
        department = self._rows('version.department_id')
        self.assertEqual((department.old_value, department.new_value),
                         (self.dept_a.name, self.dept_c.name))
        job = self._rows('version.job_id')
        self.assertEqual((job.old_value, job.new_value), (self.job_a.name, self.job_b.name))
        self.assertEqual(department.effective_date, version.date_version)

    def test_effective_date_change_is_logged(self):
        version = self.employee.version_ids.sorted('date_version')[-1]
        old = version.date_version
        new = old - timedelta(days=1)
        version.write({'date_version': new})
        row = self._rows('version.date_version')
        self.assertEqual((row.old_value, row.new_value), (fields.Date.to_string(old), fields.Date.to_string(new)))

    def test_untracked_fields_and_unchanged_values_write_nothing(self):
        version = self.employee.version_ids.sorted('date_version')[-1]
        before = self.env['edu.hr.audit.log'].search_count([])
        version.write({'department_id': self.dept_a.id})        # không đổi
        self.assertEqual(self.env['edu.hr.audit.log'].search_count([]), before)

    def test_unmanaged_employee_is_not_logged(self):
        plain = self.env['hr.employee'].create({'name': 'Luồng chuẩn', 'department_id': self.dept_a.id})
        plain.version_ids.sorted('date_version')[-1].write({'department_id': self.dept_b.id})
        plain.create_version({'date_version': fields.Date.today() + timedelta(days=3)})
        self.assertFalse(self.env['edu.hr.audit.log'].search_count([('employee_id', '=', plain.id)]))
