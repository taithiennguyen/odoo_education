from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import EduHrCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestPersonalView(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.manager_emp = env['hr.employee'].with_user(cls.manager).create({
            'name': 'Phụ Trách Test', 'staff_code': '9500', 'work_email': 'pt@t.vn',
            'is_lecturer': True, 'is_staff': True,
            'alias_name': 'Alias PT', 'native_place': 'Huế', 'height': 170, 'weight': 65,
            'health_status': 'Tốt', 'blood_group': 'A+',
        })
        # res.users.employee_id là field computed -> liên kết bằng employee.user_id
        cls.manager_emp.write({'user_id': cls.manager.id})

    def _view(self, user):
        return self.env['edu.hr.personal.view'].with_user(user).create({})

    def test_manager_sees_own_profile(self):
        view = self._view(self.manager)
        self.assertEqual(view.staff_code, '9500')
        self.assertEqual(view.name, 'Phụ Trách Test')
        self.assertEqual(view.alias_name, 'Alias PT')
        self.assertEqual(view.native_place, 'Huế')
        self.assertEqual(view.height, 170)
        self.assertEqual(view.blood_group, 'A+')
        self.assertEqual(view.staff_type_display, 'Cả hai')

    def test_employee_without_link_gets_access_error(self):
        with self.assertRaises(AccessError):
            self._view(self.plain)

    def test_view_keys_to_session_user_not_client(self):
        """Client gửi mã/tên khác cũng bị bỏ qua: dữ liệu luôn lấy từ người đăng nhập."""
        view = self.env['edu.hr.personal.view'].with_user(self.manager).create({
            'staff_code': 'HACK', 'name': 'HACK', 'work_email': 'hack@t.vn'})
        self.assertEqual(view.staff_code, '9500')
        self.assertEqual(view.name, 'Phụ Trách Test')
        self.assertEqual(view.work_email, self.manager_emp.sudo().work_email)
        # Không bản ghi nào bị tạo với dữ liệu giả client gửi
        self.assertFalse(self.env['edu.hr.personal.view'].search([('staff_code', '=', 'HACK')]))

    def test_other_employee_profile_not_accessible(self):
        """Hai tài khoản khác nhau mỗi người chỉ thấy hồ sơ của mình."""
        other_emp = self.env['hr.employee'].with_user(self.manager).create({
            'name': 'Người Khác', 'staff_code': '9501', 'work_email': 'nk@t.vn', 'is_staff': True})
        other_user = self._make_user('other_emp', [self.env.ref('edu_hr.group_edu_hr_staff').id])
        other_emp.write({'user_id': other_user.id})
        mine = self._view(other_user)
        self.assertEqual(mine.staff_code, '9501')
        self.assertEqual(mine.name, 'Người Khác')
        self.assertEqual(mine.staff_type_display, 'Chuyên viên')
        # Người dùng không có hồ sơ liên kết
        with self.assertRaises(AccessError):
            self._view(self.plain)

    def test_plain_user_cannot_create_profile_without_link(self):
        """Người không có hồ sơ liên kết không tạo được bản ghi trang cá nhân."""
        with self.assertRaises(AccessError):
            self.env['edu.hr.personal.view'].with_user(self.plain).create({})

    def test_change_password_is_not_handled_by_module(self):
        """Đổi mật khẩu dùng tính năng có sẵn của Odoo (Tùy chọn cá nhân → Bảo mật);
        module edu_hr không tự xử lý hành động này."""
        view = self.env['edu.hr.personal.view'].with_user(self.manager).create({})
        self.assertNotIn('action_change_password', type(view)._fields)
        self.assertFalse(hasattr(type(view), 'action_change_password'))
        # Trang cá nhân vẫn mở được bình thường (chỉ có nút chuyển vai trò ở header)
        self.assertEqual(view.get_personal_page()['employee']['name'], 'Phụ Trách Test')

    # ------------------------------------------------------------------
    # Trang cá nhân OWL + chuyển vai trò Giảng viên / Chuyên viên
    # ------------------------------------------------------------------
    def _page(self, user, mode=None):
        return self.env['edu.hr.personal.view'].with_user(user).get_personal_page(mode)

    def test_owl_page_payload_for_dual_role(self):
        page = self._page(self.manager)
        self.assertEqual(page['mode'], 'lecturer')  # mặc định: vai trò đầu tiên
        self.assertTrue(page['dual'])
        self.assertEqual([m['key'] for m in page['modes']], ['lecturer', 'staff'])
        self.assertEqual(page['employee']['staff_code'], '9500')
        self.assertEqual(page['employee']['staff_type'], 'Cả hai')
        self.assertEqual(page['employee']['native_place'], 'Huế')
        titles = [g['title'] for g in page['groups']]
        self.assertIn('Chuyên môn giảng dạy', titles)
        self.assertNotIn('Nghiệp vụ chuyên viên', titles)
        self.assertTrue(page['payslip']['rows'])
        # Bảng lương mẫu không chứa số liệu thật
        self.assertTrue(all(r['amount'] == '—' for r in page['payslip']['rows']))

    def test_switch_view_mode_changes_content_only(self):
        """Chuyển vai trò đổi nội dung hiển thị, KHÔNG đổi hồ sơ và KHÔNG đổi nhóm quyền."""
        emp = self.manager_emp.sudo()
        groups_before = self.manager.group_ids.ids
        page = self._page(self.manager, 'staff')
        self.assertEqual(page['mode'], 'staff')
        titles = [g['title'] for g in page['groups']]
        self.assertIn('Nghiệp vụ chuyên viên', titles)
        self.assertNotIn('Chuyên môn giảng dạy', titles)
        payslip = [r['label'] for r in page['payslip']['rows']]
        self.assertIn('Phụ cấp trách nhiệm', payslip)
        self.assertNotIn('Tiền giảng vượt giờ', payslip)
        # Hồ sơ và quyền không bị thay đổi
        self.assertEqual(emp.staff_role, 'both')
        self.assertTrue(emp.is_lecturer)
        self.assertTrue(emp.is_staff)
        self.assertEqual(self.manager.group_ids.ids, groups_before)

    def test_switch_view_mode_rejects_missing_role(self):
        """Người chỉ là Chuyên viên không xem được giao diện Giảng viên."""
        emp = self.env['hr.employee'].with_user(self.manager).create({
            'name': 'Chỉ Chuyên Viên', 'staff_code': '9502', 'work_email': 'cv@t.vn',
            'is_staff': True})
        user = self._make_user('only_staff', [self.env.ref('edu_hr.group_edu_hr_staff').id])
        emp.write({'user_id': user.id})
        page = self._page(user)
        self.assertEqual(page['mode'], 'staff')
        self.assertFalse(page['dual'])
        self.assertEqual([m['key'] for m in page['modes']], ['staff'])
        with self.assertRaises(UserError):
            self._page(user, 'lecturer')
        view = self.env['edu.hr.personal.view'].with_user(user)
        with self.assertRaises(UserError):
            view.switch_view_mode('lecturer')

    def test_switch_view_mode_rejects_invalid_value(self):
        view = self.env['edu.hr.personal.view'].with_user(self.manager)
        with self.assertRaises(UserError):
            view.switch_view_mode('manager')
        with self.assertRaises(UserError):
            self._page(self.manager, 'admin')

    def test_lecturer_only_page_has_no_switch(self):
        emp = self.env['hr.employee'].with_user(self.manager).create({
            'name': 'Chỉ Giảng Viên', 'staff_code': '9503', 'work_email': 'gv@t.vn',
            'is_lecturer': True})
        user = self._make_user('only_lecturer', [self.env.ref('edu_hr.group_edu_hr_lecturer').id])
        emp.write({'user_id': user.id})
        page = self._page(user)
        self.assertEqual(page['mode'], 'lecturer')
        self.assertFalse(page['dual'])

    def test_client_action_registered(self):
        action = self.env.ref('edu_hr.action_personal_page')
        self.assertEqual(action.type, 'ir.actions.client')
        self.assertEqual(action.tag, 'edu_hr_personal_page')
        # Quyền truy cập do menu quyết định (ir.actions.client không có group_ids)
        menu = self.env.ref('edu_hr.menu_personal_view')
        self.assertEqual(menu.action, action)
        self.assertIn(self.env.ref('edu_hr.group_edu_hr_lecturer'), menu.group_ids)
        self.assertIn(self.env.ref('edu_hr.group_edu_hr_staff'), menu.group_ids)

    def test_open_personal_page_keeps_mode_in_context(self):
        view = self.env['edu.hr.personal.view'].with_user(self.manager).with_context(
            edu_hr_view_mode='staff')
        action = view.action_open_personal_page()
        self.assertEqual(action['tag'], 'edu_hr_personal_page')
        self.assertEqual(action['context']['edu_hr_view_mode'], 'staff')

    def test_owl_page_denied_without_employee(self):
        with self.assertRaises(AccessError):
            self._page(self.plain)

