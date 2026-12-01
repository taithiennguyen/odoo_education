from odoo.tests import tagged

from odoo.addons.edu_hr.tests.common import EduHrCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestBridge(EduHrCase):
    """Cầu nối OpenEduCat: ánh xạ đơn vị theo mã, liên kết giảng viên 1–1."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.unit = cls.env['hr.department'].create({
            'name': 'Khoa Kinh tế', 'unit_code': 'K_KT'})
        cls.op_dept = cls.env['op.department'].create({
            'name': 'Khoa Kinh tế', 'code': 'K_KT'})
        cls.op_dept_other = cls.env['op.department'].create({
            'name': 'Khoa Cơ khí', 'code': 'K_CK'})

    def test_map_unique_both_sides(self):
        self.env['edu.hr.dept.map'].create({
            'hr_department_id': self.unit.id,
            'op_department_id': self.op_dept.id})
        with self.assertRaises(Exception):
            self.env['edu.hr.dept.map'].create({
                'hr_department_id': self.unit.id,
                'op_department_id': self.op_dept_other.id})
        with self.assertRaises(Exception):
            self.env['edu.hr.dept.map'].create({
                'hr_department_id': self.env['hr.department'].create({
                    'name': 'Khác', 'unit_code': 'K_OTHER'}).id,
                'op_department_id': self.op_dept.id})

    def test_suggest_by_code(self):
        suggestions = self.env['edu.hr.dept.map'].action_suggest_by_code()
        pairs = {(s['hr_department_id'], s['op_department_id']) for s in suggestions}
        self.assertIn((self.unit.id, self.op_dept.id), pairs)

    def test_wizard_creates_mapping(self):
        wiz = self.env['edu.hr.dept.map.wizard'].create({})
        self.assertTrue(wiz.line_ids)
        wiz.action_apply()
        self.assertTrue(self.env['edu.hr.dept.map'].search([
            ('hr_department_id', '=', self.unit.id),
            ('op_department_id', '=', self.op_dept.id)]))

    def test_faculty_employee_link_is_one_to_one(self):
        emp = self.env['hr.employee'].create({
            'name': 'Giảng Viên OE', 'staff_code': '9900', 'work_email': 'oe@t.vn',
            'is_lecturer': True})
        fac = self._faculty('GV OE', emp)
        self.assertEqual(fac.edu_hr_staff_code, '9900')
        with self.assertRaises(Exception):
            self._faculty('GV OE 2', emp)

    def _faculty(self, name, emp):
        """op.faculty bắt buộc first/last name, gender, birth_date (yêu cầu của OpenEduCat)."""
        partner = self.env['res.partner'].create({'name': name})
        return self.env['op.faculty'].create({
            'partner_id': partner.id, 'first_name': name.split()[-1],
            'last_name': name.split()[0], 'gender': 'male',
            'birth_date': '1990-01-01', 'emp_id': emp.id})

    def test_plain_user_cannot_create_mapping(self):
        self.assertDenied(lambda: self.env['edu.hr.dept.map'].with_user(self.plain).create({
            'hr_department_id': self.unit.id, 'op_department_id': self.op_dept.id}))
