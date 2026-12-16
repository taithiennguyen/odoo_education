"""B2: Dashboard ma trận phân quyền mở được bằng trình duyệt thật (tour) với Admin kiêm Phụ trách; người khác bị từ chối."""
from datetime import timedelta

from odoo.tests import tagged
from odoo.tests.common import HttpCase

ACTION = '/odoo/action-edu_hr.action_role_matrix'


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleMatrixUi(HttpCase):

    @classmethod
    def setUpClass(cls):
        try:
            import websocket  # noqa: F401
        except ImportError:
            raise AssertionError(
                'Thiếu websocket-client nên tour trình duyệt sẽ bị bỏ qua âm thầm. Cài vào .pydeps: '
                'python -m pip install --target .pydeps websocket-client (scripts/run_edu_hr_tests.ps1 tự dùng .pydeps).'
            ) from None
        super().setUpClass()
        env = cls.env
        company = env.company.id
        Dept = env['hr.department']
        kind = lambda key: env.ref('edu_hr.unit_type_' + key).id           # noqa: E731
        cls.faculty = Dept.create({'name': 'Khoa Tour B2', 'company_id': company, 'unit_type_id': kind('khoa')})
        cls.subject = Dept.create({'name': 'Bộ môn Tour B2', 'company_id': company, 'unit_type_id': kind('bo_mon'),
                                   'parent_id': cls.faculty.id})
        cls.other = Dept.create({'name': 'Khoa Tour B2 hai', 'company_id': company, 'unit_type_id': kind('khoa')})
        Users = env['res.users'].with_context(no_reset_password=True, tracking_disable=True)

        def user(login, groups):
            return Users.create({'name': login, 'login': login, 'email': '%s@test.local' % login,
                                 'password': login, 'group_ids': [(6, 0, groups)]})

        cls.admin_user = user('b2_ui_admin', [env.ref('edu_hr.group_edu_hr_manager').id, env.ref('base.group_system').id])
        cls.group_only = user('b2_ui_group_only', [env.ref('edu_hr.group_edu_hr_manager').id])
        group_user = env.ref('base.group_user').id
        Employee = env['hr.employee']
        head_user = user('b2_ui_head', [group_user])
        employees = {}
        for name, dept, flags, account in (
                ('Tour B2 An', cls.faculty, {'is_lecturer': True}, head_user),
                ('Tour B2 Bình', cls.faculty, {'is_lecturer': True}, False),
                ('Tour B2 Chi', cls.subject, {'is_staff': True}, False),
                ('Tour B2 Dũng', cls.other, {'is_lecturer': True}, False)):
            employees[name] = Employee.create({
                'name': name, 'staff_code': 'B2-%s' % name[-3:], 'department_id': dept.id,
                'user_id': account.id if account else False, **flags})
        env['edu.hr.role.assignment'].with_user(env.ref('base.user_admin')).sudo().create({
            'employee_id': employees['Tour B2 An'].id, 'role': 'head_faculty', 'department_id': cls.faculty.id,
            'decision_no': 'QĐ-TOUR-1', 'date_from': env['edu.hr.scope.grant']._scope_today()})
        env['edu.hr.role.assignment'].sudo().create({
            'employee_id': employees['Tour B2 Bình'].id, 'role': 'deputy_faculty', 'department_id': cls.faculty.id,
            'decision_no': 'QĐ-TOUR-2', 'date_from': env['edu.hr.scope.grant']._scope_today()})
        for index in range(30):
            Employee.create({'name': 'Trang B2 %02d' % index, 'staff_code': 'PG-B2-%02d' % index,
                             'department_id': cls.other.id, 'is_lecturer': True})
        env.flush_all()

    def test_grid_filters_group_and_positions(self):
        self.start_tour(ACTION, 'edu_hr_role_matrix_grid', login=self.admin_user.login)

    def test_paging_runs_on_the_server(self):
        self.start_tour(ACTION, 'edu_hr_role_matrix_paging', login=self.admin_user.login)

    def test_ticking_replacing_ending_and_flags_in_the_browser(self):
        env = self.env
        Employee = env['hr.employee']
        tick_faculty = env['hr.department'].create({
            'name': 'Khoa Tick B2', 'company_id': env.company.id, 'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        today = env['edu.hr.scope.grant']._scope_today()
        group_user = env.ref('base.group_user').id
        tick = {}
        for name in ('Tick B2 Mới', 'Tick B2 Thay', 'Tick B2 Cũ', 'Tick B2 Cờ'):
            login = 'b2_tick_%d' % len(tick)
            account = env['res.users'].with_context(no_reset_password=True, tracking_disable=True).create({
                'name': login, 'login': login, 'email': '%s@test.local' % login, 'password': login,
                'group_ids': [(6, 0, [group_user])]})
            tick[name] = Employee.create({
                'name': name, 'staff_code': 'TK-%s' % name[-3:], 'department_id': tick_faculty.id,
                'user_id': account.id, 'is_lecturer': True})
        env['edu.hr.role.assignment'].sudo().create({
            'employee_id': tick['Tick B2 Cũ'].id, 'role': 'head_faculty', 'department_id': tick_faculty.id,
            'decision_no': 'QĐ-TICK-CŨ', 'date_from': today - timedelta(days=30)})
        env.flush_all()
        self.start_tour(ACTION, 'edu_hr_role_matrix_tick', login=self.admin_user.login)
        Assignment = self.env['edu.hr.role.assignment'].sudo()
        first = Assignment.search([('employee_id.name', '=', 'Tick B2 Mới')])
        deputy = Assignment.search([('employee_id.name', '=', 'Tick B2 Thay')])
        old = Assignment.search([('employee_id.name', '=', 'Tick B2 Cũ')])
        self.assertEqual((first.role, first.decision_no, first.date_from), ('head_faculty', 'QĐ-TICK-1', today))
        self.assertEqual((first.date_to, first.end_decision_no), (today, 'QĐ-MIỄN-TICK'))   # bỏ tick = kết thúc
        self.assertEqual((deputy.role, deputy.decision_no), ('deputy_faculty', 'QĐ-TICK-2'))
        self.assertEqual(old.date_to, today - timedelta(days=1))          # bị thay thế: kết thúc trước ngày hiệu lực mới
        self.assertTrue(old.active and first.active)                      # không xóa lịch sử
        self.assertFalse(self.env['hr.employee'].search([('name', '=', 'Tick B2 Cờ')]).is_staff)   # Ma trận không ghi cờ

    def test_flag_columns_are_read_only_and_show_the_concurrent_staff_chip(self):
        env = self.env
        today = env['edu.hr.scope.grant']._scope_today()
        faculty = env['hr.department'].create({
            'name': 'Khoa Cờ B2', 'company_id': env.company.id, 'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        other = env['hr.department'].create({
            'name': 'Khoa Cờ B2 hai', 'company_id': env.company.id, 'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        Employee = env['hr.employee']
        lecturer = Employee.create({'name': 'Cờ B2 Giảng viên', 'staff_code': 'CO-001', 'department_id': faculty.id,
                                    'is_lecturer': True})
        officer = Employee.create({'name': 'Cờ B2 Chuyên viên', 'staff_code': 'CO-002', 'department_id': faculty.id,
                                   'is_staff': True})
        both = Employee.create({'name': 'Cờ B2 Kiêm nhiệm', 'staff_code': 'CO-003', 'department_id': faculty.id,
                                'is_lecturer': True})
        position = env['edu.hr.position'].create({'name': 'Chức vụ Cờ B2', 'permission_hint': 'khac'})
        env['edu.hr.concurrent.post'].sudo().create({
            'employee_id': both.id, 'department_id': other.id, 'position_id': position.id,
            'date_from': today, 'decision_no': 'QĐ-CỜ-1'})
        env.flush_all()
        self.assertTrue(both.is_staff, 'kiêm nhiệm đang chạy bật cờ Chuyên viên (ngoại lệ Q2)')
        self.start_tour(ACTION, 'edu_hr_role_matrix_flags_readonly', login=self.admin_user.login)
        for employee, flags in ((lecturer, (True, False)), (officer, (False, True)), (both, (True, True))):
            employee.invalidate_recordset()
            self.assertEqual((employee.is_lecturer, employee.is_staff), flags, employee.name)

    def test_the_capability_table_opens_and_matches_the_server(self):
        self.start_tour(ACTION, 'edu_hr_role_matrix_capabilities', login=self.admin_user.login)

    def test_ticking_a_head_over_the_same_persons_deputy_shows_and_ends_it(self):
        env = self.env
        faculty = env['hr.department'].create({
            'name': 'Khoa Một vai B2', 'company_id': env.company.id, 'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        today = env['edu.hr.scope.grant']._scope_today()
        account = env['res.users'].with_context(no_reset_password=True, tracking_disable=True).create({
            'name': 'b2_one_role', 'login': 'b2_one_role', 'email': 'b2_one_role@test.local', 'password': 'b2_one_role',
            'group_ids': [(6, 0, [env.ref('base.group_user').id])]})
        person = env['hr.employee'].create({
            'name': 'Một vai B2', 'staff_code': 'MV-001', 'department_id': faculty.id, 'user_id': account.id,
            'is_lecturer': True})
        deputy = env['edu.hr.role.assignment'].sudo().create({
            'employee_id': person.id, 'role': 'deputy_faculty', 'department_id': faculty.id,
            'decision_no': 'QĐ-PHÓ-CŨ', 'date_from': today - timedelta(days=10)})
        env.flush_all()
        self.start_tour(ACTION, 'edu_hr_role_matrix_one_per_unit', login=self.admin_user.login)
        deputy.invalidate_recordset()
        head = env['edu.hr.role.assignment'].sudo().search([('employee_id', '=', person.id), ('role', '=', 'head_faculty')])
        self.assertEqual(len(head), 1)
        self.assertEqual((deputy.date_to, deputy.end_decision_no, deputy.active),
                         (today - timedelta(days=1), 'QĐ-MỘT-VAI', True))
        self.assertEqual((head.date_from, head.decision_no), (today, 'QĐ-MỘT-VAI'))
        self.assertEqual(deputy.grant_id.effective_state, 'expired')

    def test_the_confirmation_form_warns_about_a_third_deputy_in_the_browser(self):
        env = self.env
        faculty = env['hr.department'].create({
            'name': 'Khoa Cảnh báo B2', 'company_id': env.company.id, 'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        today = env['edu.hr.scope.grant']._scope_today()
        for index in (1, 2, 3):
            account = env['res.users'].with_context(no_reset_password=True, tracking_disable=True).create({
                'name': 'b2_many_%d' % index, 'login': 'b2_many_%d' % index, 'email': 'b2_many_%d@test.local' % index,
                'password': 'b2_many_%d' % index, 'group_ids': [(6, 0, [env.ref('base.group_user').id])]})
            person = env['hr.employee'].create({
                'name': 'Người thứ ba B2' if index == 3 else 'Phó có sẵn B2 %d' % index, 'staff_code': 'CB-00%d' % index,
                'department_id': faculty.id, 'user_id': account.id, 'is_lecturer': True})
            if index < 3:
                env['edu.hr.role.assignment'].sudo().create({
                    'employee_id': person.id, 'role': 'deputy_faculty', 'department_id': faculty.id,
                    'decision_no': 'QĐ-CB-%d' % index, 'date_from': today - timedelta(days=10)})
        env.flush_all()
        before = env['edu.hr.role.assignment'].sudo().search_count([])
        self.start_tour(ACTION, 'edu_hr_role_matrix_many_warning', login=self.admin_user.login)
        self.assertEqual(env['edu.hr.role.assignment'].sudo().search_count([]), before, 'xem trước không được ghi gì')

    def test_the_history_button_lists_every_role_of_the_person(self):
        env = self.env
        faculty = env['hr.department'].create({
            'name': 'Khoa Lịch sử B4', 'company_id': env.company.id, 'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        today = env['edu.hr.scope.grant']._scope_today()
        person = env['hr.employee'].create({
            'name': 'Lịch sử B4', 'staff_code': 'LS-001', 'department_id': faculty.id, 'is_lecturer': True})
        env['edu.hr.role.assignment'].sudo().create({
            'employee_id': person.id, 'role': 'deputy_faculty', 'department_id': faculty.id,
            'decision_no': 'QĐ-B4-PHÓ', 'date_from': today - timedelta(days=10)})
        env['edu.hr.role.matrix'].with_user(self.admin_user).confirm_assign({
            'employee_id': person.id, 'column': 'head_unit', 'unit_id': faculty.id,
            'decision_no': 'QĐ-B4-TRƯỞNG', 'date_from': str(today)})
        env.flush_all()
        self.start_tour(ACTION, 'edu_hr_role_matrix_history', login=self.admin_user.login)

    def test_cancelling_a_mistaken_role_in_the_browser_only_inside_24_hours(self):
        env = self.env
        faculty = env['hr.department'].create({
            'name': 'Khoa Hủy B2', 'company_id': env.company.id, 'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        today = env['edu.hr.scope.grant']._scope_today()
        records = {}
        for name in ('Hủy B2 Mới', 'Hủy B2 Quá hạn'):
            person = env['hr.employee'].create({
                'name': name, 'staff_code': 'HY-%s' % name[-3:], 'department_id': faculty.id, 'is_lecturer': True})
            records[name] = env['edu.hr.role.assignment'].sudo().create({
                'employee_id': person.id, 'role': 'deputy_faculty', 'department_id': faculty.id,
                'decision_no': 'QĐ-HỦY-1', 'date_from': today})
        env.flush_all()
        env.cr.execute("UPDATE edu_hr_role_assignment SET create_date = create_date - interval '30 hours' "
                       "WHERE id = %s", [records['Hủy B2 Quá hạn'].id])
        records['Hủy B2 Quá hạn'].invalidate_recordset()
        self.start_tour(ACTION, 'edu_hr_role_matrix_cancel', login=self.admin_user.login)
        fresh, late = records['Hủy B2 Mới'], records['Hủy B2 Quá hạn']
        fresh.invalidate_recordset()
        self.assertFalse(fresh.active)                                    # lưu trữ, không xóa
        self.assertTrue(fresh.exists())
        self.assertTrue(late.active)
        log = env['edu.hr.audit.log'].sudo().search([
            ('field_name', '=', 'role_assignment:%d' % fresh.id), ('field_label', '=', 'Vai trò nhân sự (hủy nhập nhầm)')])
        self.assertIn('Chọn nhầm người', log.new_value)

    def test_a_manager_group_without_admin_is_denied_even_by_direct_url(self):
        self.assertFalse(self.group_only.has_group('base.group_system'))
        self.start_tour(ACTION, 'edu_hr_role_matrix_denied', login=self.group_only.login)

    def test_the_menu_entry_needs_both_the_manager_group_and_system_admin(self):
        menu = self.env.ref('edu_hr.menu_role_matrix')
        self.assertEqual(menu.parent_id, self.env.ref('edu_hr.menu_edu_hr_root'))
        self.assertEqual(menu.group_ids, self.env.ref('base.group_system'))
        self.assertEqual(menu.parent_id.group_ids, self.env.ref('edu_hr.group_edu_hr_manager'))
        visible = self.env['ir.ui.menu'].with_user(self.group_only)._visible_menu_ids()
        self.assertNotIn(menu.id, visible)
        self.assertIn(menu.id, self.env['ir.ui.menu'].with_user(self.admin_user)._visible_menu_ids())
