"""Đợt F1: không lộ dữ liệu giữa các đơn vị (L1 kiêm nhiệm xuyên đơn vị, L4 người giữ vai, L5 trường
client gửi, L6 chuyển đơn vị) — kiểm bằng RPC của người dùng thật."""
from datetime import timedelta

from odoo.exceptions import AccessError
from odoo.tests import tagged

from .scope_common import ALL_PROCESS_MODELS, MIN_VALUES, UNIT_MODELS, ScopeCase

NON_APPOINTMENT_READS = (
    'edu.hr.personal.history', 'edu.hr.work.history', 'edu.hr.training', 'edu.hr.refresher',
    'edu.hr.reward', 'edu.hr.discipline', 'edu.hr.salary.history',
)


@tagged('post_install', '-at_install', 'edu_hr')
class TestScopeIsolation(ScopeCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        # Mỗi nhân sự có đủ loại quá trình để kiểm tra "không thấy gì ngoài phạm vi".
        for employee in (cls.emp_a, cls.emp_b):
            for model, values in MIN_VALUES.items():
                extra = {'department_id': employee.department_id.id} if model == 'edu.hr.appointment' else {}
                env[model].create({'employee_id': employee.id, **values, **extra})
            env['edu.hr.salary.history'].create({
                'employee_id': employee.id, 'date_from': '2024-01-01', 'coefficient': 3.0})

    def hold_post(self, employee, unit):
        position = self.env['edu.hr.position'].search([('name', '=', 'Kiêm nhiệm thử F')]) or \
            self.env['edu.hr.position'].create({'name': 'Kiêm nhiệm thử F'})
        return self.env['edu.hr.concurrent.post'].create({
            'employee_id': employee.id, 'department_id': unit.id, 'date_from': self.today,
            'position_id': position.id, 'decision_no': 'QĐ-KN-ISO'})

    # ---------------------------------------------------------------- Giữa các đơn vị
    def test_head_cannot_list_or_read_other_faculty(self):
        profiles = self.profiles(self.head_a)
        listed = {row['id'] for row in profiles.list_profiles('F-')['rows']}
        self.assertEqual(listed, {self.emp_a.id, self.emp_a2.id, self.emp_fac_a.id})
        for employee in (self.emp_b, self.emp_c):
            with self.subTest(employee=employee.name):
                self.deny(profiles.read_profile, employee.id)
                self.deny(profiles.update_profile, employee.id, {'alias_name': 'x'})
                self.deny(profiles.remove_profile, employee.id, self.subject_b.id)
                self.deny(profiles.set_work_status, employee.id, 'on_leave', self.yesterday(), 'Lý do')
                for model in UNIT_MODELS:
                    self.deny(profiles.list_processes, employee.id, model)
                    self.deny(profiles.create_process, employee.id, model, self.values(model))

    def test_head_cannot_use_foreign_record_ids_or_foreign_units(self):
        profiles = self.profiles(self.head_a)
        for model in UNIT_MODELS:
            record = self.env[model].search([('employee_id', '=', self.emp_b.id)], limit=1)
            with self.subTest(model=model):
                self.deny(profiles.update_process, model, record.id, {'note': 'x'})
                self.deny(profiles.delete_process, model, record.id)
                self.assertTrue(record.exists())
                self.assertFalse(record.note)
        self.deny(profiles.create_profile, self.subject_b.id, {'name': 'Lạ', 'staff_code': 'F-X'})
        self.deny(profiles.create_profile, self.center.id, {'name': 'Lạ', 'staff_code': 'F-X'})

    def test_subject_head_does_not_see_parent_faculty_or_sibling_subjects(self):
        profiles = self.profiles(self.deputy_sa)
        self.assertEqual({row['id'] for row in profiles.list_profiles('F-')['rows']}, {self.emp_a.id})
        for employee in (self.emp_a2, self.emp_fac_a, self.emp_b):
            with self.subTest(employee=employee.name):
                self.deny(profiles.read_profile, employee.id)
                self.deny(profiles.list_processes, employee.id, 'edu.hr.reward')

    def test_scoped_search_does_not_leak_other_units(self):
        rows = self.profiles(self.head_b).list_profiles('F-')['rows']
        self.assertEqual([row['id'] for row in rows], [self.emp_b.id])
        rows = self.profiles(self.head_b).list_profiles('NS A')['rows']
        self.assertEqual(rows, [])

    def test_discipline_and_salary_never_reach_unit_managers(self):
        profiles = self.profiles(self.head_a)
        for model in ('edu.hr.discipline', 'edu.hr.salary.history'):
            self.deny(profiles.list_processes, self.emp_a.id, model)

    def test_rector_reads_decisions_of_everyone_but_nothing_else(self):
        profiles = self.profiles(self.rector)
        for model in ('edu.hr.appointment', 'edu.hr.reward', 'edu.hr.discipline'):
            for employee in (self.emp_a, self.emp_b):
                rows = profiles.list_processes(employee.id, model)['rows']
                with self.subTest(model=model, employee=employee.name):
                    self.assertEqual(len(rows), 1)
                    self.assertEqual(self.env[model].browse(rows[0]['id']).employee_id, employee)
        for model in ('edu.hr.personal.history', 'edu.hr.work.history', 'edu.hr.training',
                      'edu.hr.refresher', 'edu.hr.salary.history'):
            self.deny(profiles.list_processes, self.emp_a.id, model)

    # ---------------------------------------------------------------- L1: kiêm nhiệm xuyên đơn vị
    def test_concurrent_only_coverage_gives_summary_and_scoped_appointments_only(self):
        self.hold_post(self.emp_a, self.faculty_b)
        appointment_here = self.make_record('edu.hr.appointment', self.emp_a, department_id=self.faculty_b.id,
                                            decision_no='QĐ-BN-B')
        profiles = self.profiles(self.head_b)
        profile = profiles.read_profile(self.emp_a.id)
        self.assertEqual(profile['id'], self.emp_a.id)
        self.assertEqual(profile['editable_fields'], [])
        capabilities = profile['capabilities']
        self.assertFalse(any(capabilities[key] for key in ('edit_profile', 'set_leave', 'delete_profile')))
        self.assertTrue(capabilities['end_concurrent'])
        self.assertEqual([(item['model'], item['read'], item['create']) for item in capabilities['processes']],
                         [('edu.hr.appointment', True, False)])
        rows = profiles.list_processes(self.emp_a.id, 'edu.hr.appointment')['rows']
        self.assertEqual([row['id'] for row in rows], [appointment_here.id])
        self.assertFalse(rows[0]['can_edit'])
        self.assertFalse(rows[0]['can_delete'])
        # không đọc, không sửa phần còn lại
        for model in NON_APPOINTMENT_READS:
            with self.subTest(model=model):
                self.deny(profiles.list_processes, self.emp_a.id, model)
        self.deny(profiles.update_process, 'edu.hr.appointment', appointment_here.id, {'note': 'x'})
        self.deny(profiles.delete_process, 'edu.hr.appointment', appointment_here.id)
        foreign = self.env['edu.hr.appointment'].search([
            ('employee_id', '=', self.emp_a.id), ('department_id', '=', self.subject_a.id)], limit=1)
        self.deny(profiles.update_process, 'edu.hr.appointment', foreign.id, {'note': 'x'})
        self.deny(profiles.create_process, self.emp_a.id, 'edu.hr.appointment',
                  dict(self.values('edu.hr.appointment'), department_id=self.faculty_b.id))
        self.deny(profiles.update_profile, self.emp_a.id, {'alias_name': 'Trưởng B sửa'})
        self.deny(profiles.set_work_status, self.emp_a.id, 'on_leave', self.yesterday(), 'Lý do')
        self.assertFalse(self.emp_a.alias_name)

    def test_concurrent_only_head_can_still_end_the_post_but_secretary_cannot(self):
        post = self.hold_post(self.emp_a, self.faculty_b)
        secretary_unit = self.make_secretary(self.faculty_b)
        self.deny(self.profiles(self.secretary_user).remove_profile, self.emp_a.id, self.faculty_b.id)
        self.assertFalse(post.date_to)
        secretary_unit.active = False
        self.assertEqual(self.profiles(self.head_b).remove_profile(self.emp_a.id, self.faculty_b.id), 'ended')
        self.assertEqual(post.date_to, self.today)
        self.assertTrue(self.emp_a.active)

    def test_main_unit_head_keeps_full_control_of_concurrent_employee(self):
        self.hold_post(self.emp_a, self.faculty_b)
        profiles = self.profiles(self.head_a)
        capabilities = profiles.read_profile(self.emp_a.id)['capabilities']
        self.assertTrue(capabilities['edit_profile'])
        self.assertEqual(len(capabilities['processes']), len(UNIT_MODELS))
        profiles.update_profile(self.emp_a.id, {'alias_name': 'Đơn vị chính sửa'})
        self.assertEqual(self.emp_a.alias_name, 'Đơn vị chính sửa')

    def test_post_in_the_future_or_ended_gives_no_access(self):
        post = self.hold_post(self.emp_a, self.faculty_b)
        profiles = self.profiles(self.head_b)
        self.assertEqual(profiles.read_profile(self.emp_a.id)['id'], self.emp_a.id)
        post.write({'date_from': self.today + timedelta(days=1)})
        self.deny(profiles.read_profile, self.emp_a.id)
        self.deny(profiles.list_processes, self.emp_a.id, 'edu.hr.appointment')
        post.write({'date_from': self.today - timedelta(days=3), 'date_to': self.today - timedelta(days=1)})
        self.deny(profiles.read_profile, self.emp_a.id)

    # ---------------------------------------------------------------- L6: chuyển đơn vị
    def test_transferred_employee_leaves_the_former_head_at_once(self):
        record = self.env['edu.hr.reward'].search([('employee_id', '=', self.emp_a.id)], limit=1)
        profiles_a, profiles_b = self.profiles(self.head_a), self.profiles(self.head_b)
        self.assertEqual(profiles_a.read_profile(self.emp_a.id)['id'], self.emp_a.id)
        self.emp_a.create_version({'date_version': self.today, 'department_id': self.subject_b.id}).write({
            'department_id': self.subject_b.id})
        self.deny(profiles_a.read_profile, self.emp_a.id)
        self.deny(profiles_a.list_processes, self.emp_a.id, 'edu.hr.reward')
        self.deny(profiles_a.update_process, 'edu.hr.reward', record.id, {'note': 'cũ'})
        self.deny(profiles_a.update_profile, self.emp_a.id, {'alias_name': 'x'})
        self.assertEqual(profiles_b.read_profile(self.emp_a.id)['id'], self.emp_a.id)
        self.assertIn(record.id, [row['id'] for row in profiles_b.list_processes(self.emp_a.id, 'edu.hr.reward')['rows']])
        # người cũ KHÔNG tự mất quyền: chỉ cảnh báo (kiểm ở test_scope_warnings)
        self.assertTrue(self.grant_head_a.active)

    def test_future_dated_transfer_does_not_move_scope_early(self):
        self.emp_a.create_version({
            'date_version': self.today + timedelta(days=3), 'department_id': self.subject_b.id,
        }).write({'department_id': self.subject_b.id})
        self.assertEqual(self.profiles(self.head_a).read_profile(self.emp_a.id)['id'], self.emp_a.id)
        self.deny(self.profiles(self.head_b).read_profile, self.emp_a.id)

    # ---------------------------------------------------------------- Hiệu lực quyền / trạng thái hồ sơ
    def test_expired_or_archived_grant_blocks_every_call(self):
        profiles = self.profiles(self.head_a)
        self.assertTrue(profiles.list_profiles()['rows'])
        self.grant_head_a.write({'date_from': self.today - timedelta(days=4),
                                 'date_to': self.today - timedelta(days=1)})
        calls = (
            (profiles.list_profiles,), (profiles.read_profile, self.emp_a.id),
            (profiles.update_profile, self.emp_a.id, {'alias_name': 'x'}),
            (profiles.list_processes, self.emp_a.id, 'edu.hr.reward'),
            (profiles.create_process, self.emp_a.id, 'edu.hr.reward', self.values('edu.hr.reward')),
            (profiles.set_work_status, self.emp_a.id, 'on_leave', self.yesterday(), 'Lý do'),
        )
        for call in calls:
            with self.subTest(call=call[0].__name__):
                self.deny(*call)
        self.grant_head_a.write({'date_to': False})
        self.grant_head_a.active = False
        with self.subTest(call='archived'):
            self.deny(profiles.list_profiles)

    def test_grant_id_of_another_user_is_rejected(self):
        for call in (
            (self.profiles(self.head_a).list_processes, self.emp_a.id, 'edu.hr.reward', self.grant_head_b.id),
            (self.profiles(self.head_a).read_profile, self.emp_a.id, self.grant_rector.id),
            (self.profiles(self.head_a).create_process, self.emp_a.id, 'edu.hr.reward',
             self.values('edu.hr.reward'), self.grant_head_b.id),
        ):
            with self.subTest(call=call[0].__name__):
                self.deny(*call)

    def test_selected_grant_limits_the_rights(self):
        profiles = self.profiles(self.deputy_sa)
        vice = self.grants.create({'user_id': self.deputy_sa.id, 'role': 'vice_rector'})
        # với vai Phó Hiệu trưởng được chọn, quyền sửa/nhập 6 quá trình của vai bộ môn KHÔNG áp dụng
        self.deny(profiles.create_process, self.emp_a.id, 'edu.hr.training', self.values('edu.hr.training'),
                  vice.id)
        self.deny(profiles.update_profile, self.emp_a.id, {'alias_name': 'x'}, vice.id)
        profiles.create_process(self.emp_a.id, 'edu.hr.training', self.values('edu.hr.training'),
                                self.grant_deputy_sa.id)

    def test_archived_departed_and_unplaced_employees_are_hidden(self):
        profiles = self.profiles(self.head_a)
        departed = self.env['hr.employee'].create({
            'name': 'Đã nghỉ', 'staff_code': 'F-GONE', 'is_lecturer': True, 'department_id': self.subject_a.id})
        unplaced = self.env['hr.employee'].create({
            'name': 'Chưa có đơn vị', 'staff_code': 'F-NOUNIT', 'is_lecturer': True})
        self.assertEqual(profiles.read_profile(departed.id)['id'], departed.id)
        departed.active = False
        for employee in (departed, unplaced):
            with self.subTest(employee=employee.staff_code):
                self.deny(profiles.read_profile, employee.id)
                self.deny(profiles.list_processes, employee.id, 'edu.hr.reward')
                self.deny(profiles.set_work_status, employee.id, 'on_leave', self.yesterday(), 'Lý do')
        self.assertFalse({row['id'] for row in profiles.list_profiles('F-')['rows']} & {unplaced.id, departed.id})

    def test_listing_never_mixes_other_employees_records(self):
        rows = self.profiles(self.head_a).list_processes(self.emp_a.id, 'edu.hr.reward')['rows']
        records = self.env['edu.hr.reward'].browse([row['id'] for row in rows])
        self.assertEqual(records.employee_id, self.emp_a)
        self.assertEqual(len(rows), 1)

    def test_rpc_never_returns_hidden_fields(self):
        profile = self.profiles(self.head_a).read_profile(self.emp_a.id)
        flat = repr(profile).lower()
        for secret in ('identification_id', 'tax_code', 'bank', 'private_', 'health', 'barcode'):
            self.assertNotIn(secret, flat)
        rows = self.profiles(self.head_a).list_processes(self.emp_a.id, 'edu.hr.reward')['rows']
        self.assertEqual(set(rows[0]), {
            'id', 'values', 'display', 'can_edit', 'can_delete', 'own', 'attachments', 'can_upload'})
        self.assertFalse({'employee_id', 'attachment_ids', 'create_uid'} & set(rows[0]['values']))

    def test_every_process_model_has_a_whitelist_entry(self):
        # mọi model trong danh sách kiểm thử đều hoặc được phép hoặc bị từ chối rõ ràng, không bao giờ lỗi lạ
        profiles = self.profiles(self.head_a)
        for model in ALL_PROCESS_MODELS:
            with self.subTest(model=model):
                try:
                    profiles.list_processes(self.emp_a.id, model)
                except AccessError:
                    self.assertIn(model, ('edu.hr.discipline', 'edu.hr.salary.history'))
