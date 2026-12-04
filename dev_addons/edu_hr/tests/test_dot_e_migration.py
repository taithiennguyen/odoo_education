import importlib.util
from datetime import date

from freezegun import freeze_time

from odoo.tests import tagged
from odoo.tools import file_path

from .common import EduHrCase

OLD_CONSTRAINT = 'edu_hr_transfer_transfer_unique_effective'


def migration_module(kind='post'):
    path = file_path('edu_hr/migrations/19.0.2.12.0/%s-migrate.py' % kind)
    spec = importlib.util.spec_from_file_location('edu_hr_migration_2_12_0_%s' % kind, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@tagged('post_install', '-at_install', 'edu_hr')
class TestDotEMigration(EduHrCase):
    """Migration 2.12.0: chỉ chuẩn hóa cột mới, không đổi dữ liệu cũ, không kích hoạt kiêm nhiệm, idempotent."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.main = env['hr.department'].create({'name': 'ĐV chính MIG', 'unit_code': 'ME_MAIN'})
        cls.x = env['hr.department'].create({'name': 'ĐV X MIG', 'unit_code': 'ME_X'})
        cls.lect = env['hr.employee'].create({
            'name': 'GV MIG', 'staff_code': 'ME-1', 'is_lecturer': True, 'department_id': cls.main.id})
        cls.staff_only = env['hr.employee'].create({
            'name': 'CV MIG', 'staff_code': 'ME-2', 'is_staff': True, 'department_id': cls.main.id})

    def _legacy_post(self, emp, dept, date_from, date_to=None, scope=False, **cols):
        """Kiêm nhiệm "cũ": chèn bằng SQL, cột state/dấu cấp còn trống như trước khi nâng cấp."""
        self.env.flush_all()
        self.env.cr.execute(
            "INSERT INTO edu_hr_concurrent_post (employee_id, department_id, date_from, date_to,"
            " ended_by_scope, state, staff_role_granted, staff_group_granted)"
            " VALUES (%s, %s, %s, %s, %s, NULL, NULL, NULL) RETURNING id",
            [emp.id, dept.id, date_from, date_to, scope])
        rid = self.env.cr.fetchone()[0]
        self.env.invalidate_all()
        return self.env['edu.hr.concurrent.post'].browse(rid)

    def _legacy_transfer(self, emp, dept_to, effective, state='applied', decision_no=None):
        self.env.flush_all()
        self.env.cr.execute(
            "INSERT INTO edu_hr_transfer (employee_id, department_to, effective_date, state, decision_no,"
            " company_id) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            [emp.id, dept_to.id, effective, state, decision_no, self.env.company.id])
        rid = self.env.cr.fetchone()[0]
        self.env.invalidate_all()
        return self.env['edu.hr.transfer'].browse(rid)

    def snapshot(self):
        self.env.flush_all()
        cr = self.env.cr
        cr.execute("""
            SELECT 'post', count(*)::text,
                   md5(string_agg(concat_ws('|', id, employee_id, department_id, job_id, date_from, date_to,
                       decision_no, position_title, note, ended_by_scope), ';' ORDER BY id))
              FROM edu_hr_concurrent_post
            UNION ALL
            SELECT 'transfer', count(*)::text,
                   md5(string_agg(concat_ws('|', id, employee_id, department_from, department_to,
                       effective_date, decision_no, state, note, version_id), ';' ORDER BY id))
              FROM edu_hr_transfer
            UNION ALL
            SELECT 'employee_flags', count(*)::text,
                   md5(string_agg(concat_ws('|', id, is_lecturer, is_staff, user_id, active), ';' ORDER BY id))
              FROM hr_employee
            UNION ALL
            SELECT 'user_groups', count(*)::text,
                   md5(string_agg(concat_ws('|', uid, gid), ';' ORDER BY uid, gid)) FROM res_groups_users_rel
            UNION ALL
            SELECT 'appointment', count(*)::text, '' FROM edu_hr_appointment
        """)
        return {row[0]: (row[1], row[2]) for row in cr.fetchall()}

    def run_migration(self):
        self.env.flush_all()
        result = migration_module().migrate_dot_e(self.env)
        self.env.invalidate_all()
        return result

    @freeze_time('2026-12-10 03:00:00')
    def test_state_is_derived_from_dates_without_side_effects(self):
        past = self._legacy_post(self.lect, self.x, date(2024, 1, 1), date(2024, 12, 31))
        scope = self._legacy_post(self.lect, self.main.copy({'name': 'ĐV khác', 'unit_code': 'ME_Y'}),
                                  date(2026, 1, 1), date(2026, 12, 10), scope=True)
        future = self._legacy_post(self.lect, self.main.copy({'name': 'ĐV khác 2', 'unit_code': 'ME_Z'}),
                                   date(2027, 1, 1))
        running = self._legacy_post(self.staff_only, self.x, date(2025, 1, 1))
        before = self.snapshot()
        result = self.run_migration()
        self.assertEqual((past.state, scope.state, future.state, running.state),
                         ('ended', 'ended', 'pending', 'running'))
        self.assertEqual(result['state_set'], 4)
        self.assertEqual(result['legacy_marked'], 4)
        self.assertTrue(all(post.legacy_post for post in (past, scope, future, running)))
        after = self.snapshot()
        self.assertEqual(before, after)                                   # dữ liệu cũ, cờ, nhóm: không đổi
        for post in (past, scope, future, running):
            self.assertIs(post.staff_role_granted, False)                  # kiêm nhiệm cũ không bao giờ tự thu hồi
            self.assertIs(post.staff_group_granted, False)

    @freeze_time('2026-12-10 03:00:00')
    def test_bad_data_is_preserved_and_reported_not_fixed(self):
        # chuyên viên thuần có kiêm nhiệm; kiêm nhiệm trùng đơn vị chính; điều chuyển trùng ngày; thiếu số QĐ
        self.env.cr.execute('DROP INDEX IF EXISTS edu_hr_transfer_transfer_unique_active_date')   # dữ liệu xấu cũ
        p1 = self._legacy_post(self.staff_only, self.x, date(2025, 1, 1))
        p2 = self._legacy_post(self.lect, self.main, date(2025, 1, 1))
        t1 = self._legacy_transfer(self.lect, self.x, date(2026, 11, 30))
        t2 = self._legacy_transfer(self.lect, self.main, date(2026, 11, 30), state='confirmed')
        before = self.snapshot()
        result = self.run_migration()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(result['transfer_no_decision'], 2)
        self.assertEqual(result['post_not_lecturer'], 1)
        self.assertEqual(result['post_same_as_main'], 1)
        self.assertEqual(result['transfer_duplicate_date'], 1)
        self.assertFalse(t1.decision_no or t2.decision_no)                 # không bịa số quyết định
        self.assertTrue(p1.exists() and p2.exists())

    def test_idempotent(self):
        self._legacy_post(self.lect, self.x, date(2025, 1, 1))
        self._legacy_transfer(self.lect, self.x, date(2026, 11, 30))
        first = self.run_migration()
        snap = self.snapshot()
        second = self.run_migration()
        self.assertEqual(self.snapshot(), snap)
        self.assertEqual(second['state_set'], 0)
        self.assertEqual(second['markers_reset'], 0)
        self.assertEqual(second['legacy_marked'], 0)
        self.assertGreaterEqual(first['state_set'], 1)

    def test_existing_transfers_become_unit_type(self):
        legacy = self._legacy_transfer(self.lect, self.x, date(2026, 11, 30))
        self.env.cr.execute('UPDATE edu_hr_transfer SET transfer_type = NULL WHERE id = %s', [legacy.id]) \
            if self._column_nullable('edu_hr_transfer', 'transfer_type') else None
        self.run_migration()
        self.assertEqual(legacy.transfer_type, 'unit')

    def _column_nullable(self, table, column):
        self.env.cr.execute(
            "SELECT is_nullable FROM information_schema.columns WHERE table_name = %s AND column_name = %s",
            [table, column])
        row = self.env.cr.fetchone()
        return bool(row and row[0] == 'YES')

    def test_pre_migration_drops_old_unique_constraint_and_keeps_data(self):
        cr = self.env.cr
        cr.execute("ALTER TABLE edu_hr_transfer DROP CONSTRAINT IF EXISTS %s" % OLD_CONSTRAINT)
        cr.execute("ALTER TABLE edu_hr_transfer ADD CONSTRAINT %s UNIQUE (employee_id, effective_date)"
                   % OLD_CONSTRAINT)
        cr.execute("SELECT count(*) FROM pg_constraint WHERE conname = %s", [OLD_CONSTRAINT])
        self.assertEqual(cr.fetchone()[0], 1)
        legacy = self._legacy_transfer(self.lect, self.x, date(2026, 11, 30), decision_no=None)
        before = self.snapshot()
        migration_module('pre').migrate(cr, '19.0.2.11.0')
        migration_module('pre').migrate(cr, '19.0.2.11.0')                 # chạy lặp không lỗi
        cr.execute("SELECT count(*) FROM pg_constraint WHERE conname = %s", [OLD_CONSTRAINT])
        self.assertEqual(cr.fetchone()[0], 0)
        self.assertEqual(self.snapshot(), before)
        self.assertTrue(legacy.exists())

    def test_partial_unique_index_ignores_cancelled_and_superseded(self):
        cr = self.env.cr
        cr.execute("""
            SELECT indexdef FROM pg_indexes
             WHERE tablename = 'edu_hr_transfer' AND indexdef ILIKE '%unique%effective_date%'
        """)
        defs = [row[0] for row in cr.fetchall()]
        self.assertTrue(any('cancelled' in d and 'superseded' in d for d in defs), defs)
        self.assertFalse(any('edu_hr_transfer_transfer_unique_effective ' in d for d in defs), defs)
