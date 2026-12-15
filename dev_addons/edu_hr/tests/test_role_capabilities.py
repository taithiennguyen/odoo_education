"""B3 – Bảng quyền theo vai (chức năng × vai trò): MỌI ô được/chặn đều được chứng minh bằng lời gọi thật, cả hai chiều.

Bảng (`models/role_capabilities.py`) tính từ `_Caps.for_grant`, hàm máy chủ dùng để phân quyền. Ở đây từng ô được đối chiếu với:
(1) `read_profile()['capabilities']` mà giao diện thật nhận; (2) lời gọi thật vào RPC (được ⇒ trạng thái đổi, chặn ⇒ AccessError).
Thêm một dòng vào bảng mà không viết cách kiểm thì test `test_every_row_has_a_probe` đỏ.
"""
from odoo.exceptions import AccessError
from odoo.tests import tagged

from ..models.role_capabilities import ADMIN_ROWS, NO_SCOPED_PROCESSES, capability_table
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
        self.assertEqual([c['key'] for c in self.table['columns']], ['school', 'head', 'secretary'])
        keys = [row['key'] for row in self.table['rows']]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue({'edit_profile', 'delete_profile', 'end_concurrent', 'edu.hr.discipline',
                         'edu.hr.salary.history'} <= set(keys))
        self.assertEqual([row['key'] for row in self.table['admin_rows']], [key for key, _label in ADMIN_ROWS])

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

    def test_discipline_and_salary_are_closed_to_unit_managers(self):
        for column in ('head', 'secretary'):
            self.assertFalse(self.cell('edu.hr.discipline', column)['allowed'])
            self.assertFalse(self.cell('edu.hr.salary.history', column)['allowed'])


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
        probed = set(self.profile_probes('head')) | set(PROCESS_SPECS) | {m for m, _l in NO_SCOPED_PROCESSES}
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


@tagged('post_install', '-at_install', 'edu_hr')
class TestAdminOnlyRows(CapabilityCase):

    def test_only_the_hr_admin_gets_the_matrix_the_dashboard_and_the_resync(self):
        matrix = self.env['edu.hr.role.matrix']
        assignment = self.env['edu.hr.role.assignment']
        profiles = self.env['edu.hr.scoped.profile']
        self.assertEqual({row['key'] for row in self.table['admin_rows']}, {'matrix', 'workspace', 'resync'})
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
