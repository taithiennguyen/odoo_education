"""Đợt 2.21: không tạo kiêm nhiệm cho nhân sự đã nghỉ việc/nghỉ hưu hoặc hồ sơ đã lưu trữ (chặn ở mô hình, giống dòng
Kiêm nhiệm của Excel; Thiện duyệt 16/12/2026). Kiêm nhiệm có từ trước khi nghỉ việc vẫn sửa được như cũ.
"""
from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import EduHrCase, sd, system_operation


@tagged('post_install', '-at_install', 'edu_hr')
class TestConcurrentRefusesDepartedStaff(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.admin2 = cls._make_user('cd_admin_two', [
            env.ref('edu_hr.group_edu_hr_manager').id, env.ref('base.group_system').id])
        cls.main = env['hr.department'].create({'name': 'ĐV chính CD', 'unit_code': 'CD_MAIN'})
        cls.other = env['hr.department'].create({'name': 'ĐV kiêm nhiệm CD', 'unit_code': 'CD_X'})
        cls.position = env['edu.hr.position'].create({'name': 'Chuyên viên CD', 'permission_hint': 'khac'})
        cls.Post = env['edu.hr.concurrent.post']
        cls.counter = 0

    @classmethod
    def person(cls):
        cls.counter += 1
        code = 'CD%03d' % cls.counter
        return cls.env['hr.employee'].create({'name': 'Nhân sự %s' % code, 'staff_code': code, 'is_lecturer': True,
                                              'department_id': cls.main.id})

    def leave(self, employee, status):
        employee.with_user(self.admin2).write({
            'work_status': status, 'work_status_date': sd(2026, 11, 1), 'work_status_reason': 'Nghỉ'})

    def vals(self, employee, **extra):
        values = {'employee_id': employee.id, 'department_id': self.other.id, 'position_id': self.position.id,
                  'date_from': sd(2026, 9, 1), 'decision_no': 'QĐ-CD-1'}
        values.update(extra)
        return values

    def test_no_new_post_for_someone_who_resigned_or_retired(self):
        for status in ('resigned', 'retired'):
            with self.subTest(status=status):
                employee = self.person()
                self.leave(employee, status)
                with self.assertRaisesRegex(ValidationError, 'đã nghỉ việc/nghỉ hưu hoặc hồ sơ đã lưu trữ'):
                    self.Post.with_user(self.manager).create(self.vals(employee))

    def test_no_new_post_for_an_archived_profile(self):
        employee = self.person()
        employee.active = False
        with self.assertRaisesRegex(ValidationError, 'đã nghỉ việc/nghỉ hưu hoặc hồ sơ đã lưu trữ'):
            self.Post.with_user(self.manager).create(self.vals(employee))

    def test_a_post_cannot_be_moved_onto_a_departed_profile(self):
        active, departed = self.person(), self.person()
        self.leave(departed, 'resigned')
        post = self.Post.with_user(self.manager).create(self.vals(active))
        with self.assertRaisesRegex(ValidationError, 'đã nghỉ việc/nghỉ hưu hoặc hồ sơ đã lưu trữ'):
            post.with_user(self.manager).write({'employee_id': departed.id})

    def test_a_post_from_before_the_departure_stays_editable(self):
        employee = self.person()
        post = self.Post.with_user(self.manager).create(self.vals(employee))
        self.leave(employee, 'resigned')
        post.with_user(self.manager).write({'note': 'Bổ sung sau khi nghỉ', 'decision_no': 'QĐ-CD-2'})
        self.assertEqual(post.decision_no, 'QĐ-CD-2')

    def test_an_active_or_on_leave_lecturer_still_gets_a_post(self):
        employee, on_leave = self.person(), self.person()
        on_leave.with_user(self.admin2).write({
            'work_status': 'on_leave', 'work_status_date': sd(2026, 11, 1), 'work_status_reason': 'Tạm nghỉ'})
        self.assertTrue(self.Post.with_user(self.manager).create(self.vals(employee)))
        self.assertTrue(self.Post.with_user(self.manager).create(self.vals(on_leave)))

    def test_system_operations_are_not_blocked(self):
        employee = self.person()
        self.leave(employee, 'resigned')
        with system_operation(self.env):
            self.assertTrue(self.Post.create(self.vals(employee)))
