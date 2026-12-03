import importlib.util

from odoo import SUPERUSER_ID
from odoo.tests import tagged
from odoo.tools import file_path

from .common import EduHrCase

LOGGER = 'odoo.addons.edu_hr.models.res_users'


@tagged('post_install', '-at_install', 'edu_hr')
class TestAccountMigration(EduHrCase):
    """Migration 2.10.0: phân loại xóa mềm và trạng thái tài khoản; idempotent, có log, hoàn tác được."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        group_user = env.ref('base.group_user').id
        Emp = env['hr.employee']
        cls.u_ok = cls._make_user('mig_ok', [group_user])
        cls.u_retired = cls._make_user('mig_retired', [group_user])
        cls.u_resigned = cls._make_user('mig_resigned', [group_user])
        cls.u_deleted = cls._make_user('mig_deleted', [group_user])
        cls.u_system = cls._make_user('mig_system', [env.ref('base.group_system').id])
        cls.u_free = cls._make_user('mig_free', [group_user])      # không có hồ sơ
        cls.e_ok = Emp.create({'name': 'Mig đang công tác', 'staff_code': 'MIG-OK', 'is_staff': True,
                               'user_id': cls.u_ok.id})
        cls.e_retired = Emp.create({'name': 'Mig nghỉ hưu', 'staff_code': 'MIG-RET', 'is_staff': True,
                                    'user_id': cls.u_retired.id})
        cls.e_resigned = Emp.create({'name': 'Mig nghỉ việc', 'staff_code': 'MIG-RES', 'is_staff': True,
                                     'user_id': cls.u_resigned.id})
        cls.e_deleted = Emp.create({'name': 'Mig bị xóa', 'staff_code': 'MIG-DEL', 'is_staff': True,
                                    'user_id': cls.u_deleted.id})
        cls.e_system = Emp.create({'name': 'Mig quản trị nghỉ', 'staff_code': 'MIG-SYS', 'is_staff': True,
                                   'user_id': cls.u_system.id})
        cls.e_unmanaged = Emp.create({'name': 'Mig không mã'})
        # Dữ liệu "cũ" như trước Đợt C: ghi thẳng SQL (không qua ORM), chưa có trạng thái tài khoản.
        cr = env.cr
        for emp, status in ((cls.e_retired, 'retired'), (cls.e_resigned, 'resigned'), (cls.e_system, 'resigned')):
            cr.execute(
                "UPDATE hr_employee SET active = false, work_status = %s, work_status_date = '2026-11-28', "
                "work_status_reason = 'Lý do cũ' WHERE id = %s", [status, emp.id])
        cr.execute("UPDATE hr_employee SET active = false, write_date = '2026-11-01 03:00:00' WHERE id = %s",
                   [cls.e_deleted.id])
        cr.execute("UPDATE hr_employee SET active = false WHERE id = %s", [cls.e_unmanaged.id])
        cr.execute("UPDATE res_users SET edu_hr_account_state = NULL")
        env.invalidate_all()

    def _run(self):
        employees = self.env['hr.employee']._edu_migrate_soft_delete()
        users = self.env['res.users']._edu_migrate_account_states()
        return employees, users

    def _snapshot(self):
        self.env.invalidate_all()
        users = (self.u_ok | self.u_retired | self.u_resigned | self.u_deleted | self.u_system | self.u_free)
        emps = (self.e_ok | self.e_retired | self.e_resigned | self.e_deleted | self.e_system | self.e_unmanaged)
        return (
            [(u.id, u.active, u.edu_hr_account_state) for u in users.sorted('id')],
            [(e.id, e.active, e.deleted_at, e.deleted_by_id.id) for e in emps.with_context(active_test=False).sorted('id')],
            self.env['edu.hr.audit.log'].search_count([]),
        )

    def test_classification(self):
        with self.assertLogs(LOGGER, 'INFO') as logs:
            deleted, accounts = self._run()
        # Xóa mềm: hồ sơ lưu trữ còn "Đang công tác" có mã -> đã xóa; nghỉ việc/hưu và hồ sơ không mã thì không.
        self.assertEqual(deleted['soft_deleted'], [self.e_deleted.id])
        self.assertEqual(str(self.e_deleted.deleted_at), '2026-11-01 03:00:00')
        self.assertEqual(self.e_deleted.deleted_by_id.id, SUPERUSER_ID)
        for untouched in (self.e_retired, self.e_resigned, self.e_ok, self.e_unmanaged, self.e_system):
            self.assertFalse(untouched.with_context(active_test=False).deleted_at)
        # Tài khoản
        self.assertEqual(self.u_ok.edu_hr_account_state, 'active')
        self.assertTrue(self.u_ok.active)
        self.assertEqual(self.u_free.edu_hr_account_state, 'active')
        for user in (self.u_retired, self.u_resigned):
            self.assertEqual(user.edu_hr_account_state, 'disable')
            self.assertFalse(user.active)
        self.assertEqual(self.u_deleted.edu_hr_account_state, 'inactive')      # xóa mềm: tạm khóa
        self.assertFalse(self.u_deleted.active)
        # Tài khoản quản trị được bảo vệ: giữ nguyên, báo lý do, không im lặng
        self.assertTrue(self.u_system.active)
        self.assertEqual(self.u_system.edu_hr_account_state, 'active')
        self.assertEqual({row['user_id'] for row in accounts['locked']},
                         {self.u_retired.id, self.u_resigned.id, self.u_deleted.id})
        self.assertEqual([row['user_id'] for row in accounts['skipped']], [self.u_system.id])
        self.assertIn('quản trị', accounts['skipped'][0]['reason'])
        # Log: mỗi tài khoản bị khóa có một dòng kèm lý do; ca bị bỏ qua là WARNING
        text = '\n'.join(logs.output)
        for user in (self.u_retired, self.u_resigned, self.u_deleted):
            self.assertRegex(text, r'uid=%s\b.*->.*lý do' % user.id)
        self.assertRegex(text, r'WARNING.*uid=%s\b.*quản trị' % self.u_system.id)
        # Nhật ký hồ sơ có dấu vết nguồn 'migration'
        migrated = self.env['edu.hr.audit.log'].search([
            ('source', '=', 'migration'), ('field_name', '=', 'user.edu_hr_account_state'),
        ])
        self.assertEqual(set(migrated.employee_id.ids),
                         {self.e_retired.id, self.e_resigned.id, self.e_deleted.id})

    def test_idempotent(self):
        self._run()
        first = self._snapshot()
        deleted, accounts = self._run()
        self.assertEqual(self._snapshot(), first)
        self.assertEqual(deleted['soft_deleted'], [])
        self.assertEqual(accounts['locked'], [])
        self.assertEqual(accounts['initialized'], 0)

    def test_locked_accounts_can_be_reopened_with_active_true(self):
        self._run()
        for user in (self.u_retired, self.u_resigned, self.u_deleted):
            user.write({'active': True})
            self.assertTrue(user.active)
            self.assertEqual(user.edu_hr_account_state, 'active')

    def test_migration_file_runs_and_is_repeatable(self):
        path = file_path('edu_hr/migrations/19.0.2.10.0/post-migrate.py')
        spec = importlib.util.spec_from_file_location('edu_hr_post_migrate_2_10_0', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.migrate(self.env.cr, '19.0.2.9.0')
        first = self._snapshot()
        module.migrate(self.env.cr, '19.0.2.9.0')
        self.assertEqual(self._snapshot(), first)
        self.assertEqual(self.u_retired.edu_hr_account_state, 'disable')
