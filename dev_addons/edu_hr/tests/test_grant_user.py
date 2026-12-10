from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tools.safe_eval import safe_eval

from .common import EduHrCase, FROZEN_TODAY


@tagged('post_install', '-at_install', 'edu_hr')
class TestGrantUser(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Emp = cls.env['hr.employee'].with_user(cls.manager)
        cls.lecturer = Emp.create({
            'name': 'Giảng Viên A', 'staff_code': '9601', 'work_email': 'gv.a@t.vn',
            'is_lecturer': True})
        cls.staff = Emp.create({
            'name': 'Chuyên Viên B', 'staff_code': '9602', 'work_email': 'cv.b@t.vn',
            'is_staff': True})
        cls.both = Emp.create({
            'name': 'Cả Hai C', 'staff_code': '9603', 'work_email': 'ch.c@t.vn',
            'is_lecturer': True, 'is_staff': True})
        cls.on_leave = Emp.create({
            'name': 'Tạm Nghỉ D', 'staff_code': '9604', 'work_email': 'tn.d@t.vn',
            'is_staff': True, 'work_status': 'on_leave'})

    def _wizard(self, employees, user=None):
        return self.env['edu.hr.grant.user.wizard'].with_user(user or self.manager).create({
            'employee_ids': [(6, 0, employees.ids)],
        })

    def test_grant_lecturer_only_gets_lecturer_group(self):
        action = self.env.ref('edu_hr.action_grant_user_from_employee')
        self.assertEqual(action.target, 'new')
        context = safe_eval(action.context, {'active_id': self.lecturer.id})
        wiz = self.env[action.res_model].with_user(self.manager).with_context(**context).create({})
        self.assertEqual(wiz.employee_ids, self.lecturer)
        self.assertFalse(self.lecturer.user_id)
        wiz.action_prepare()
        wiz.action_grant()
        user = wiz.line_ids.employee_id.user_id
        self.assertTrue(user)
        self.assertEqual(user.login, 'gv.a@t.vn')
        self.assertTrue(self.lecturer.user_id)
        self.assertTrue(user.has_group('edu_hr.group_edu_hr_lecturer'))
        self.assertFalse(user.has_group('edu_hr.group_edu_hr_staff'))
        self.assertFalse(user.has_group('edu_hr.group_edu_hr_manager'))
        self.assertFalse(user.has_group('base.group_system'))
        self.assertIn('đã xếp thư mời', wiz.line_ids.result)

    def test_grant_staff_gets_staff_group(self):
        wiz = self._wizard(self.staff)
        wiz.action_prepare()
        wiz.action_grant()
        user = self.staff.user_id
        self.assertTrue(user.has_group('edu_hr.group_edu_hr_staff'))
        self.assertFalse(user.has_group('edu_hr.group_edu_hr_lecturer'))

    def test_grant_both_gets_both_groups(self):
        wiz = self._wizard(self.both)
        wiz.action_prepare()
        wiz.action_grant()
        user = self.both.user_id
        self.assertTrue(user.has_group('edu_hr.group_edu_hr_lecturer'))
        self.assertTrue(user.has_group('edu_hr.group_edu_hr_staff'))

    def test_on_leave_skipped(self):
        wiz = self._wizard(self.on_leave)
        wiz.action_prepare()
        wiz.action_grant()
        self.assertFalse(self.on_leave.user_id)
        self.assertIn('Bỏ qua', wiz.line_ids.result)

    def test_existing_user_skipped(self):
        """Nhân sự đã có tài khoản (hoặc tạm nghỉ) không được cấp lần nữa."""
        wiz = self._wizard(self.lecturer | self.on_leave)
        wiz.action_prepare()
        actions = {line.employee_id.id: line.action for line in wiz.line_ids}
        self.assertEqual(actions[self.lecturer.id], 'create')
        self.assertEqual(actions[self.on_leave.id], 'skip')
        wiz.action_grant()
        self.assertTrue(self.lecturer.user_id)
        self.assertFalse(self.on_leave.user_id)
        # Cấp lại: domain của wizard chỉ còn nhân sự chưa có user
        wiz2 = self._wizard(self.lecturer | self.on_leave)
        wiz2.action_prepare()
        # lecturer đã có user nên action_prepare vẫn cho chọn được (nếu client gửi id giả) -> skip
        self.assertTrue(all(line.action == 'skip' for line in wiz2.line_ids
                            if line.employee_id == self.lecturer))

    def test_duplicate_login_prevents_creation(self):
        self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Tài khoản đã có', 'login': 'gv.a@t.vn', 'email': 'gv.a@t.vn',
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])],
        })
        wiz = self._wizard(self.lecturer)
        wiz.action_prepare()
        wiz.action_grant()
        self.assertFalse(self.lecturer.user_id)
        self.assertIn('Lỗi', wiz.line_ids.result)

    def test_manager_cannot_grant_system_group_after(self):
        wiz = self._wizard(self.lecturer)
        wiz.action_prepare()
        wiz.action_grant()
        user = self.lecturer.user_id
        self.assertFalse(user.has_group('base.group_system'))
        self.assertFalse(user.has_group('base.group_erp_manager'))

    def test_plain_user_cannot_run_wizard(self):
        wiz = self.env['edu.hr.grant.user.wizard'].with_user(self.manager).create({})
        with self.assertRaises(AccessError):
            wiz.with_user(self.plain).action_prepare()
        with self.assertRaises(AccessError):
            wiz.with_user(self.plain).action_grant()
        with self.assertRaises(AccessError):
            self.env['edu.hr.grant.user.wizard'].with_user(self.plain).create({})


    def test_no_email_fails_gracefully(self):
        emp = self.env['hr.employee'].with_user(self.manager).create({
            'name': 'Thiếu Email', 'staff_code': '9605', 'is_staff': True})
        wiz = self._wizard(emp)
        wiz.action_prepare()
        wiz.action_grant()
        self.assertFalse(emp.user_id)
        self.assertIn('Lỗi', wiz.line_ids.result)

    def test_link_existing_user(self):
        free_user = self._make_user('free_acc', [self.env.ref('base.group_user').id])
        free_user.email = self.lecturer.work_email
        wiz = self._wizard(self.lecturer)
        wiz.action_prepare()
        wiz.line_ids.action = 'link'
        wiz.line_ids.link_user_id = free_user
        wiz.action_grant()
        self.assertEqual(self.lecturer.user_id, free_user)
        self.assertTrue(free_user.has_group('edu_hr.group_edu_hr_lecturer'))

    def test_employee_resigns_after_prepare(self):
        wiz = self._wizard(self.lecturer)
        wiz.action_prepare()
        self.lecturer.with_user(self.env.ref('base.user_admin')).write({
            'work_status': 'resigned',
            'work_status_date': FROZEN_TODAY,
            'work_status_reason': 'Nghỉ việc sau khi chuẩn bị danh sách',
        })
        wiz.action_grant()
        self.assertFalse(self.lecturer.user_id)
        self.assertIn('Lỗi', wiz.line_ids.result)

    def test_link_rechecks_employee_and_email(self):
        free_user = self._make_user('free_acc', [self.env.ref('base.group_user').id])
        wiz = self._wizard(self.lecturer)
        wiz.action_prepare()
        wiz.line_ids.write({'action': 'link', 'link_user_id': free_user.id})
        wiz.action_grant()
        self.assertFalse(self.lecturer.user_id)
        self.assertIn('Email công việc phải khớp', wiz.line_ids.result)

        free_user.email = self.lecturer.work_email
        wiz = self._wizard(self.lecturer)
        wiz.action_prepare()
        wiz.line_ids.write({'action': 'link', 'link_user_id': free_user.id})
        original = self._make_user('original_acc', [self.env.ref('base.group_user').id])
        self.lecturer.write({'user_id': original.id})
        wiz.action_grant()
        self.assertEqual(self.lecturer.user_id, original)
        self.assertIn('đã có tài khoản', wiz.line_ids.result)
        self.assertFalse(free_user.has_group('edu_hr.group_edu_hr_lecturer'))
