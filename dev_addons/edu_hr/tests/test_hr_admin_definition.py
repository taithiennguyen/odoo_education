"""Đợt I3: định nghĩa duy nhất của "Phụ trách nhân sự" (báo cáo 14, mục 1.2 và 4.9).

Quyết định của chủ dự án: Phụ trách nhân sự = quản trị hệ thống (`base.group_system`) kiêm nhóm `group_edu_hr_manager`.
Không có Phụ trách "thường". Hàm chuẩn: `res.users._edu_is_hr_admin()`.

- Hàm chuẩn đúng cho từng loại tài khoản; các nơi vốn đòi quản trị + nhóm gọi lại hàm này và không đổi hành vi.
- Dashboard và `get_workspace` đòi hàm chuẩn (chặt hơn trước: chỉ có nhóm thì bị từ chối).
- Các màn vẫn chỉ cần nhóm (nhập Excel, cấp tài khoản, tải tệp, báo cáo) KHÔNG đổi.
- Quy tắc thủ tục "chỉ gán nhóm Phụ trách cho Admin" không có chặn kỹ thuật trên form người dùng chuẩn của Odoo (quyết định
  của chủ dự án); ba đường của `edu_hr` (wizard cấp tài khoản, đồng bộ quyền phạm vi, quy tắc Q2) không bao giờ thêm nhóm này.
"""
from freezegun import freeze_time

from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import EduHrCase, sd, st

MANAGER = 'edu_hr.group_edu_hr_manager'
STAFF = 'edu_hr.group_edu_hr_staff'
NOW = st('2026-12-10 03:00:00')        # 10:00 ngày 10/12/2026 giờ Bangkok


@tagged('post_install', '-at_install', 'edu_hr')
class TestHrAdminDefinition(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        manager, system = env.ref(MANAGER).id, env.ref('base.group_system').id
        cls.hr_admin = cls._make_user('i3_hr_admin', [manager, system])
        cls.system_only = cls._make_user('i3_system_only', [system])
        cls.group_only = cls.manager                      # chỉ có nhóm Phụ trách, không phải quản trị
        cls.inactive_hr_admin = env['res.users'].with_context(no_reset_password=True, tracking_disable=True).create({
            'name': 'i3_inactive_admin', 'login': 'i3_inactive_admin@test.local', 'email': 'i3_inactive_admin@test.local',
            'active': False, 'group_ids': [(6, 0, [manager, system])]})
        cls.employee = env['hr.employee'].create({
            'name': 'Nhân sự I3', 'staff_code': 'I3-1', 'is_lecturer': True, 'work_email': 'i3-1@t.vn'})

    # ---------------------------------------------------------------- hàm chuẩn
    def test_the_standard_function_for_each_kind_of_account(self):
        expected = ((self.hr_admin, True), (self.group_only, False), (self.system_only, False),
                    (self.plain, False), (self.inactive_hr_admin, False), (self.env.ref('base.user_admin'), True))
        for user, answer in expected:
            with self.subTest(user=user.login):
                self.assertIs(user._edu_is_hr_admin(), answer)

    def test_the_standard_function_is_the_one_the_existing_admin_only_sites_use(self):
        """Không đổi hành vi: xóa mềm/khôi phục, quyết định nghỉ việc và màn chủ vẫn theo định nghĩa cũ."""
        Employee, Departure = self.env['hr.employee'], self.env['edu.hr.departure']
        for user in (self.hr_admin, self.group_only, self.system_only, self.plain, self.inactive_hr_admin):
            with self.subTest(user=user.login):
                self.assertIs(Employee.with_user(user)._edu_is_administrator(), user._edu_is_hr_admin())
                if user.active:
                    self.assertIs(bool(Departure.with_user(user)._can_confirm_departure()), user._edu_is_hr_admin())
        self.assertEqual(self.hr_admin._edu_hr_home_action(), 'edu_hr.action_edu_hr_org_chart')
        self.assertNotEqual(self.group_only._edu_hr_home_action(), 'edu_hr.action_edu_hr_org_chart')
        chart = self.env['edu.hr.organization.chart']
        self.assertTrue(chart.with_user(self.hr_admin).get_branch())
        with self.assertRaises(AccessError):
            chart.with_user(self.group_only).get_branch()

    # ---------------------------------------------------------------- dashboard và get_workspace chặt hơn
    def test_group_only_account_has_no_dashboard_and_no_dashboard_role(self):
        dash = self.env['edu.hr.dashboard']
        profiles = self.env['edu.hr.scoped.profile']
        self.assertEqual(dash.with_user(self.group_only).get_entries(), [])
        for call in (dash.with_user(self.group_only).get_dashboard,
                     dash.with_user(self.group_only).list_movements,
                     lambda: dash.with_user(self.group_only).list_decisions('reward'),
                     profiles.with_user(self.group_only).get_workspace):
            with self.assertRaises(AccessError):
                call()

    def test_hr_admin_keeps_the_dashboard_and_the_workspace_role(self):
        dash = self.env['edu.hr.dashboard'].with_user(self.hr_admin)
        profiles = self.env['edu.hr.scoped.profile'].with_user(self.hr_admin)
        self.assertEqual([(entry['grant_id'], entry['scope']) for entry in dash.get_entries()], [(0, 'school')])
        self.assertEqual(dash.get_dashboard()['scope']['kind'], 'school')
        self.assertEqual([(item['id'], item['scope']) for item in profiles.get_workspace()], [(0, 'manager')])

    # ---------------------------------------------------------------- các màn vẫn chỉ cần nhóm: không đổi
    def test_screens_that_only_need_the_group_are_unchanged_for_a_group_only_account(self):
        user = self.group_only
        self.assertFalse(user._edu_is_hr_admin())
        Import = self.env['edu.hr.import.wizard'].with_user(user)
        Import.create({})._check_manager()                                           # nhập Excel
        self.env['edu.hr.grant.user.wizard'].with_user(user).create({})._check_manager()   # cấp tài khoản
        reward = self.env['edu.hr.reward'].with_user(user).create({
            'employee_id': self.employee.id, 'decision_no': 'I3-KT', 'reward_type': 'Giấy khen'})
        self.assertTrue(self.env['edu.hr.attachment.access'].with_user(user)._manager_allows(reward))   # tải tệp
        self.employee.with_user(user)._edu_check_private_profile_access()           # báo cáo, timeline

    def test_a_plain_user_is_still_refused_by_those_screens(self):
        with self.assertRaises(AccessError):
            self.env['edu.hr.import.wizard'].with_user(self.plain).create({})
        with self.assertRaises(AccessError):
            self.employee.with_user(self.plain)._edu_check_private_profile_access()


@tagged('post_install', '-at_install', 'edu_hr')
class TestManagerGroupIsNeverGrantedByEduHr(EduHrCase):
    """Chọn (b) của I3: không ràng buộc trên `res.users`; khóa ba đường của `edu_hr` không bao giờ thêm nhóm Phụ trách
    (và cũng không thêm nhóm quản trị hay nhóm Officer của `hr`)."""

    BAD = (MANAGER, 'base.group_system', 'base.group_erp_manager', 'hr.group_hr_user', 'hr.group_hr_manager')

    def assertNoManagerLevelGroup(self, user, msg=''):
        for xmlid in self.BAD:
            self.assertFalse(user.sudo().has_group(xmlid), '%s: %s' % (msg, xmlid))

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.main = env['hr.department'].create({'name': 'ĐV chính I3', 'unit_code': 'I3_MAIN'})
        cls.other = env['hr.department'].create({'name': 'ĐV kiêm nhiệm I3', 'unit_code': 'I3_X'})
        cls.pos = env['edu.hr.position'].create({'name': 'Chức vụ I3'})

    # ---------------------------------------------------------------- wizard cấp tài khoản
    def test_account_wizard_never_adds_the_manager_group(self):
        Emp = self.env['hr.employee'].with_user(self.manager)
        cases = (('I3-W1', {'is_lecturer': True}), ('I3-W2', {'is_staff': True}),
                 ('I3-W3', {'is_lecturer': True, 'is_staff': True}))
        employees = Emp.create([
            {'name': 'Wizard %s' % code, 'staff_code': code, 'work_email': '%s@t.vn' % code.lower(), **flags}
            for code, flags in cases])
        wizard = self.env['edu.hr.grant.user.wizard'].with_user(self.manager).create({
            'employee_ids': [(6, 0, employees.ids)]})
        wizard.action_prepare()
        wizard.action_grant()
        for employee in employees:
            with self.subTest(employee=employee.staff_code):
                self.assertTrue(employee.user_id, wizard.line_ids.mapped('result'))
                self.assertNoManagerLevelGroup(employee.user_id, 'tạo mới')

    def test_account_wizard_linking_an_existing_user_never_adds_the_manager_group(self):
        employee = self.env['hr.employee'].with_user(self.manager).create({
            'name': 'Liên kết I3', 'staff_code': 'I3-L1', 'work_email': 'i3-l1@t.vn', 'is_lecturer': True, 'is_staff': True})
        free_user = self._make_user('i3_free', [self.env.ref('base.group_user').id])
        free_user.email = employee.work_email
        wizard = self.env['edu.hr.grant.user.wizard'].with_user(self.manager).create({'employee_ids': [(6, 0, employee.ids)]})
        wizard.action_prepare()
        wizard.line_ids.write({'action': 'link', 'link_user_id': free_user.id})
        wizard.action_grant()
        self.assertEqual(employee.user_id, free_user)
        self.assertNoManagerLevelGroup(free_user, 'liên kết')

    # ---------------------------------------------------------------- đồng bộ quyền phạm vi
    def test_scope_grant_sync_never_adds_the_manager_group(self):
        faculty = self.env['hr.department'].create({
            'name': 'Khoa I3', 'company_id': self.env.company.id, 'unit_type_id': self.env.ref('edu_hr.unit_type_khoa').id})
        user = self._make_user('i3_scoped', [self.env.ref('base.group_user').id])
        grant = self.env['edu.hr.scope.grant'].create({'user_id': user.id, 'role': 'head_faculty', 'department_id': faculty.id})
        self.assertTrue(user.has_group('edu_hr.group_edu_hr_scoped_user'))
        self.assertNoManagerLevelGroup(user, 'cấp quyền phạm vi')
        grant.active = False
        self.assertFalse(user.has_group('edu_hr.group_edu_hr_scoped_user'))
        self.assertNoManagerLevelGroup(user, 'lưu trữ quyền phạm vi')

    # ---------------------------------------------------------------- quy tắc Q2
    @freeze_time(NOW)
    def test_q2_never_adds_the_manager_group_and_never_removes_it_from_a_group_only_account(self):
        lecturer = self.env.ref('edu_hr.group_edu_hr_lecturer').id
        manager = self.env.ref(MANAGER).id
        plain_account = self._make_user('i3_q2_plain', [lecturer])
        manager_account = self._make_user('i3_q2_manager', [lecturer, manager])
        for account, code in ((plain_account, 'I3-Q1'), (manager_account, 'I3-Q2')):
            with self.subTest(account=account.login):
                employee = self.env['hr.employee'].create({
                    'name': 'Q2 %s' % code, 'staff_code': code, 'is_lecturer': True,
                    'department_id': self.main.id, 'user_id': account.id})
                post = self.env['edu.hr.concurrent.post'].with_user(self.manager).create({
                    'employee_id': employee.id, 'department_id': self.other.id, 'date_from': sd(2026, 12, 10),
                    'date_to': sd(2026, 12, 12), 'position_id': self.pos.id, 'decision_no': 'QĐ-%s' % code})
                self.assertEqual(post.state, 'running')
                # Tài khoản có nhóm Phụ trách là tài khoản được bảo vệ: Q2 không đụng nhóm của họ; tài khoản thường
                # được bật vai chuyên viên (đúng một nhóm), không bao giờ nhận nhóm Phụ trách.
                self.assertEqual(account.sudo().has_group(STAFF), account is plain_account, 'Q2 bật vai chuyên viên')
                self.assertEqual(account.sudo().has_group(MANAGER), account is manager_account, 'Q2 bật: nhóm Phụ trách')
                self.assertFalse(account.sudo().has_group('base.group_system'))
                with freeze_time(st('2026-12-12 17:00:00')):                        # sang ngày 13 giờ Bangkok
                    self.env['edu.hr.concurrent.post']._cron_sync_states()
                    self.assertEqual(post.state, 'ended')
                    self.assertFalse(account.sudo().has_group(STAFF), 'Q2 thu hồi nhóm chuyên viên (nếu đã bật)')
                    self.assertEqual(account.sudo().has_group(MANAGER), account is manager_account,
                                     'Q2 thu hồi: không đụng nhóm Phụ trách')
                    self.assertFalse(account.sudo().has_group('base.group_system'))
