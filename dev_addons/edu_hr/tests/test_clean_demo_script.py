"""Đợt 2.21 (T4): script dọn dữ liệu minh họa `scripts/clean_demo_data.py` chạy trên dữ liệu giả của DB thử.

Script nằm ngoài module (chạy trong `odoo-bin shell`, phải dùng được cả với mã 2.20 ở lộ trình B), nên test nạp nó bằng `runpy`
từ thư mục `scripts` cạnh `dev_addons`; không thấy tệp thì bỏ qua test. Gọi `main(..., commit=False)`: chạy thật trong giao dịch
của test, không commit. Phần NCKH/KPI kiểm ở lượt chạy đầu-cuối trên DB thử có cài hai module đó (báo cáo T4).
"""
import os
import runpy
import unittest
from unittest.mock import patch

from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import EduHrCase, sd

SCRIPT = os.path.normpath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'scripts', 'clean_demo_data.py'))
D10 = sd(2026, 12, 10)


@tagged('post_install', '-at_install', 'edu_hr')
class TestCleanDemoScript(EduHrCase):

    @classmethod
    def setUpClass(cls):
        if not os.path.exists(SCRIPT):
            raise unittest.SkipTest('Không thấy scripts/clean_demo_data.py cạnh dev_addons.')
        super().setUpClass()
        cls.ns = runpy.run_path(SCRIPT, run_name='edu_clean_demo_data')
        env = cls.env
        group_user = env.ref('base.group_user').id
        cls.admin2 = cls._make_user('cd_admin_two', [env.ref('edu_hr.group_edu_hr_manager').id,
                                                     env.ref('base.group_system').id])
        cls.main_unit = env['hr.department'].create({'name': 'ĐV dọn chính', 'unit_code': 'CL_MAIN',
                                                     'unit_type_id': env.ref('edu_hr.unit_type_phong').id})
        cls.other_unit = env['hr.department'].create({'name': 'ĐV dọn khác', 'unit_code': 'CL_X',
                                                      'unit_type_id': env.ref('edu_hr.unit_type_phong').id})
        cls.position = env['edu.hr.position'].create({'name': 'Chuyên viên dọn', 'permission_hint': 'khac'})

        def person(code, user=None, **extra):
            vals = {'name': 'Nhân sự %s' % code, 'staff_code': code, 'is_lecturer': True,
                    'department_id': cls.main_unit.id}
            vals.update(extra)
            employee = env['hr.employee'].create(vals)
            if user:
                employee.user_id = user.id
            return employee

        cls.keep_user = cls._make_user('cd_keep', [group_user])
        cls.keep = person('0007', cls.keep_user)
        cls.no_code = env['hr.employee'].create({'name': 'Hồ sơ không mã', 'department_id': cls.main_unit.id})
        cls.plain_user = cls._make_user('cd_plain', [group_user])
        cls.e1 = person('CL001', cls.plain_user)
        cls.e2 = person('CL002')
        cls.admin_user = cls._make_user('cd_admin_linked', [env.ref('base.group_system').id])
        cls.e3 = person('CL003', cls.admin_user)
        cls.stuck_user = cls._make_user('cd_stuck', [group_user])
        cls.e4 = person('CL004', cls.stuck_user)
        # Tài khoản còn bị một khóa ngoại restrict giữ (tác vụ định kỳ chạy bằng tài khoản này): không xóa được.
        cls.cron = env['ir.cron'].create({
            'name': 'Tác vụ giữ tài khoản (test dọn)', 'model_id': env.ref('base.model_res_partner').id,
            'state': 'code', 'code': 'pass', 'user_id': cls.stuck_user.id, 'active': False})

        RA = env['edu.hr.role.assignment'].with_user(cls.admin2)
        RA.create({'employee_id': cls.keep.id, 'role': 'deputy_office', 'department_id': cls.other_unit.id,
                   'decision_no': 'QĐ-CL-1', 'date_from': sd(2026, 9, 1)})
        RA.create({'employee_id': cls.e1.id, 'role': 'head_office', 'department_id': cls.other_unit.id,
                   'decision_no': 'QĐ-CL-2', 'date_from': sd(2026, 9, 1)})
        cls.manual = env['edu.hr.appointment'].create({
            'employee_id': cls.e2.id, 'decision_no': 'QĐ-CL-3', 'date_from': sd(2026, 1, 1),
            'department_id': cls.other_unit.id, 'position_id': cls.position.id})
        cls.attachment = env['ir.attachment'].create({
            'name': 'qd.pdf', 'raw': b'%PDF-1.4 test', 'res_model': 'edu.hr.appointment', 'res_id': cls.manual.id})
        Transfer = env['edu.hr.transfer'].with_user(cls.manager)
        applied = Transfer.create({'employee_id': cls.e2.id, 'department_to': cls.other_unit.id, 'effective_date': D10,
                                   'decision_no': 'QĐ-CL-4'})
        applied.action_confirm()
        applied.action_apply()
        cls.applied_state = applied.state
        third_unit = env['hr.department'].create({'name': 'ĐV dọn 3', 'unit_code': 'CL_Y',
                                                  'unit_type_id': env.ref('edu_hr.unit_type_phong').id})
        Post = env['edu.hr.concurrent.post'].with_user(cls.manager)
        Post.create({'employee_id': cls.e1.id, 'department_id': cls.other_unit.id, 'position_id': cls.position.id,
                     'date_from': sd(2026, 9, 1), 'decision_no': 'QĐ-CL-5'})
        Post.create({'employee_id': cls.keep.id, 'department_id': third_unit.id, 'position_id': cls.position.id,
                     'date_from': sd(2026, 9, 1), 'decision_no': 'QĐ-CL-6'})
        Salary = env['edu.hr.salary.history']
        cls.keep_salary = Salary.create({'employee_id': cls.keep.id, 'date_from': sd(2020, 1, 1),
                                         'salary_grade_code': 'V.07.01.03', 'coefficient': 2.34})
        Salary.create({'employee_id': cls.e1.id, 'date_from': sd(2020, 1, 1), 'salary_grade_code': 'V.07.01.03',
                       'coefficient': 2.34})
        cls.e1.message_post(body='Ghi chú trên hồ sơ sẽ bị xóa')
        cls.e4.with_user(cls.admin2).write({'work_status': 'resigned', 'work_status_date': sd(2026, 12, 1),
                                            'work_status_reason': 'Thôi việc'})
        cls.e1_partner = cls.e1.work_contact_id

    # ------------------------------------------------------------------ tiện ích
    def run_script(self, **kwargs):
        lines = []
        options = {'mode': 'execute', 'confirm': self.env.cr.dbname, 'keep': '0007', 'force': False, 'debug': True,
                   'commit': False, 'out': lines.append}
        options.update(kwargs)
        with mute_logger('odoo.sql_db'):     # tài khoản còn bị khóa ngoại giữ: DELETE lỗi trong savepoint là chủ đích
            code = self.ns['main'](self.env, **options)
        self.env.invalidate_all()
        return code, lines

    def counts(self):
        names = [name for name, _label in self.ns['BUSINESS'] if name in self.env.registry]
        names += ['hr.employee', 'hr.version', 'res.users', 'res.partner', 'edu.hr.audit.log', 'edu.hr.salary.history',
                  'hr.department', 'ir.attachment']
        return {name: self.env[name].sudo().with_context(active_test=False).search_count([]) for name in names}

    # ------------------------------------------------------------------ chốt an toàn
    def test_only_the_real_db_or_test_dbs_are_accepted(self):
        check = self.ns['check_db_name']
        self.assertTrue(check('odoo_education'))
        self.assertTrue(check('edu_hr_test_ci_1'))
        for name in ('odoo_education_copy', 'odoo', 'postgres', 'edu_hr_tes', 'x_edu_hr_test'):
            self.assertFalse(check(name), name)

    def test_bad_parameters_change_nothing(self):
        before = self.counts()
        cases = [
            ({'mode': 'xoa'}, 'EDU_CLEAN_MODE'),
            ({'confirm': ''}, 'EDU_CLEAN_CONFIRM'),
            ({'confirm': 'odoo_education'}, 'EDU_CLEAN_CONFIRM'),
            ({'keep': '9999'}, 'thấy 0'),
            ({'keep': ''}, 'EDU_CLEAN_KEEP trống'),
        ]
        for options, message in cases:
            with self.subTest(options=options):
                code, lines = self.run_script(**options)
                self.assertEqual(code, 2)
                self.assertIn(message, '\n'.join(lines))
                self.assertEqual(self.counts(), before)

    # ------------------------------------------------------------------ chạy thử
    def test_a_dry_run_reports_the_numbers_and_changes_nothing(self):
        before = self.counts()
        code, lines = self.run_script(mode='dry-run', confirm='')
        self.assertEqual(code, 0)
        text = '\n'.join(lines)
        self.assertIn('[B15] Tự kiểm sau dọn: ĐẠT', text)
        self.assertIn('CHẠY THỬ', text)
        self.assertIn('[B10] Hồ sơ nhân sự có mã (trừ hồ sơ được giữ): 4', text)
        self.assertEqual(self.counts(), before)
        self.assertTrue(self.e1.exists() and self.plain_user.exists())

    def test_the_output_has_numbers_only_no_names_codes_or_logins(self):
        _code, lines = self.run_script(mode='dry-run', confirm='', debug=False)
        text = '\n'.join(lines)
        for secret in ('CL001', 'CL004', 'Nhân sự CL', 'Nhân sự 0007', 'cd_plain', 'cd_stuck', '@'):
            self.assertNotIn(secret, text)

    # ------------------------------------------------------------------ chạy thật
    def test_execute_removes_demo_data_and_keeps_what_must_stay(self):
        self.assertEqual(self.applied_state, 'applied')
        units = self.env['hr.department'].with_context(active_test=False).search_count([])
        last_mail = self.env['mail.mail'].sudo().search([], order='id desc', limit=1).id or 0
        code, lines = self.run_script()
        self.assertEqual(code, 0, '\n'.join(lines))
        self.assertIn('ĐÃ DỌN XONG', '\n'.join(lines))
        for name, _label in self.ns['BUSINESS']:
            if name in self.env.registry:
                self.assertEqual(self.env[name].sudo().with_context(active_test=False).search_count([]), 0, name)
        Employee = self.env['hr.employee'].with_context(active_test=False)
        self.assertEqual(Employee.search([('staff_code', '!=', False)]), self.keep)
        self.assertTrue(self.no_code.exists())                                   # G6a: hồ sơ không mã giữ lại
        self.assertTrue(self.keep_salary.exists())                               # G6b: quá trình khác của 0007 giữ lại
        self.assertEqual(self.env['edu.hr.salary.history'].search_count([]), 1)
        self.assertFalse(self.keep.position_id)                                  # không còn vai thì không còn chức vụ
        self.assertTrue(self.keep_user.exists() and self.keep_user.active)
        self.assertFalse(self.plain_user.exists())                               # tài khoản của hồ sơ bị xóa
        self.assertFalse(self.e1_partner.exists())
        self.assertTrue(self.admin_user.exists() and self.admin_user.active)     # tài khoản quản trị không bao giờ xóa
        self.assertTrue(self.stuck_user.exists())                                # G6e: không xóa được -> lưu trữ, đổi login
        self.assertFalse(self.stuck_user.active)
        self.assertTrue(self.stuck_user.login.startswith('xoa-') and self.stuck_user.login.endswith('@invalid.invalid'))
        self.assertTrue(self.env.ref('base.user_admin').active)
        self.assertTrue(self.admin2.exists() and self.admin2.active)
        self.assertFalse(self.attachment.exists())
        self.assertEqual(self.env['mail.message'].search_count([('model', '=', 'hr.employee'), ('res_id', '=', self.e1.id)]), 0)
        self.assertEqual(self.env['hr.department'].with_context(active_test=False).search_count([]), units)
        self.assertFalse(self.env['mail.mail'].sudo().search_count([('id', '>', last_mail)]),
                         'script dọn không được tạo thư (đổi login qua ORM sinh thư "Security Update")')
        logs = self.env['edu.hr.audit.log'].sudo().search([])
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs.field_label, self.ns['MILESTONE'])
        self.assertNotIn('CL0', logs.new_value)

    def test_running_it_twice_is_harmless(self):
        self.assertEqual(self.run_script()[0], 0)
        code, lines = self.run_script()
        self.assertEqual(code, 0, '\n'.join(lines))
        self.assertIn('[B10] Hồ sơ nhân sự có mã (trừ hồ sơ được giữ): 0', '\n'.join(lines))

    # ------------------------------------------------------------------ hoàn tác khi có sự cố
    def test_a_failed_self_check_rolls_everything_back(self):
        Cleaner = self.ns['Cleaner']
        original = Cleaner.check

        def failing(cleaner, keep, before):
            original(cleaner, keep, before)
            cleaner.failures.append('[C9] lỗi giả lập')

        before = self.counts()
        with patch.object(Cleaner, 'check', failing):
            code, lines = self.run_script()
        self.assertEqual(code, 3)
        self.assertIn('ĐÃ HOÀN TÁC', '\n'.join(lines))
        self.assertEqual(self.counts(), before)

    def test_an_error_in_any_step_rolls_everything_back(self):
        before = self.counts()

        def broken(cleaner, users, keep):
            raise ValueError('lỗi giả lập')

        with patch.object(self.ns['Cleaner'], 'clean_users', broken):
            code, lines = self.run_script(debug=False)
        self.assertEqual(code, 5)
        text = '\n'.join(lines)
        self.assertIn('LỖI sau bước B10b: ValueError. ĐÃ HOÀN TÁC.', text)
        self.assertNotIn('lỗi giả lập', text)                                   # mặc định không in nội dung lỗi
        self.assertEqual(self.counts(), before)
