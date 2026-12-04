from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import EduHrCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestProcesses(EduHrCase):
    """8 nhóm quá trình: tạo, ràng buộc, cô lập giữa các nhân sự."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.dept_a = env['hr.department'].create({'name': 'Khoa A Test', 'unit_code': 'KTEST_A'})
        cls.dept_b = env['hr.department'].create({'name': 'Khoa B Test', 'unit_code': 'KTEST_B'})
        cls.pos = env['edu.hr.position'].create({'name': 'Trưởng bộ môn Test'})
        cls.emp = env['hr.employee'].create({
            'name': 'Nhân Sự Quá Trình', 'staff_code': '9600', 'work_email': 'qt@t.vn',
            'is_lecturer': True, 'is_staff': True, 'department_id': cls.dept_a.id,
        })
        cls.other = env['hr.employee'].create({
            'name': 'Nhân Sự Khác', 'staff_code': '9601', 'work_email': 'nk2@t.vn',
            'is_staff': True, 'department_id': cls.dept_b.id,
        })

    def appointment_vals(self, **extra):
        return dict({
            'employee_id': self.emp.id, 'decision_no': 'QĐ-BN', 'date': '2022-01-01',
            'date_from': '2022-02-01', 'department_id': self.dept_a.id,
            'position_id': self.pos.id, 'allowance_coefficient': 0.5}, **extra)

    def test_create_all_processes(self):
        env = self.env
        env['edu.hr.salary.history'].create({
            'employee_id': self.emp.id, 'date_from': '2020-01-01',
            'salary_grade_code': '01.003', 'coefficient': 3.66})
        env['edu.hr.personal.history'].create({
            'employee_id': self.emp.id, 'date_from': '2005-03-10', 'date_to': '2010-06-30',
            'content': 'Sống tại Huế'})
        env['edu.hr.work.history'].create({
            'employee_id': self.emp.id, 'date_from': '2010-01-01', 'date_to': '2015-12-31',
            'content': 'Giảng dạy tại trường X'})
        env['edu.hr.training'].create({
            'employee_id': self.emp.id, 'date_start': '2006-09-05', 'date_end': '2010-06-20',
            'training_level': 'Đại học'})
        env['edu.hr.refresher'].create({
            'employee_id': self.emp.id, 'date_from': '2021-03-01', 'date_to': '2021-03-10',
            'content': 'Kỹ năng sư phạm', 'place': 'ĐH Sư phạm', 'certificate': 'CC-2021'})
        env['edu.hr.appointment'].create(self.appointment_vals())
        env['edu.hr.reward'].create({
            'employee_id': self.emp.id, 'decision_no': 'QĐ-02', 'date': '2023-01-01',
            'reward_type': 'Chiến sĩ thi đua', 'reason': 'Hoàn thành xuất sắc'})
        env['edu.hr.discipline'].create({
            'employee_id': self.emp.id, 'decision_no': 'QĐ-03', 'date': '2019-01-01',
            'discipline_type': 'Nhắc nhở', 'reason': 'Đi muộn'})
        total = sum(self.env[m].search_count([('employee_id', '=', self.emp.id)]) for m in (
            'edu.hr.salary.history', 'edu.hr.personal.history', 'edu.hr.work.history',
            'edu.hr.training', 'edu.hr.refresher', 'edu.hr.appointment', 'edu.hr.reward',
            'edu.hr.discipline'))
        self.assertEqual(total, 8)

    # ---- ngày đầy đủ + cờ ước lượng ----
    def test_personal_history_uses_dates_and_approx_flag(self):
        rec = self.env['edu.hr.personal.history'].create({
            'employee_id': self.emp.id, 'date_from': '2005-01-01', 'date_to': '2010-12-31'})
        self.assertFalse(rec.date_approx)
        rec.write({'date_approx': True})
        self.assertTrue(rec.date_approx)

    def test_training_uses_dates_and_approx_flag(self):
        rec = self.env['edu.hr.training'].create({
            'employee_id': self.emp.id, 'date_start': '2006-01-01', 'date_end': '2010-12-31',
            'date_approx': True})
        self.assertTrue(rec.date_approx)

    def test_legacy_year_columns_are_kept_for_one_version(self):
        """Q3: giữ cột năm cũ 1 phiên bản. Odoo XÓA cột của trường không còn khai báo khi nâng cấp
        module (đã gặp khi diễn tập 04/12/2026), nên 4 trường năm phải còn khai báo, chỉ đọc."""
        for model, cols in (('edu.hr.personal.history', ('year_from', 'year_to')),
                            ('edu.hr.training', ('year_start', 'year_end'))):
            for col in cols:
                field = self.env[model]._fields.get(col)
                self.assertIsNotNone(field, '%s.%s phải còn khai báo' % (model, col))
                self.assertTrue(field.readonly, '%s.%s phải chỉ đọc' % (model, col))
                table = self.env[model]._table
                self.env.cr.execute(
                    "SELECT 1 FROM information_schema.columns WHERE table_name = %s AND column_name = %s",
                    [table, col])
                self.assertTrue(self.env.cr.fetchone(), 'cột %s.%s phải còn trong DB' % (table, col))

    def test_legacy_year_fields_are_not_in_forms_or_lists(self):
        for model in ('edu.hr.personal.history', 'edu.hr.training'):
            for view_type in ('form', 'list'):
                arch = self.env[model].get_view(view_type=view_type)['arch']
                for col in ('year_from', 'year_to', 'year_start', 'year_end'):
                    self.assertNotIn(col, arch, '%s %s không được hiện %s' % (model, view_type, col))

    def test_personal_history_date_constraint(self):
        with self.assertRaises(ValidationError):
            self.env['edu.hr.personal.history'].create({
                'employee_id': self.emp.id, 'date_from': '2010-01-01', 'date_to': '2000-12-31'})
        # cùng ngày là hợp lệ; bỏ trống một đầu là hợp lệ
        self.env['edu.hr.personal.history'].create({
            'employee_id': self.emp.id, 'date_from': '2010-01-01', 'date_to': '2010-01-01'})
        self.env['edu.hr.personal.history'].create({
            'employee_id': self.emp.id, 'date_from': '2010-01-01'})

    def test_training_date_constraint(self):
        with self.assertRaises(ValidationError):
            self.env['edu.hr.training'].create({
                'employee_id': self.emp.id, 'date_start': '2010-01-01', 'date_end': '2009-12-31'})

    def test_refresher_and_work_history_date_constraint(self):
        with self.assertRaises(ValidationError):
            self.env['edu.hr.refresher'].create({
                'employee_id': self.emp.id, 'date_from': '2021-03-10', 'date_to': '2021-03-01'})
        with self.assertRaises(ValidationError):
            self.env['edu.hr.work.history'].create({
                'employee_id': self.emp.id, 'date_from': '2015-01-01', 'date_to': '2014-01-01'})

    # ---- Bổ nhiệm ----
    def test_appointment_has_period_unit_and_position(self):
        rec = self.env['edu.hr.appointment'].create(self.appointment_vals(date_to='2025-01-31'))
        self.assertEqual(rec.department_id, self.dept_a)
        self.assertEqual(str(rec.date_from), '2022-02-01')
        self.assertEqual(rec.position_title, 'Trưởng bộ môn Test')

    def test_appointment_end_not_before_start(self):
        with self.assertRaises(ValidationError):
            self.env['edu.hr.appointment'].create(self.appointment_vals(date_to='2022-01-31'))

    def test_appointment_unique_per_employee_unit_position_start(self):
        self.env['edu.hr.appointment'].create(self.appointment_vals())
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self.env['edu.hr.appointment'].create(self.appointment_vals(decision_no='QĐ-KHÁC'))
        # khác ngày bắt đầu, khác đơn vị hoặc khác nhân sự thì được
        self.env['edu.hr.appointment'].create(self.appointment_vals(date_from='2023-02-01'))
        self.env['edu.hr.appointment'].create(self.appointment_vals(department_id=self.dept_b.id))
        self.env['edu.hr.appointment'].create(self.appointment_vals(employee_id=self.other.id))

    # ---- số quyết định bắt buộc ----
    def test_decision_no_required_on_create(self):
        for model, vals in (
                ('edu.hr.appointment', self.appointment_vals()),
                ('edu.hr.reward', {'employee_id': self.emp.id, 'reward_type': 'X'}),
                ('edu.hr.discipline', {'employee_id': self.emp.id, 'discipline_type': 'X'})):
            for blank in (False, '', '   '):
                with self.assertRaises(ValidationError, msg='%s %r' % (model, blank)), \
                        self.env.cr.savepoint():
                    self.env[model].create(dict(vals, decision_no=blank))
            self.assertTrue(self.env[model].create(dict(vals, decision_no=' QĐ-OK ')))

    def test_decision_no_cannot_be_blanked_on_write(self):
        rec = self.env['edu.hr.reward'].create({
            'employee_id': self.emp.id, 'decision_no': 'QĐ-XOA', 'reward_type': 'X'})
        for blank in (False, '', '  '):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                rec.write({'decision_no': blank})
        self.assertEqual(rec.decision_no, 'QĐ-XOA')

    def _legacy_blank_reward(self):
        rec = self.env['edu.hr.reward'].create({
            'employee_id': self.emp.id, 'decision_no': 'TẠM', 'reward_type': 'Cũ'})
        self.env.flush_all()
        self.env.cr.execute('UPDATE edu_hr_reward SET decision_no = NULL WHERE id = %s', [rec.id])
        self.env.invalidate_all()
        return rec

    def test_legacy_row_without_decision_no_is_readable_and_searchable(self):
        rec = self._legacy_blank_reward()
        self.assertFalse(rec.decision_no)
        self.assertIn(rec, self.env['edu.hr.reward'].search([('employee_id', '=', self.emp.id)]))
        rec.unlink()

    def test_legacy_row_must_get_decision_no_when_edited(self):
        rec = self._legacy_blank_reward()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            rec.write({'reason': 'Sửa lý do mà không bổ sung số quyết định'})
        rec.write({'reason': 'Đã bổ sung', 'decision_no': 'QĐ-BỔ-SUNG'})
        self.assertEqual(rec.decision_no, 'QĐ-BỔ-SUNG')

    def test_legacy_row_is_not_blocked_by_internal_recompute(self):
        """Đổi mã nhân sự làm Odoo tính lại `staff_code` lưu trên dòng cũ; không được báo lỗi."""
        rec = self._legacy_blank_reward()
        self.emp.write({'staff_code': '9699'})
        self.env.flush_all()
        self.assertEqual(rec.staff_code, '9699')
        self.emp.write({'staff_code': '9600'})
        self.env.flush_all()

    # ---- Trang cá nhân ----
    def test_processes_are_isolated_per_employee(self):
        """Trang cá nhân chỉ trả quá trình của chính mình."""
        self.env['edu.hr.reward'].create({
            'employee_id': self.other.id, 'decision_no': 'QĐ-NK', 'reward_type': 'CỦA NGƯỜI KHÁC'})
        self.env['edu.hr.reward'].create({
            'employee_id': self.emp.id, 'decision_no': 'QĐ-TÔI', 'reward_type': 'CỦA TÔI'})
        self.emp.write({'user_id': self.manager.id})
        page = self.env['edu.hr.personal.view'].with_user(self.manager).get_personal_page()
        rewards = [p for p in page['processes'] if p['title'] == 'Khen thưởng'][0]
        contents = [r['content'] for r in rewards['rows']]
        self.assertIn('CỦA TÔI', contents)
        self.assertFalse([c for c in contents if 'CỦA NGƯỜI KHÁC' in c])

    def test_personal_page_shows_dates_and_marks_approximate(self):
        Hist = self.env['edu.hr.personal.history']
        Hist.create({'employee_id': self.emp.id, 'date_from': '2005-03-10',
                     'date_to': '2010-06-30', 'content': 'CHÍNH XÁC'})
        Hist.create({'employee_id': self.emp.id, 'date_from': '2008-01-01',
                     'date_to': '2012-12-31', 'date_approx': True, 'content': 'ƯỚC LƯỢNG'})
        self.env['edu.hr.training'].create({
            'employee_id': self.emp.id, 'date_start': '2006-09-05', 'date_end': '2010-06-20',
            'training_level': 'Đại học', 'date_approx': False})
        self.env['edu.hr.training'].create({
            'employee_id': self.emp.id, 'date_start': '2011-01-01', 'date_end': '2013-12-31',
            'date_approx': True, 'training_level': 'Thạc sĩ'})
        self.emp.write({'user_id': self.plain.id})
        page = self.env['edu.hr.personal.view'].with_user(self.plain).get_personal_page()
        by_title = {p['title']: {r['content']: r['period'] for r in p['rows']}
                    for p in page['processes']}
        self.assertEqual(by_title['Lịch sử bản thân']['CHÍNH XÁC'], '2005-03-10 – 2010-06-30')
        self.assertEqual(by_title['Lịch sử bản thân']['ƯỚC LƯỢNG'], '~2008 – ~2012')
        self.assertEqual(by_title['Đào tạo']['Đại học'], '2006-09-05 – 2010-06-20')
        self.assertEqual(by_title['Đào tạo']['Thạc sĩ'], '~2011 – ~2013')

    def test_personal_page_appointment_row_uses_period(self):
        self.env['edu.hr.appointment'].create(self.appointment_vals(date_to='2025-01-31'))
        self.emp.write({'user_id': self.plain.id})
        page = self.env['edu.hr.personal.view'].with_user(self.plain).get_personal_page()
        rows = [p for p in page['processes'] if p['title'] == 'Bổ nhiệm'][0]['rows']
        self.assertEqual(rows[0]['period'], '2022-02-01 – 2025-01-31')
        self.assertIn('Trưởng bộ môn Test', rows[0]['content'])

    def test_resume_report_data_still_builds(self):
        self.env['edu.hr.personal.history'].create({
            'employee_id': self.emp.id, 'date_from': '2005-01-01', 'content': 'X'})
        self.emp.write({'user_id': self.manager.id})
        data = self.env['edu.hr.report.service'].with_user(self.manager).get_resume_data()
        self.assertTrue([p for p in data['processes'] if p['title'] == 'Lịch sử bản thân'][0]['rows'])

    def test_plain_user_cannot_read_process_models(self):
        """Nhân sự thường không đọc trực tiếp các model quá trình."""
        self.env['edu.hr.salary.history'].create({
            'employee_id': self.emp.id, 'date_from': '2020-01-01', 'coefficient': 2.34})
        self.assertDenied(lambda: self.env['edu.hr.salary.history'].with_user(
            self.plain).search_read([], ['coefficient']))
        self.assertDenied(lambda: self.env['edu.hr.reward'].with_user(
            self.plain).create({'employee_id': self.emp.id, 'decision_no': 'X', 'reward_type': 'TỰ KHAI'}))

    def test_plain_user_still_sees_processes_on_personal_page(self):
        """Dù không đọc được ORM trực tiếp, trang cá nhân vẫn trả quá trình của mình."""
        self.env['edu.hr.training'].create({
            'employee_id': self.emp.id, 'date_start': '2006-01-01', 'date_end': '2010-12-31',
            'training_level': 'Thạc sĩ'})
        self.emp.write({'user_id': self.plain.id})
        page = self.env['edu.hr.personal.view'].with_user(self.plain).get_personal_page()
        training = [p for p in page['processes'] if p['title'] == 'Đào tạo'][0]
        self.assertIn('Thạc sĩ', [r['content'] for r in training['rows']])
