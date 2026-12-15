"""B3 – Bảng quyền theo vai (chức năng × vai trò): MỌI ô được/chặn đều được chứng minh bằng lời gọi thật, cả hai chiều.

Bảng (`models/role_capabilities.py`) tính từ `_Caps.for_grant`, hàm máy chủ dùng để phân quyền. Ở đây từng ô được đối chiếu với:
(1) `read_profile()['capabilities']` mà giao diện thật nhận; (2) lời gọi thật vào RPC (được ⇒ trạng thái đổi, chặn ⇒ AccessError).
Thêm một dòng vào bảng mà không viết cách kiểm thì test `test_every_row_has_a_probe` đỏ.
"""
from odoo.exceptions import AccessError
from odoo.tests import tagged

from ..models.role_capabilities import (
    ALL_KEYS, COLUMNS, NO_SCOPED_PROCESSES, ROLE_CAPABILITIES, SUBGROUPS, capability_html, capability_table)
from ..models.scoped_profile import PROCESS_SPECS
from .scope_common import MIN_VALUES, ScopeCase


class _Rollback(Exception):
    pass


class CapabilityCase(ScopeCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.admin2 = cls._make_user('b3_admin_two', [env.ref('edu_hr.group_edu_hr_manager').id,
                                                    env.ref('base.group_system').id])
        cls.make_secretary()
        cls.account = cls._make_user('b3_target', [env.ref('base.group_user').id])
        cls.emp_a.user_id = cls.account           # Tạm nghỉ chỉ áp dụng cho nhân sự có hồ sơ liên kết tài khoản
        cls.users = {'school': cls.rector, 'head': cls.head_a, 'secretary': cls.secretary_user}
        cls.position = env['edu.hr.position'].create({'name': 'Phụ trách B3'})
        cls.table = capability_table()

    @classmethod
    def make_secretary(cls, unit=None):
        return cls.grants.create({
            'user_id': cls.secretary_user.id, 'role': 'secretary_faculty',
            'department_id': (unit or cls.faculty_a).id})

    def probe(self, func):
        """True nếu lời gọi được phép (và hoàn tác mọi thay đổi); False nếu AccessError. Lỗi khác là lỗi test."""
        try:
            with self.env.cr.savepoint():
                func()
                raise _Rollback()
        except _Rollback:
            return True
        except AccessError:
            return False

    def values(self, model, **extra):
        vals = {**MIN_VALUES[model], **extra}
        if model == 'edu.hr.appointment':
            vals['department_id'] = self.subject_a.id
        return vals

    def cell(self, row_key, column):
        row = next(item for item in self.table['rows'] if item['key'] == row_key)
        return row['cells'][column]


@tagged('post_install', '-at_install', 'edu_hr')
class TestCapabilityTableMatchesTheServer(CapabilityCase):

    def test_the_table_has_the_expected_shape(self):
        self.assertEqual([c['key'] for c in self.table['columns']],
                         ['lecturer', 'staff', 'school', 'head', 'secretary', 'manager'])
        self.assertEqual(tuple(c['key'] for c in self.table['columns']), ALL_KEYS)
        keys = [row['key'] for row in self.table['rows']]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue({'edit_profile', 'delete_profile', 'end_concurrent', 'edu.hr.discipline',
                         'edu.hr.salary.history'} <= set(keys))
        self.assertTrue(set(ROLE_CAPABILITIES) <= set(keys))
        for row in self.table['rows']:                                    # đủ ô cho mọi cột, mọi hàng thuộc một phân nhóm
            self.assertEqual(set(row['cells']), set(ALL_KEYS), row['key'])
            self.assertIn(row['subgroup'], {sub for sub, _sec, _label in SUBGROUPS})
        self.assertEqual({row['section'] for row in self.table['rows']}, {'document', 'technical'})
        self.assertEqual({row['subgroup'] for row in self.table['rows'] if row['section'] == 'technical'},
                         {'aaa_authn', 'aaa_authz', 'aaa_acct', 'sysadmin', 'dashboard'})

    def test_the_profile_flags_equal_what_the_real_profile_call_reports(self):
        for column, user in self.users.items():
            with self.subTest(column=column):
                profile = self.profiles(user).read_profile(self.emp_a.id)
                caps = profile['capabilities']
                for key in ('edit_profile', 'set_leave', 'delete_profile', 'end_concurrent'):
                    self.assertEqual(caps[key], self.cell(key, column)['allowed'], key)
                readable = {item['model'] for item in caps['processes'] if item['read']}
                creatable = {item['model'] for item in caps['processes'] if item['create']}
                for model in PROCESS_SPECS:
                    flags = self.cell(model, column)['flags']
                    self.assertEqual(model in readable, flags['read'], model)
                    self.assertEqual(model in creatable, flags['create'], model)

    def test_a_deputy_of_a_unit_has_the_same_rights_as_its_head(self):
        deputy_caps = self.profiles(self.deputy_sa).read_profile(self.emp_a.id)['capabilities']
        head_caps = self.profiles(self.head_a).read_profile(self.emp_a.id)['capabilities']
        self.assertEqual(deputy_caps, head_caps)
        self.assertEqual({(item['model'], item['read'], item['create']) for item in deputy_caps['processes']},
                         {(model, c['flags']['read'], c['flags']['create'])
                          for model in PROCESS_SPECS for c in [self.cell(model, 'head')]
                          if c['flags']['read'] or c['flags']['create']})        # dịch vụ bỏ quá trình không có quyền nào

    def test_the_secretary_differs_from_the_head_only_in_delete_and_end_concurrent(self):
        for row in self.table['rows']:
            head, secretary = row['cells']['head'], row['cells']['secretary']
            if row['key'] in ('delete_profile', 'end_concurrent'):
                self.assertTrue(head['allowed'] and not secretary['allowed'], row['key'])
            else:
                self.assertEqual(head, secretary, row['key'])

    def test_the_rector_is_read_only_plus_three_decisions_and_never_edits_profiles(self):
        school = {row['key']: row['cells']['school'] for row in self.table['rows']}
        for key in ('edit_profile', 'set_leave', 'delete_profile', 'end_concurrent'):
            self.assertFalse(school[key]['allowed'], key)
        self.assertEqual({model for model in PROCESS_SPECS if school[model]['allowed']},
                         {'edu.hr.appointment', 'edu.hr.reward', 'edu.hr.discipline'})
        self.assertFalse(school['edu.hr.salary.history']['allowed'])
        self.assertFalse(school['edu.hr.grade.decision']['allowed'])

    def test_discipline_and_salary_are_closed_to_unit_managers(self):
        for column in ('head', 'secretary'):
            self.assertFalse(self.cell('edu.hr.discipline', column)['allowed'])
            self.assertFalse(self.cell('edu.hr.salary.history', column)['allowed'])
            self.assertFalse(self.cell('edu.hr.grade.decision', column)['allowed'])


@tagged('post_install', '-at_install', 'edu_hr')
class TestEveryCellIsProvenByARealCall(CapabilityCase):

    def post(self):
        return self.env['edu.hr.concurrent.post'].create({
            'employee_id': self.emp_a.id, 'department_id': self.faculty_a.id, 'date_from': self.today,
            'position_id': self.position.id, 'decision_no': 'QĐ-B3'})

    def profile_probes(self, column):
        user, emp = self.users[column], self.emp_a
        profiles = self.profiles(user)
        return {
            'summary': lambda: profiles.read_profile(emp.id),
            'edit_profile': lambda: profiles.update_profile(emp.id, {'alias_name': 'B3 sửa'}),
            'set_leave': lambda: profiles.set_work_status(emp.id, 'on_leave', self.yesterday(), 'Nghỉ B3'),
            'delete_profile': lambda: profiles.remove_profile(emp.id, self.subject_a.id),
            'end_concurrent': lambda: profiles.remove_profile(emp.id, self.faculty_a.id),
        }

    def test_every_row_has_a_probe(self):
        probed = (set(self.profile_probes('head')) | set(PROCESS_SPECS) | {m for m, _l in NO_SCOPED_PROCESSES}
                  | set(ROLE_CAPABILITIES))
        self.assertEqual({row['key'] for row in self.table['rows']}, probed)

    def test_profile_rows_are_allowed_or_blocked_exactly_as_the_table_says(self):
        self.post()
        for column in self.users:
            for key, func in self.profile_probes(column).items():
                with self.subTest(column=column, row=key):
                    self.assertEqual(self.probe(func), self.cell(key, column)['allowed'])

    def test_process_rows_are_allowed_or_blocked_exactly_as_the_table_says(self):
        for column, user in self.users.items():
            profiles = self.profiles(user)
            for model in PROCESS_SPECS:
                flags = self.cell(model, column)['flags']
                with self.subTest(column=column, model=model):
                    # đọc
                    self.assertEqual(self.probe(lambda: profiles.list_processes(self.emp_a.id, model)), flags['read'], 'đọc')
                    # nhập
                    self.assertEqual(self.probe(
                        lambda: profiles.create_process(self.emp_a.id, model, self.values(model))), flags['create'], 'nhập')
                    # sửa bản do mình nhập (được nếu có quyền sửa mọi bản ghi hoặc sửa bản của mình) và xóa bản của mình
                    if flags['create']:
                        def own_update():
                            row = profiles.create_process(self.emp_a.id, model, self.values(model))
                            profiles.update_process(model, row['id'], {'note': 'B3 sửa của mình'})

                        def own_delete():
                            row = profiles.create_process(self.emp_a.id, model, self.values(model))
                            profiles.delete_process(model, row['id'])
                        self.assertEqual(self.probe(own_update), flags['update_own'] or flags['update_any'], 'sửa của mình')
                        self.assertEqual(self.probe(own_delete), flags['delete_own'], 'xóa của mình')
                    # sửa bản do người khác nhập (bản tạo bằng ORM)
                    if flags['read']:
                        other = self.make_record(model, self.emp_a, **({'department_id': self.subject_a.id}
                                                                       if model == 'edu.hr.appointment' else {}))
                        self.assertEqual(self.probe(
                            lambda: profiles.update_process(model, other.id, {'note': 'B3 sửa của người khác'})),
                            flags['update_any'], 'sửa của người khác')

    def test_unit_managers_never_touch_salary_through_the_process_rpc(self):
        for column, user in self.users.items():
            with self.subTest(column=column):
                self.assertFalse(self.probe(lambda: self.profiles(user).list_processes(
                    self.emp_a.id, 'edu.hr.salary.history')))
                self.assertFalse(self.probe(lambda: self.profiles(user).list_processes(
                    self.emp_a.id, 'edu.hr.grade.decision')))


@tagged('post_install', '-at_install', 'edu_hr')
class TestAdminOnlyRows(CapabilityCase):

    def test_only_the_hr_admin_gets_the_matrix_the_dashboard_and_the_resync(self):
        matrix = self.env['edu.hr.role.matrix']
        assignment = self.env['edu.hr.role.assignment']
        profiles = self.env['edu.hr.scoped.profile']
        for key in ('matrix', 'workspace', 'resync'):
            cells = next(row for row in self.table['rows'] if row['key'] == key)['cells']
            self.assertEqual({col for col, cell in cells.items() if cell['allowed']}, {'manager'}, key)
        self.assertTrue(self.probe(lambda: matrix.with_user(self.admin2).search_rows({})))
        self.assertTrue(self.probe(lambda: assignment.with_user(self.admin2).action_resync_all()))
        self.assertEqual(profiles.with_user(self.admin2).get_workspace()[0]['scope'], 'manager')
        for user in (self.rector, self.head_a, self.secretary_user, self.manager, self.plain):
            with self.subTest(user=user.login):
                self.assertFalse(self.probe(lambda: matrix.with_user(user).search_rows({})))
                self.assertFalse(self.probe(lambda: assignment.with_user(user).action_resync_all()))
                self.assertFalse(self.probe(lambda: matrix.with_user(user).get_capabilities()))
                try:
                    roles = [item['scope'] for item in profiles.with_user(user).get_workspace()]
                except AccessError:
                    roles = []
                self.assertNotIn('manager', roles)

    def test_the_table_service_is_for_the_hr_admin_only_and_returns_the_same_table(self):
        matrix = self.env['edu.hr.role.matrix']
        self.assertEqual(matrix.with_user(self.admin2).get_capabilities(), self.table)


class SixColumnCase(CapabilityCase):
    """Sáu tài khoản, mỗi tài khoản một cột của bảng, mỗi người có một hồ sơ nhân sự liên kết (để mở Trang cá nhân)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.lecturer_user = cls._make_user('b3_lecturer', [env.ref('edu_hr.group_edu_hr_lecturer').id])
        cls.staff_user = cls._make_user('b3_staff', [env.ref('edu_hr.group_edu_hr_staff').id])
        cls.by_column = {'lecturer': cls.lecturer_user, 'staff': cls.staff_user, 'school': cls.rector,
                         'head': cls.head_a, 'secretary': cls.secretary_user, 'manager': cls.admin2}
        for scoped in (cls.rector, cls.head_a, cls.secretary_user):      # người giữ vai theo phạm vi cũng là giảng viên
            scoped.write({'group_ids': [(4, env.ref('edu_hr.group_edu_hr_lecturer').id)]})
        cls.own = {}
        for index, (column, user) in enumerate(cls.by_column.items()):
            cls.own[column] = env['hr.employee'].create({
                'name': 'Chính mình %s' % column, 'staff_code': 'B3-S%d' % index, 'is_lecturer': True, 'is_staff': True,
                'department_id': cls.faculty_b.id, 'user_id': user.id})

    def allowed(self, row_key, column):
        return self.cell(row_key, column)['allowed']


@tagged('post_install', '-at_install', 'edu_hr')
class TestLecturerStaffAndManagerColumns(SixColumnCase):
    """Giảng viên và Chuyên viên (chỉ có quyền của chính mình) không làm được gì trên hồ sơ người khác; Phụ trách làm được qua ORM."""

    def test_lecturer_and_staff_have_no_power_over_other_profiles_or_processes(self):
        for column in ('lecturer', 'staff'):
            profiles = self.profiles(self.by_column[column])
            with self.subTest(column=column):
                for key in ('summary', 'edit_profile', 'set_leave', 'delete_profile', 'end_concurrent'):
                    self.assertFalse(self.cell(key, column)['allowed'], key)
                self.assertFalse(self.probe(lambda: profiles.read_profile(self.emp_a.id)))
                self.assertFalse(self.probe(lambda: profiles.update_profile(self.emp_a.id, {'alias_name': 'x'})))
                self.assertFalse(self.probe(lambda: profiles.remove_profile(self.emp_a.id, self.subject_a.id)))
                for model in list(PROCESS_SPECS) + [m for m, _l in NO_SCOPED_PROCESSES]:
                    flags = self.cell(model, column)['flags']
                    self.assertFalse(any(flags.values()), model)
                    self.assertFalse(self.probe(lambda: profiles.list_processes(self.emp_a.id, model)), model)
                    if model in PROCESS_SPECS:
                        self.assertFalse(self.probe(
                            lambda: profiles.create_process(self.emp_a.id, model, self.values(model))), model)

    def test_lecturer_and_staff_cannot_read_other_peoples_private_fields_through_the_orm(self):
        for column in ('lecturer', 'staff'):
            employee = self.emp_a.with_user(self.by_column[column])
            self.assertFalse(self.probe(lambda: employee.read(['staff_code'])), column)
            self.assertFalse(self.probe(lambda: employee.write({'alias_name': 'x'})), column)

    def test_the_manager_column_is_proved_through_the_orm(self):
        admin = self.admin2
        employee = self.emp_a.with_user(admin)
        post = self.env['edu.hr.concurrent.post'].create({
            'employee_id': self.emp_a.id, 'department_id': self.faculty_a.id, 'date_from': self.today,
            'position_id': self.position.id, 'decision_no': 'QĐ-B3-PT'})
        probes = {
            'summary': lambda: employee.read(['name', 'staff_code']),
            'edit_profile': lambda: employee.write({'alias_name': 'B3 Phụ trách'}),
            'set_leave': lambda: employee.write({'work_status': 'on_leave', 'work_status_date': self.yesterday(),
                                                 'work_status_reason': 'Nghỉ B3'}),
            'delete_profile': lambda: employee.action_soft_delete(),
            'end_concurrent': lambda: post.with_user(admin).action_close(),
        }
        for key, func in probes.items():
            with self.subTest(row=key):
                self.assertEqual(self.probe(func), self.allowed(key, 'manager'))
        self.assertTrue(all(self.allowed(key, 'manager') for key in probes))

    def test_the_manager_column_for_every_process_matches_orm_access(self):
        admin = self.admin2
        for model in list(PROCESS_SPECS) + [m for m, _l in NO_SCOPED_PROCESSES]:
            flags = self.cell(model, 'manager')['flags']
            Model = self.env[model].with_user(admin)
            with self.subTest(model=model):
                self.assertEqual(self.probe(lambda: Model.search([], limit=1)), flags['read'], 'đọc')
                if model == 'edu.hr.salary.history':
                    vals = {'employee_id': self.emp_a.id, 'date_from': '2020-01-01', 'salary_grade_code': 'V.07.01.03',
                            'coefficient': 3.0}
                elif model == 'edu.hr.grade.decision':
                    vals = {'employee_id': self.emp_a.id, 'date_from': '2024-01-01', 'decision_no': 'QĐ-XB-1',
                            'vtvl_id': self.env.ref('edu_hr.vtvl_cm76').id, 'grade_id': self.env.ref('edu_hr.grade_4').id}
                else:
                    vals = {'employee_id': self.emp_a.id, **self.values(model)}
                self.assertEqual(self.probe(lambda: Model.create(vals)), flags['create'], 'nhập')
                record = (self.env[model].create(vals))
                self.assertEqual(self.probe(lambda: record.with_user(admin).write({'note': 'B3 PT sửa'})), flags['update_any'], 'sửa')
                self.assertEqual(self.probe(lambda: record.with_user(admin).unlink()), flags['delete_own'], 'xóa')


@tagged('post_install', '-at_install', 'edu_hr')
class TestSelfAndTechnicalRows(SixColumnCase):
    """Phần Document (hồ sơ của chính mình) và Technical (AAA, Sysadmin, Dashboard): mỗi ô một lời gọi thật."""

    def personal(self, column):
        user = self.by_column[column]
        page = self.env['edu.hr.personal.view'].with_user(user).get_personal_page()
        self.assertEqual(page['employee']['name'], self.own[column].name)          # đúng hồ sơ của chính người gọi
        return page

    def probes(self, column):
        user = self.by_column[column]
        env = self.env
        profiles = self.profiles(user)
        own = self.own[column]

        def password():
            old = 'Cũ-%s-1!' % column
            user.sudo().password = old
            user.with_user(user).change_password(old, 'Mới-%s-2!' % column)

        def workspace():
            roles = [item['scope'] for item in profiles.get_workspace()]
            if 'manager' not in roles:
                raise AccessError('không phải Phụ trách')

        def school_dashboard():
            grant = self.grants.search([('user_id', '=', user.id)], limit=1)
            profiles.school_dashboard(grant.id or False)

        def self_edit():
            own.with_user(user).write({'alias_name': 'Tự sửa B3'})

        return {
            'self_read': lambda: self.assertIn('processes', self.personal(column)),
            'self_payslip': lambda: self.assertTrue(any('MINH HỌA' in line['note'] for line in self.personal(column)['payslip']['rows'])),
            'self_edit': self_edit,
            'aaa_password': password,
            'matrix': lambda: env['edu.hr.role.matrix'].with_user(user).search_rows({}),
            'resync': lambda: env['edu.hr.role.assignment'].with_user(user).action_resync_all(),
            'aaa_audit': lambda: env['edu.hr.audit.log'].with_user(user).search([], limit=1),
            'sys_import': lambda: env['edu.hr.import.wizard'].with_user(user).check_access('create'),
            'sys_catalog': lambda: env['edu.hr.vtvl'].with_user(user).check_access('write'),
            'sys_grant_account': lambda: env['edu.hr.grant.user.wizard'].with_user(user).check_access('create'),
            'workspace': workspace,
            'vtvl_stats': lambda: env['edu.hr.vtvl.stats'].with_user(user).get_stats(2027, False, False),
            'school_dashboard': school_dashboard,
            'personal_dashboard': lambda: self.assertTrue(self.personal(column)['work_timeline'] is not None),
        }

    def test_every_declared_row_has_a_probe_and_nothing_extra(self):
        self.assertEqual(set(self.probes('head')), set(ROLE_CAPABILITIES))

    def test_every_cell_of_the_document_and_technical_rows_matches_a_real_call(self):
        for column in ALL_KEYS:
            probes = self.probes(column)
            for key in ROLE_CAPABILITIES:
                with self.subTest(column=column, row=key):
                    self.assertEqual(self.probe(probes[key]), self.allowed(key, column))

    def test_the_self_service_rows_are_the_same_for_every_account_with_a_profile(self):
        for key in ('self_read', 'self_payslip', 'aaa_password', 'personal_dashboard'):
            self.assertEqual({column: self.allowed(key, column) for column in ALL_KEYS}, dict.fromkeys(ALL_KEYS, True), key)

    def test_only_the_hr_manager_has_the_system_and_audit_rows(self):
        for key in ('matrix', 'resync', 'aaa_audit', 'sys_import', 'sys_catalog', 'sys_grant_account', 'workspace', 'vtvl_stats', 'self_edit'):
            self.assertEqual({column for column in ALL_KEYS if self.allowed(key, column)}, {'manager'}, key)
        self.assertEqual({column for column in ALL_KEYS if self.allowed('school_dashboard', column)}, {'school'})


@tagged('post_install', '-at_install', 'edu_hr')
class TestReadOnlyCapabilityScreen(CapabilityCase):

    def test_the_html_is_generated_from_the_same_table_and_lists_every_cell(self):
        html = str(capability_html(self.table))
        for column in self.table['columns']:
            self.assertIn(column['label'], html)
        for row in self.table['rows']:
            self.assertIn('data-row="%s"' % row['key'], html)
            for col, cell in row['cells'].items():
                self.assertIn(cell['text'], html)
        self.assertEqual(html.count('data-allowed="1"'),
                         sum(1 for row in self.table['rows'] for cell in row['cells'].values() if cell['allowed']))
        for _key, _section, label in SUBGROUPS:
            self.assertIn(label, html)
        self.assertIn('Technical', html)
        self.assertIn('Document', html)

    def test_the_admin_opens_the_read_only_screen_and_others_are_refused(self):
        screen = self.env['edu.hr.capability.screen']
        shown = screen.with_user(self.admin2).create({})
        self.assertEqual(str(shown.table_html), str(capability_html(self.table)))
        for user in (self.manager, self.plain, self.rector, self.head_a, self.secretary_user):
            with self.subTest(user=user.login):
                self.assertFalse(self.probe(lambda: screen.with_user(user).create({}).table_html))

    def test_the_screen_is_a_menu_for_the_admin_only_and_has_no_edit_buttons(self):
        menu = self.env.ref('edu_hr.menu_capability_screen')
        self.assertIn(menu.id, self.env['ir.ui.menu'].with_user(self.admin2)._visible_menu_ids())
        for user in (self.manager, self.plain):
            self.assertNotIn(menu.id, self.env['ir.ui.menu'].with_user(user)._visible_menu_ids())
        arch = self.env.ref('edu_hr.view_capability_screen_form').arch
        self.assertIn('edit="false"', arch)
        self.assertIn('create="false"', arch)
