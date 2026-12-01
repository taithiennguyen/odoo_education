from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import EduHrCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestProcesses(EduHrCase):
    """8 nhóm quá trình: tạo, ràng buộc, cô lập giữa các nhân sự."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.dept_a = env['hr.department'].create({'name': 'Khoa A Test', 'unit_code': 'KTEST_A'})
        cls.dept_b = env['hr.department'].create({'name': 'Khoa B Test', 'unit_code': 'KTEST_B'})
        cls.emp = env['hr.employee'].create({
            'name': 'Nhân Sự Quá Trình', 'staff_code': '9600', 'work_email': 'qt@t.vn',
            'is_lecturer': True, 'is_staff': True, 'department_id': cls.dept_a.id,
        })
        cls.other = env['hr.employee'].create({
            'name': 'Nhân Sự Khác', 'staff_code': '9601', 'work_email': 'nk2@t.vn',
            'is_staff': True, 'department_id': cls.dept_b.id,
        })

    def test_create_all_processes(self):
        env = self.env
        env['edu.hr.salary.history'].create({
            'employee_id': self.emp.id, 'date_from': '2020-01-01',
            'salary_grade_code': '01.003', 'coefficient': 3.66})
        env['edu.hr.personal.history'].create({
            'employee_id': self.emp.id, 'year_from': 2005, 'year_to': 2010,
            'content': 'Sống tại Huế'})
        env['edu.hr.work.history'].create({
            'employee_id': self.emp.id, 'date_from': '2010-01-01', 'date_to': '2015-12-31',
            'content': 'Giảng dạy tại trường X'})
        env['edu.hr.training'].create({
            'employee_id': self.emp.id, 'year_start': 2006, 'year_end': 2010,
            'training_level': 'Đại học'})
        env['edu.hr.refresher'].create({
            'employee_id': self.emp.id, 'date_from': '2021-03-01', 'date_to': '2021-03-10',
            'content': 'Kỹ năng sư phạm', 'place': 'ĐH Sư phạm', 'certificate': 'CC-2021'})
        env['edu.hr.appointment'].create({
            'employee_id': self.emp.id, 'decision_no': 'QĐ-01', 'date': '2022-01-01',
            'position_title': 'Trưởng bộ môn', 'allowance_coefficient': 0.5})
        env['edu.hr.reward'].create({
            'employee_id': self.emp.id, 'decision_no': 'QĐ-02', 'date': '2023-01-01',
            'reward_type': 'Chiến sĩ thi đua', 'reason': 'Hoàn thành xuất sắc'})
        env['edu.hr.discipline'].create({
            'employee_id': self.emp.id, 'decision_no': 'QĐ-03', 'date': '2019-01-01',
            'discipline_type': 'Nhắc nhở', 'reason': 'Đi muộn'})
        total = sum(self.env[m].search_count([('employee_id', '=', self.emp.id)]) for m in (
            'edu.hr.salary.history', 'edu.hr.personal.history', 'edu.hr.work.history',
            'edu.hr.training', 'edu.hr.refresher', 'edu.hr.appointment', 'edu.hr.reward',
            'edu.hr.discipline'))
        self.assertEqual(total, 8)

    def test_personal_history_year_constraint(self):
        with self.assertRaises(ValidationError):
            self.env['edu.hr.personal.history'].create({
                'employee_id': self.emp.id, 'year_from': 2010, 'year_to': 2000})

    def test_processes_are_isolated_per_employee(self):
        """Trang cá nhân chỉ trả quá trình của chính mình."""
        self.env['edu.hr.reward'].create({
            'employee_id': self.other.id, 'reward_type': 'CỦA NGƯỜI KHÁC'})
        self.env['edu.hr.reward'].create({
            'employee_id': self.emp.id, 'reward_type': 'CỦA TÔI'})
        self.emp.write({'user_id': self.manager.id})
        page = self.env['edu.hr.personal.view'].with_user(self.manager).get_personal_page()
        rewards = [p for p in page['processes'] if p['title'] == 'Khen thưởng'][0]
        contents = [r['content'] for r in rewards['rows']]
        self.assertIn('CỦA TÔI', contents)
        self.assertFalse([c for c in contents if 'CỦA NGƯỜI KHÁC' in c])

    def test_plain_user_cannot_read_process_models(self):
        """Nhân sự thường không đọc trực tiếp các model quá trình."""
        self.env['edu.hr.salary.history'].create({
            'employee_id': self.emp.id, 'date_from': '2020-01-01', 'coefficient': 2.34})
        self.assertDenied(lambda: self.env['edu.hr.salary.history'].with_user(
            self.plain).search_read([], ['coefficient']))
        self.assertDenied(lambda: self.env['edu.hr.reward'].with_user(
            self.plain).create({'employee_id': self.emp.id, 'reward_type': 'TỰ KHAI'}))

    def test_plain_user_still_sees_processes_on_personal_page(self):
        """Dù không đọc được ORM trực tiếp, trang cá nhân vẫn trả quá trình của mình."""
        self.env['edu.hr.training'].create({
            'employee_id': self.emp.id, 'year_start': 2006, 'year_end': 2010,
            'training_level': 'Thạc sĩ'})
        self.emp.write({'user_id': self.plain.id})
        page = self.env['edu.hr.personal.view'].with_user(self.plain).get_personal_page()
        training = [p for p in page['processes'] if p['title'] == 'Đào tạo'][0]
        self.assertIn('Thạc sĩ', [r['content'] for r in training['rows']])
