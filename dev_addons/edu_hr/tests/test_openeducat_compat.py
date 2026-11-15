from odoo.tests import tagged

from .common import EduHrCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestOpenEduCatCompat(EduHrCase):
    """edu_hr không được làm hỏng luồng của OpenEduCat (chỉ chạy khi openeducat_core đã cài)."""

    def setUp(self):
        super().setUp()
        if 'op.faculty' not in self.env:
            self.skipTest('openeducat_core chưa được cài trong DB này')

    def _faculty(self, email):
        return self.env['op.faculty'].create({
            'first_name': 'Giảng',
            'last_name': 'Viên',
            'name': 'Giảng Viên',
            'birth_date': '1985-05-05',
            'gender': 'male',
            'email': email,
        })

    def test_faculty_create_employee_still_works(self):
        faculty = self._faculty('gv.compat@test.vn')
        faculty.create_employee()
        employee = faculty.emp_id
        self.assertTrue(employee)
        self.assertEqual(employee.name, 'Giảng Viên')
        # Hồ sơ do OpenEduCat tạo không có mã nhân sự -> không bị ràng buộc của edu_hr
        self.assertFalse(employee.sudo().staff_code)
        self.assertEqual(employee.sudo().work_status, 'active')

    def test_import_links_nothing_to_unrelated_employee(self):
        """Nhập nhân sự không tự gộp vào hồ sơ do OpenEduCat tạo khi email trùng (báo xung đột)."""
        faculty = self._faculty('gv.trung@test.vn')
        faculty.create_employee()
        faculty.emp_id.sudo().work_email = 'gv.trung@test.vn'
        self.import_units()
        data = self.xlsx(
            ['Mã nhân sự', 'Họ và tên', 'Email', 'Mã đơn vị', 'Giảng viên', 'Chuyên viên'],
            [['9100', 'Trùng Email', 'gv.trung@test.vn', 'K_KT', 1, 0]])
        wiz = self.run_import('staff', data, confirm=False)
        self.assertEqual(wiz.line_ids.action, 'conflict')

    def test_group_manager_of_openeducat_not_implied(self):
        """Nhóm Phụ trách nhân sự không kéo theo OpenEduCat Manager (vốn kế thừa quyền quản trị)."""
        oe_manager = self.env.ref('openeducat_core.group_op_back_office_admin')
        implied = self.env.ref('edu_hr.group_edu_hr_manager').all_implied_ids
        self.assertNotIn(oe_manager, implied)
        self.assertFalse(self.manager.has_group('openeducat_core.group_op_back_office_admin'))
