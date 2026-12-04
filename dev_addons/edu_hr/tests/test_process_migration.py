import importlib.util

from odoo.tests import tagged
from odoo.tools import file_path

from .common import EduHrCase

NOTE_MARKER = 'Chưa xác định'


def migration_module():
    path = file_path('edu_hr/migrations/19.0.2.11.0/post-migrate.py')
    spec = importlib.util.spec_from_file_location('edu_hr_migration_2_11_0', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@tagged('post_install', '-at_install', 'edu_hr')
class TestProcessMigration(EduHrCase):
    """Migration 2.11.0: năm -> ngày (kèm cờ ước lượng), Bổ nhiệm có từ ngày/đơn vị. Idempotent."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.dept = env['hr.department'].create({'name': 'Khoa Migration', 'unit_code': 'KMIG'})
        cls.pos = env['edu.hr.position'].create({'name': 'Chức vụ Migration'})
        cls.emp = env['hr.employee'].create({
            'name': 'Nhân Sự Migration', 'staff_code': '9800', 'is_staff': True,
            'department_id': cls.dept.id})
        env.flush_all()
        # Hồ sơ có bản ghi công tác từ 2020-01-01 tại cls.dept; lệnh bổ nhiệm 2022 sẽ tìm thấy đơn vị,
        # lệnh bổ nhiệm 2019 (trước mọi bản ghi công tác) thì không.
        env.cr.execute(
            "UPDATE hr_version SET date_version = '2020-01-01', department_id = %s WHERE employee_id = %s",
            [cls.dept.id, cls.emp.id])
        env.invalidate_all()

    # ---- dựng dữ liệu "cũ": cột năm còn trong DB, cột ngày trống ----
    def _legacy_columns(self):
        cr = self.env.cr
        for table, cols in (('edu_hr_personal_history', ('year_from', 'year_to')),
                            ('edu_hr_training', ('year_start', 'year_end'))):
            for col in cols:
                cr.execute('ALTER TABLE %s ADD COLUMN IF NOT EXISTS %s integer' % (table, col))

    def _legacy_personal(self, year_from, year_to, **extra):
        rec = self.env['edu.hr.personal.history'].create(dict({'employee_id': self.emp.id}, **extra))
        self.env.flush_all()
        self.env.cr.execute(
            'UPDATE edu_hr_personal_history SET year_from = %s, year_to = %s WHERE id = %s',
            [year_from, year_to, rec.id])
        self.env.invalidate_all()
        return rec

    def _legacy_training(self, year_start, year_end):
        rec = self.env['edu.hr.training'].create({'employee_id': self.emp.id})
        self.env.flush_all()
        self.env.cr.execute(
            'UPDATE edu_hr_training SET year_start = %s, year_end = %s WHERE id = %s',
            [year_start, year_end, rec.id])
        self.env.invalidate_all()
        return rec

    def _legacy_appointment(self, date=None, date_enjoyed=None, note=None):
        rec = self.env['edu.hr.appointment'].create({
            'employee_id': self.emp.id, 'decision_no': 'QĐ-MIG', 'position_id': self.pos.id,
            'date': date, 'date_enjoyed': date_enjoyed, 'note': note})
        return rec

    def run_migration(self):
        self.env.flush_all()
        result = migration_module().migrate_process_dates(self.env)
        self.env.invalidate_all()
        return result

    def snapshot(self):
        self.env.flush_all()
        self.env.cr.execute("""
            SELECT 'p', id, date_from::text, date_to::text, date_approx::text, NULL FROM edu_hr_personal_history
            UNION ALL SELECT 't', id, date_start::text, date_end::text, date_approx::text, NULL FROM edu_hr_training
            UNION ALL SELECT 'a', id, date_from::text, date_to::text, department_id::text, note FROM edu_hr_appointment
            ORDER BY 1, 2""")
        return self.env.cr.fetchall()

    # ---- năm -> ngày ----
    def test_valid_years_become_first_and_last_day_flagged_approximate(self):
        self._legacy_columns()
        rec = self._legacy_personal(2005, 2010)
        training = self._legacy_training(2006, 2010)
        result = self.run_migration()
        self.assertEqual((str(rec.date_from), str(rec.date_to), rec.date_approx),
                         ('2005-01-01', '2010-12-31', True))
        self.assertEqual((str(training.date_start), str(training.date_end), training.date_approx),
                         ('2006-01-01', '2010-12-31', True))
        self.assertEqual(result['personal_history'], 1)
        self.assertEqual(result['training'], 1)

    def test_year_zero_and_year_3000_are_not_converted(self):
        self._legacy_columns()
        zero = self._legacy_personal(0, 2010)
        far = self._legacy_personal(2005, 3000)
        both_bad = self._legacy_training(0, 3000)
        result = self.run_migration()
        # năm hợp lệ của dòng "một đầu xấu" vẫn được chuyển; đầu xấu để trống
        self.assertFalse(zero.date_from)
        self.assertEqual(str(zero.date_to), '2010-12-31')
        self.assertEqual(str(far.date_from), '2005-01-01')
        self.assertFalse(far.date_to)
        self.assertFalse(both_bad.date_start or both_bad.date_end)
        self.assertFalse(both_bad.date_approx)
        self.assertEqual(result['skipped_invalid_years'], 4)

    def test_missing_year_stays_empty(self):
        self._legacy_columns()
        rec = self._legacy_personal(None, 2010)
        self.run_migration()
        self.assertFalse(rec.date_from)
        self.assertEqual(str(rec.date_to), '2010-12-31')

    def test_already_converted_rows_are_not_touched(self):
        self._legacy_columns()
        rec = self._legacy_personal(
            2005, 2010, date_from='2005-07-15', date_to='2010-03-02', date_approx=False)
        self.run_migration()
        self.assertEqual((str(rec.date_from), str(rec.date_to), rec.date_approx),
                         ('2005-07-15', '2010-03-02', False))

    def test_migration_is_idempotent(self):
        self._legacy_columns()
        self._legacy_personal(2005, 2010)
        self._legacy_personal(0, 3000)
        self._legacy_training(2006, 2010)
        self._legacy_appointment(date='2022-01-01')
        self._legacy_appointment(date='2019-05-05', note='Ghi chú cũ')
        self._legacy_appointment()
        self.run_migration()
        first = self.snapshot()
        second_result = self.run_migration()
        self.assertEqual(self.snapshot(), first)
        self.assertEqual(second_result['personal_history'], 0)
        self.assertEqual(second_result['training'], 0)
        self.assertEqual(second_result['appointment'], 0)
        self.run_migration()
        self.assertEqual(self.snapshot(), first)

    def test_row_counts_do_not_change(self):
        self._legacy_columns()
        self._legacy_personal(2005, 2010)
        self._legacy_training(2006, 2010)
        self._legacy_appointment(date='2022-01-01')
        before = {m: self.env[m].search_count([]) for m in (
            'edu.hr.personal.history', 'edu.hr.training', 'edu.hr.appointment')}
        self.run_migration()
        after = {m: self.env[m].search_count([]) for m in before}
        self.assertEqual(before, after)

    def test_runs_without_legacy_columns(self):
        """DB cài mới không có cột năm: migration không lỗi và không đổi gì."""
        self.env.cr.execute('ALTER TABLE edu_hr_personal_history DROP COLUMN IF EXISTS year_from')
        self.env.cr.execute('ALTER TABLE edu_hr_personal_history DROP COLUMN IF EXISTS year_to')
        self.env.cr.execute('ALTER TABLE edu_hr_training DROP COLUMN IF EXISTS year_start')
        self.env.cr.execute('ALTER TABLE edu_hr_training DROP COLUMN IF EXISTS year_end')
        result = self.run_migration()
        self.assertEqual(result['personal_history'], 0)
        self.assertEqual(result['training'], 0)

    # ---- Bổ nhiệm ----
    def test_appointment_start_prefers_enjoyed_date_then_decision_date(self):
        both = self._legacy_appointment(date='2022-01-01', date_enjoyed='2022-03-01')
        only_decision = self._legacy_appointment(date='2022-05-05')
        self.run_migration()
        self.assertEqual(str(both.date_from), '2022-03-01')
        self.assertEqual(str(only_decision.date_from), '2022-05-05')

    def test_appointment_unit_comes_from_main_unit_on_that_date(self):
        known = self._legacy_appointment(date='2022-01-01')
        self.run_migration()
        self.assertEqual(known.department_id, self.dept)
        self.assertNotIn(NOTE_MARKER, known.note or '')

    def test_appointment_without_known_unit_stays_blank_and_is_noted_once(self):
        early = self._legacy_appointment(date='2019-05-05', note='Ghi chú cũ')
        self.run_migration()
        self.assertFalse(early.department_id)
        self.assertEqual(str(early.date_from), '2019-05-05')
        self.assertIn('Ghi chú cũ', early.note)
        self.assertEqual(early.note.count(NOTE_MARKER), 1)
        self.run_migration()
        self.assertEqual(early.note.count(NOTE_MARKER), 1)

    def test_appointment_without_any_date_is_left_alone(self):
        nodate = self._legacy_appointment()
        self.run_migration()
        self.assertFalse(nodate.date_from)
        self.assertFalse(nodate.department_id)

    def test_appointment_existing_values_are_kept(self):
        other_dept = self.env['hr.department'].create({'name': 'Khoa Khác Mig', 'unit_code': 'KMIG2'})
        rec = self.env['edu.hr.appointment'].create({
            'employee_id': self.emp.id, 'decision_no': 'QĐ-GIỮ', 'date': '2022-01-01',
            'date_from': '2022-09-09', 'department_id': other_dept.id})
        self.run_migration()
        self.assertEqual(str(rec.date_from), '2022-09-09')
        self.assertEqual(rec.department_id, other_dept)

    def test_post_migrate_script_calls_the_shared_function(self):
        """File migrations/19.0.2.11.0/post-migrate.py có hàm migrate(cr, version) gọi hàm dùng chung."""
        module = migration_module()
        self.assertTrue(callable(module.migrate))
        self.assertTrue(callable(module.migrate_process_dates))
        self.env.flush_all()
        module.migrate(self.env.cr, '19.0.2.10.0')
