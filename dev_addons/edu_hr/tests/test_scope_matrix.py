"""Đợt F1: ma trận quyền theo vai (BGH, Trưởng/phó, Thư ký khoa, người thường), whitelist trường,
chặn tự sửa mình / người giữ vai, Tạm nghỉ <-> Đang công tác. Mọi lời gọi đi qua RPC của người dùng thật."""
from datetime import timedelta

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .scope_common import ALL_PROCESS_MODELS, MIN_VALUES, SCHOOL_MODELS, UNIT_MODELS, ScopeCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestScopeMatrix(ScopeCase):

    def unit_values(self, model, unit=None):
        vals = self.values(model)
        if model == 'edu.hr.appointment':
            vals['department_id'] = (unit or self.subject_a).id
        return vals

    # ---------------------------------------------------------------- Thư ký khoa
    def test_secretary_role_is_only_for_faculty_units(self):
        grant = self.make_secretary()
        self.assertEqual(grant.scope, 'unit')
        self.assertEqual(grant.effective_state, 'effective')
        institute = self.env['hr.department'].create({
            'name': 'Viện X', 'company_id': self.env.company.id,
            'unit_type_id': self.env.ref('edu_hr.unit_type_vien').id})
        for unit in (self.subject_a, self.center, institute):
            with self.subTest(unit=unit.name):
                self.deny(self.grants.create, {
                    'user_id': self.secretary_user.id, 'role': 'secretary_faculty',
                    'department_id': unit.id}, exc=ValidationError)
        self.deny(self.grants.create, {
            'user_id': self.secretary_user.id, 'role': 'secretary_faculty'}, exc=ValidationError)

    # ---------------------------------------------------------------- Vai Phân hiệu / Tạp chí / Trạm Y tế (Phụ lục I)
    def test_campus_journal_clinic_roles_are_bound_to_their_unit_type_and_cover_only_that_unit(self):
        """Vai mới chỉ gắn đúng loại đơn vị của nó, phạm vi chỉ là chính đơn vị (không kéo theo đơn vị con)."""
        Dept = self.env['hr.department']
        cases = (('campus', 'phan_hieu'), ('journal', 'tap_chi'), ('clinic', 'tram_y_te'))
        for key, unit_type in cases:
            for prefix in ('head', 'deputy'):
                role = '%s_%s' % (prefix, key)
                with self.subTest(role=role):
                    unit = Dept.create({
                        'name': 'Đơn vị %s' % role, 'company_id': self.env.company.id,
                        'unit_type_id': self.env.ref('edu_hr.unit_type_' + unit_type).id})
                    child = Dept.create({
                        'name': 'Con của %s' % role, 'parent_id': unit.id, 'company_id': self.env.company.id,
                        'unit_type_id': self.env.ref('edu_hr.unit_type_phong').id})
                    grant = self.grants.create({
                        'user_id': self.secretary_user.id, 'role': role, 'department_id': unit.id})
                    self.assertEqual(grant.scope, 'unit')
                    self.assertEqual(grant.effective_state, 'effective')
                    profiles = self.env['edu.hr.scoped.profile']
                    self.assertEqual(profiles._unit_ids(grant, self.env.company.id), {unit.id})
                    self.assertNotIn(child.id, profiles._unit_ids(grant, self.env.company.id))
                    grant.unlink()
                    # sai loại đơn vị, hoặc thiếu đơn vị: bị chặn
                    self.deny(self.grants.create, {
                        'user_id': self.secretary_user.id, 'role': role, 'department_id': self.faculty_a.id},
                        exc=ValidationError)
                    self.deny(self.grants.create, {'user_id': self.secretary_user.id, 'role': role},
                              exc=ValidationError)

    def test_role_labels_follow_appendix_one_and_keys_are_unchanged(self):
        """Nhãn vai theo tên chức danh Phụ lục I (12/12/2026); khóa vai giữ nguyên."""
        selection = dict(self.env['edu.hr.scope.grant']._fields['role'].selection)
        expected = {
            'rector': 'Hiệu trưởng', 'vice_rector': 'Phó Hiệu trưởng',
            'head_faculty': 'Trưởng khoa', 'deputy_faculty': 'Phó Trưởng khoa',
            'head_institute': 'Viện trưởng', 'deputy_institute': 'Phó Viện trưởng',
            'head_office': 'Trưởng phòng', 'deputy_office': 'Phó Trưởng phòng',
            'head_board': 'Trưởng ban', 'deputy_board': 'Phó Trưởng ban',
            'head_center': 'Giám đốc Trung tâm', 'deputy_center': 'Phó Giám đốc Trung tâm',
            'head_subject': 'Trưởng bộ môn', 'deputy_subject': 'Phó Trưởng bộ môn',
            'head_clinic': 'Trưởng trạm Y tế', 'deputy_clinic': 'Phó Trưởng trạm Y tế',
            'head_campus': 'Giám đốc Phân hiệu', 'deputy_campus': 'Phó Giám đốc Phân hiệu',
            'head_journal': 'Tổng biên tập Tạp chí khoa học',
            'deputy_journal': 'Phó Tổng biên tập Tạp chí khoa học',
            'secretary_faculty': 'Thư ký khoa',
        }
        self.assertEqual(selection, expected)

    def test_secretary_sees_faculty_and_child_subjects(self):
        self.make_secretary()
        rows = self.profiles(self.secretary_user).list_profiles('F-')['rows']
        self.assertEqual({row['id'] for row in rows}, {self.emp_a.id, self.emp_a2.id, self.emp_fac_a.id})

    def test_secretary_edits_but_cannot_delete_or_end_posts(self):
        self.make_secretary()
        profiles = self.profiles(self.secretary_user)
        profile = profiles.read_profile(self.emp_a.id)
        self.assertTrue(profile['capabilities']['edit_profile'])
        self.assertTrue(profile['capabilities']['set_leave'])
        self.assertFalse(profile['capabilities']['delete_profile'])
        self.assertFalse(profile['capabilities']['end_concurrent'])
        self.assertEqual(profile['removal_targets'], [])
        profiles.update_profile(self.emp_a.id, {'alias_name': 'Thư ký sửa'})
        self.assertEqual(self.emp_a.alias_name, 'Thư ký sửa')
        self.deny(profiles.remove_profile, self.emp_a.id, self.subject_a.id)
        self.assertTrue(self.emp_a.active)
        self.assertFalse(self.emp_a.deleted_at)

    def test_secretary_cannot_end_concurrent_post(self):
        self.make_secretary()
        position = self.env['edu.hr.position'].create({'name': 'Phụ trách F'})
        post = self.env['edu.hr.concurrent.post'].create({
            'employee_id': self.emp_a.id, 'department_id': self.faculty_a.id, 'date_from': self.today,
            'position_id': position.id, 'decision_no': 'QĐ-KN-F'})
        self.deny(self.profiles(self.secretary_user).remove_profile, self.emp_a.id, self.faculty_a.id)
        self.assertFalse(post.date_to)

    def test_secretary_work_and_process_rights_match_head(self):
        self.make_secretary()
        profiles = self.profiles(self.secretary_user)
        for model in UNIT_MODELS:
            with self.subTest(model=model):
                row = profiles.create_process(self.emp_a.id, model, self.unit_values(model))
                self.assertTrue(self.env[model].browse(row['id']).exists())
        for model in ('edu.hr.discipline', 'edu.hr.salary.history'):
            self.deny(profiles.list_processes, self.emp_a.id, model)

    # ---------------------------------------------------------------- Whitelist hồ sơ
    def test_position_title_is_not_editable_by_scoped_users(self):
        profiles = self.profiles(self.head_a)
        profile = profiles.read_profile(self.emp_a.id)
        self.assertNotIn('position_title', profile['editable_fields'])
        self.deny(profiles.update_profile, self.emp_a.id, {'position_title': 'Hiệu trưởng'})
        self.deny(profiles.create_profile, self.subject_a.id, {
            'name': 'Mới', 'staff_code': 'F-NEW', 'position_title': 'Hiệu trưởng'})
        self.assertFalse(self.emp_a.position_title)

    # ---------------------------------------------------------------- Quá trình: Trưởng/phó
    def test_head_creates_updates_and_deletes_own_records_in_six_models(self):
        profiles = self.profiles(self.head_a)
        for model in UNIT_MODELS:
            with self.subTest(model=model):
                row = profiles.create_process(self.emp_a.id, model, self.unit_values(model))
                record = self.env[model].browse(row['id'])
                self.assertEqual(record.employee_id, self.emp_a)
                self.assertEqual(record.create_uid, self.head_a)
                listed = profiles.list_processes(self.emp_a.id, model)['rows']
                self.assertIn(row['id'], [item['id'] for item in listed])
                profiles.update_process(model, row['id'], {'note': 'Đã sửa'})
                self.assertEqual(record.note, 'Đã sửa')
                self.assertTrue(profiles.delete_process(model, row['id']))
                self.assertFalse(record.exists())

    def test_head_cannot_touch_discipline_or_salary(self):
        profiles = self.profiles(self.head_a)
        discipline = self.make_record('edu.hr.discipline', self.emp_a)
        salary = self.env['edu.hr.salary.history'].create({
            'employee_id': self.emp_a.id, 'date_from': '2024-01-01', 'coefficient': 3.0})
        for model, record in (('edu.hr.discipline', discipline), ('edu.hr.salary.history', salary)):
            with self.subTest(model=model):
                self.deny(profiles.list_processes, self.emp_a.id, model)
                self.deny(profiles.create_process, self.emp_a.id, model, {'note': 'x'})
                self.deny(profiles.update_process, model, record.id, {'note': 'x'})
                self.deny(profiles.delete_process, model, record.id)
                self.assertTrue(record.exists())
        capabilities = profiles.read_profile(self.emp_a.id)['capabilities']['processes']
        self.assertEqual({item['model'] for item in capabilities}, set(UNIT_MODELS))

    def test_head_may_update_any_record_but_delete_only_own(self):
        profiles = self.profiles(self.head_a)
        foreign = self.make_record('edu.hr.reward', self.emp_a)
        profiles.update_process('edu.hr.reward', foreign.id, {'reason': 'Sửa lý do'})
        self.assertEqual(foreign.reason, 'Sửa lý do')
        self.deny(profiles.delete_process, 'edu.hr.reward', foreign.id)
        self.assertTrue(foreign.exists())
        row = profiles.list_processes(self.emp_a.id, 'edu.hr.reward')['rows'][0]
        self.assertTrue(row['can_edit'])
        self.assertFalse(row['can_delete'])

    def test_appointment_department_must_be_inside_scope(self):
        profiles = self.profiles(self.head_a)
        values = self.values('edu.hr.appointment')
        for department in (self.center, self.faculty_b, self.subject_b):
            with self.subTest(department=department.name):
                self.deny(profiles.create_process, self.emp_a.id, 'edu.hr.appointment',
                          dict(values, department_id=department.id))
        self.deny(profiles.create_process, self.emp_a.id, 'edu.hr.appointment', values)   # thiếu đơn vị
        row = profiles.create_process(
            self.emp_a.id, 'edu.hr.appointment', dict(values, department_id=self.faculty_a.id))
        self.deny(profiles.update_process, 'edu.hr.appointment', row['id'],
                  {'department_id': self.center.id})

    def test_decision_number_stays_mandatory(self):
        profiles = self.profiles(self.head_a)
        self.deny(profiles.create_process, self.emp_a.id, 'edu.hr.reward',
                  {'date': '2024-01-01', 'reward_type': 'Giấy khen'}, exc=ValidationError)
        self.assertFalse(self.env['edu.hr.reward'].search([('employee_id', '=', self.emp_a.id)]))

    # ---------------------------------------------------------------- Quá trình: Hiệu trưởng
    def test_rector_enters_decisions_but_not_other_processes(self):
        profiles = self.profiles(self.rector)
        for model in SCHOOL_MODELS:
            with self.subTest(model=model):
                row = profiles.create_process(self.emp_b.id, model, self.unit_values(model, self.center))
                record = self.env[model].browse(row['id'])
                self.assertEqual((record.employee_id, record.create_uid), (self.emp_b, self.rector))
                profiles.update_process(model, row['id'], {'note': 'BGH sửa'})
                self.assertEqual(record.note, 'BGH sửa')
                self.deny(profiles.delete_process, model, row['id'])
                self.assertTrue(record.exists())
        for model in set(ALL_PROCESS_MODELS) - set(SCHOOL_MODELS):
            with self.subTest(model=model):
                self.deny(profiles.list_processes, self.emp_b.id, model)
                self.deny(profiles.create_process, self.emp_b.id, model, self.values(model)
                          if model in MIN_VALUES else {'note': 'x'})

    def test_rector_edits_only_records_it_entered(self):
        profiles = self.profiles(self.rector)
        foreign = self.make_record('edu.hr.discipline', self.emp_a)
        self.assertIn(foreign.id, [row['id'] for row in profiles.list_processes(
            self.emp_a.id, 'edu.hr.discipline')['rows']])          # đọc được của mọi người
        self.deny(profiles.update_process, 'edu.hr.discipline', foreign.id, {'note': 'x'})
        self.assertFalse(foreign.note)

    def test_rector_cannot_edit_profiles_or_change_status(self):
        profiles = self.profiles(self.rector)
        profile = profiles.read_profile(self.emp_a.id)
        self.assertEqual(profile['editable_fields'], [])
        self.assertFalse(any(profile['capabilities'][key] for key in (
            'edit_profile', 'set_leave', 'delete_profile', 'end_concurrent')))
        self.deny(profiles.update_profile, self.emp_a.id, {'alias_name': 'x'})
        self.deny(profiles.set_work_status, self.emp_a.id, 'on_leave', self.yesterday(), 'Lý do')
        self.deny(profiles.remove_profile, self.emp_a.id, self.subject_a.id)

    # ---------------------------------------------------------------- Whitelist và kiểu dữ liệu
    def test_unknown_and_server_fields_are_rejected(self):
        profiles = self.profiles(self.head_a)
        record = self.make_record('edu.hr.reward', self.emp_a)
        for key, value in (
            ('employee_id', self.emp_b.id), ('company_id', 1), ('state', 'ended'), ('attachment_ids', []),
            ('create_uid', 1), ('id', 99999), ('staff_code', 'X'), ('x_unknown', 'y'), ('write_uid', 1),
        ):
            with self.subTest(key=key):
                self.deny(profiles.create_process, self.emp_a.id, 'edu.hr.reward',
                          dict(self.values('edu.hr.reward'), **{key: value}))
                self.deny(profiles.update_process, 'edu.hr.reward', record.id, {key: value})
        self.assertEqual(record.employee_id, self.emp_a)
        self.deny(profiles.update_process, 'edu.hr.reward', record.id, {})

    def test_legacy_year_columns_are_not_writable(self):
        profiles = self.profiles(self.head_a)
        for model, key in (('edu.hr.personal.history', 'year_from'), ('edu.hr.training', 'year_start')):
            self.deny(profiles.create_process, self.emp_a.id, model, dict(self.values(model), **{key: 2000}))

    def test_values_are_validated_by_type(self):
        profiles = self.profiles(self.head_a)
        model = 'edu.hr.reward'
        base = self.values(model)
        for bad in (
            {'date': 'không phải ngày'}, {'date': 20240101}, {'reward_type': 123},
            {'reward_type': 'x' * 1000}, {'reason': ['a']}, {'date': '2024-13-45'},
        ):
            with self.subTest(bad=bad):
                self.deny(profiles.create_process, self.emp_a.id, model, dict(base, **bad), exc=ValidationError)
        self.deny(profiles.create_process, self.emp_a.id, 'edu.hr.personal.history',
                  dict(self.values('edu.hr.personal.history'), date_approx='true'), exc=ValidationError)
        self.deny(profiles.create_process, self.emp_a.id, 'edu.hr.personal.history',
                  {'date_from': '2024-02-01', 'date_to': '2024-01-01'}, exc=ValidationError)
        self.deny(profiles.create_process, self.emp_a.id, 'edu.hr.appointment',
                  dict(self.values('edu.hr.appointment'), department_id='abc'), exc=ValidationError)
        self.deny(profiles.create_process, self.emp_a.id, 'edu.hr.appointment',
                  dict(self.values('edu.hr.appointment'), department_id=self.subject_a.id, position_id=999999),
                  exc=ValidationError)
        self.deny(profiles.create_process, self.emp_a.id, 'edu.hr.appointment',
                  dict(self.values('edu.hr.appointment'), department_id=self.subject_a.id,
                       allowance_coefficient='1.5'), exc=ValidationError)

    def test_process_model_is_a_closed_whitelist(self):
        profiles = self.profiles(self.head_a)
        for model in ('res.users', 'hr.employee', 'edu.hr.departure', 'edu.hr.transfer', 'ir.attachment',
                      'edu.hr.concurrent.post', '', None, 5, ['edu.hr.reward']):
            with self.subTest(model=model):
                self.deny(profiles.list_processes, self.emp_a.id, model)
                self.deny(profiles.create_process, self.emp_a.id, model, {'name': 'x'})
                self.deny(profiles.update_process, model, 1, {'name': 'x'})
                self.deny(profiles.delete_process, model, 1)

    def test_record_id_from_client_is_checked_against_scope(self):
        profiles = self.profiles(self.head_a)
        foreign = self.make_record('edu.hr.reward', self.emp_b)
        self.deny(profiles.update_process, 'edu.hr.reward', foreign.id, {'note': 'x'})
        self.deny(profiles.delete_process, 'edu.hr.reward', foreign.id)
        self.deny(profiles.update_process, 'edu.hr.reward', 0, {'note': 'x'})
        self.deny(profiles.update_process, 'edu.hr.reward', -1, {'note': 'x'})
        self.deny(profiles.update_process, 'edu.hr.reward', '1', {'note': 'x'}, exc=(AccessError, ValidationError))
        self.deny(profiles.update_process, 'edu.hr.reward', 987654, {'note': 'x'})
        self.assertFalse(foreign.note)

    def test_audit_log_records_every_process_change(self):
        profiles = self.profiles(self.head_a)
        row = profiles.create_process(self.emp_a.id, 'edu.hr.reward', self.values('edu.hr.reward'))
        profiles.update_process('edu.hr.reward', row['id'], {'reason': 'Lý do mới'})
        profiles.delete_process('edu.hr.reward', row['id'])
        logs = self.env['edu.hr.audit.log'].search([
            ('employee_id', '=', self.emp_a.id), ('source', '=', 'scoped_profile'),
            ('field_name', '=like', 'process.%')], order='id')
        self.assertEqual(len(logs), 3)
        self.assertEqual(set(logs.mapped('user_id')), {self.head_a})
        self.assertTrue(all(name == 'process.edu.hr.reward' for name in logs.mapped('field_name')))
        self.assertIn('Lý do mới', ' '.join(logs.mapped('new_value')))

    # ---------------------------------------------------------------- Tự sửa mình / người giữ vai
    def test_cannot_modify_own_profile_but_can_read_it(self):
        own = self.env['hr.employee'].create({
            'name': 'Trưởng khoa A', 'staff_code': 'F-OWN', 'is_lecturer': True,
            'department_id': self.subject_a.id, 'user_id': self.head_a.id})
        profiles = self.profiles(self.head_a)
        self.assertEqual(profiles.read_profile(own.id)['id'], own.id)
        self.assertFalse(profiles.read_profile(own.id)['capabilities']['edit_profile'])
        self.deny(profiles.update_profile, own.id, {'alias_name': 'Tự sửa'})
        self.deny(profiles.update_profile, own.id, {'is_staff': True})
        self.deny(profiles.remove_profile, own.id, self.subject_a.id)
        self.deny(profiles.set_work_status, own.id, 'on_leave', self.yesterday(), 'Tự nghỉ')
        self.deny(profiles.create_process, own.id, 'edu.hr.reward', self.values('edu.hr.reward'))
        record = self.make_record('edu.hr.reward', own)
        self.deny(profiles.update_process, 'edu.hr.reward', record.id, {'note': 'x'})
        self.assertEqual((own.alias_name, own.is_staff, own.active, own.work_status),
                         (False, False, True, 'active'))

    def test_rector_cannot_enter_decision_for_self(self):
        own = self.env['hr.employee'].create({
            'name': 'Hiệu trưởng', 'staff_code': 'F-RCT', 'is_lecturer': True,
            'department_id': self.center.id, 'user_id': self.rector.id})
        self.deny(self.profiles(self.rector).create_process, own.id, 'edu.hr.reward',
                  self.values('edu.hr.reward'))
        self.assertFalse(self.env['edu.hr.reward'].search([('employee_id', '=', own.id)]))

    def test_unit_managers_cannot_touch_role_holders(self):
        deputy = self.env['hr.employee'].create({
            'name': 'Phó bộ môn A1', 'staff_code': 'F-DEP', 'is_lecturer': True,
            'department_id': self.subject_a.id, 'user_id': self.deputy_sa.id})
        self.make_secretary()
        for user in (self.head_a, self.secretary_user):
            with self.subTest(user=user.login):
                profiles = self.profiles(user)
                self.assertEqual(profiles.read_profile(deputy.id)['id'], deputy.id)    # đọc thì được
                self.deny(profiles.update_profile, deputy.id, {'alias_name': 'x'})
                self.deny(profiles.remove_profile, deputy.id, self.subject_a.id)
                self.deny(profiles.set_work_status, deputy.id, 'on_leave', self.yesterday(), 'Lý do')
                self.deny(profiles.create_process, deputy.id, 'edu.hr.reward', self.values('edu.hr.reward'))
        self.assertTrue(deputy.active)
        self.assertFalse(deputy.alias_name)

    def test_unit_manager_can_edit_again_once_the_role_has_ended(self):
        deputy = self.env['hr.employee'].create({
            'name': 'Phó bộ môn A1', 'staff_code': 'F-DEP', 'is_lecturer': True,
            'department_id': self.subject_a.id, 'user_id': self.deputy_sa.id})
        profiles = self.profiles(self.head_a)
        self.deny(profiles.update_profile, deputy.id, {'alias_name': 'x'})
        self.grant_deputy_sa.write({'date_from': self.today - timedelta(days=5),
                                    'date_to': self.today - timedelta(days=1)})
        profiles.update_profile(deputy.id, {'alias_name': 'Đã hết vai'})
        self.assertEqual(deputy.alias_name, 'Đã hết vai')

    def test_rector_can_enter_decisions_for_role_holders_of_units(self):
        deputy = self.env['hr.employee'].create({
            'name': 'Phó bộ môn A1', 'staff_code': 'F-DEP', 'is_lecturer': True,
            'department_id': self.subject_a.id, 'user_id': self.deputy_sa.id})
        row = self.profiles(self.rector).create_process(
            deputy.id, 'edu.hr.appointment', self.unit_values('edu.hr.appointment'))
        self.assertEqual(self.env['edu.hr.appointment'].browse(row['id']).employee_id, deputy)
        self.deny(self.profiles(self.rector).update_profile, deputy.id, {'alias_name': 'x'})

    def test_hr_profiles_stay_protected(self):
        self.emp_a.user_id = self.manager
        profiles = self.profiles(self.head_a)
        self.deny(profiles.update_profile, self.emp_a.id, {'alias_name': 'x'})
        self.deny(profiles.create_process, self.emp_a.id, 'edu.hr.reward', self.values('edu.hr.reward'))

    # ---------------------------------------------------------------- Tạm nghỉ <-> Đang công tác
    def test_head_toggles_on_leave_with_date_and_reason(self):
        profiles = self.profiles(self.head_a)
        account = self._make_user('f_leave_acc', [self.env.ref('base.group_user').id])
        self.emp_a.user_id = account
        result = profiles.set_work_status(self.emp_a.id, 'on_leave', self.yesterday(), 'Nghỉ ốm dài ngày')
        self.assertEqual(result['work_status'], 'on_leave')
        self.assertEqual((self.emp_a.work_status, self.emp_a.work_status_date, self.emp_a.work_status_reason),
                         ('on_leave', self.today - timedelta(days=1), 'Nghỉ ốm dài ngày'))
        self.assertTrue(self.emp_a.active)
        self.assertTrue(account.active)                      # Tạm nghỉ không khóa tài khoản
        self.assertEqual(account.edu_hr_account_state, 'active')
        log = self.env['edu.hr.status.log'].search([('employee_id', '=', self.emp_a.id)], order='id desc', limit=1)
        self.assertEqual((log.status_from, log.status_to, log.user_id), ('active', 'on_leave', self.head_a))
        self.assertTrue(self.env['edu.hr.audit.log'].search_count([
            ('employee_id', '=', self.emp_a.id), ('field_name', '=', 'work_status'),
            ('user_id', '=', self.head_a.id)]))
        profiles.set_work_status(self.emp_a.id, 'active', self.today.isoformat(), 'Đi làm lại')
        self.assertEqual(self.emp_a.work_status, 'active')

    def test_work_status_input_is_validated(self):
        profiles = self.profiles(self.head_a)
        tomorrow = (self.today + timedelta(days=1)).isoformat()
        for args in (
            ('on_leave', '', 'Lý do'), ('on_leave', self.yesterday(), ''), ('on_leave', self.yesterday(), '   '),
            ('on_leave', tomorrow, 'Lý do'), ('on_leave', 'không phải ngày', 'Lý do'),
            ('on_leave', self.yesterday(), 'x' * 600), ('active', self.yesterday(), 'Đã đang công tác'),
        ):
            with self.subTest(args=args):
                self.deny(profiles.set_work_status, self.emp_a.id, *args, exc=ValidationError)
        self.assertEqual(self.emp_a.work_status, 'active')

    def test_departure_states_are_not_available_to_scoped_users(self):
        profiles = self.profiles(self.head_a)
        for status in ('resigned', 'retired', 'foo', '', None, True):
            with self.subTest(status=status):
                self.deny(profiles.set_work_status, self.emp_a.id, status, self.yesterday(), 'Lý do')
        self.assertEqual((self.emp_a.work_status, self.emp_a.active), ('active', True))

    def test_status_change_is_scoped(self):
        self.deny(self.profiles(self.head_a).set_work_status, self.emp_b.id, 'on_leave',
                  self.yesterday(), 'Lý do')
        self.deny(self.profiles(self.head_b).set_work_status, self.emp_a.id, 'on_leave',
                  self.yesterday(), 'Lý do')

    # ---------------------------------------------------------------- Mặc định từ chối
    def test_plain_user_is_denied_every_rpc(self):
        profiles = self.profiles(self.plain)
        calls = (
            (profiles.get_workspace,), (profiles.list_profiles,), (profiles.read_profile, self.emp_a.id),
            (profiles.update_profile, self.emp_a.id, {'alias_name': 'x'}),
            (profiles.create_profile, self.subject_a.id, {'name': 'x', 'staff_code': 'X'}),
            (profiles.remove_profile, self.emp_a.id, self.subject_a.id),
            (profiles.list_processes, self.emp_a.id, 'edu.hr.reward'),
            (profiles.create_process, self.emp_a.id, 'edu.hr.reward', self.values('edu.hr.reward')),
            (profiles.update_process, 'edu.hr.reward', 1, {'note': 'x'}),
            (profiles.delete_process, 'edu.hr.reward', 1),
            (profiles.set_work_status, self.emp_a.id, 'on_leave', self.yesterday(), 'Lý do'),
        )
        for call in calls:
            with self.subTest(call=call[0].__name__):
                self.deny(*call)

    def test_scoped_user_has_no_direct_orm_access(self):
        for model in ALL_PROCESS_MODELS:
            record = self.make_record(model, self.emp_a) if model in MIN_VALUES else \
                self.env[model].create({'employee_id': self.emp_a.id, 'date_from': '2024-01-01'})
            with self.subTest(model=model):
                self.deny(self.env[model].with_user(self.head_a).search, [])
                self.deny(record.with_user(self.head_a).read, ['note'])
                self.deny(record.with_user(self.head_a).write, {'note': 'x'})
                self.deny(self.env[model].with_user(self.head_a).create, {'employee_id': self.emp_a.id})
                self.deny(record.with_user(self.head_a).unlink)
        self.deny(self.env['hr.employee'].with_user(self.head_a).browse(self.emp_a.id).export_data, ['name'],
                  exc=UserError)
        self.deny(self.emp_a.with_user(self.head_a).read, ['staff_code'])
        self.deny(self.emp_a.with_user(self.head_a).write, {'alias_name': 'x'})

    def test_rpc_rejects_malformed_arguments(self):
        profiles = self.profiles(self.head_a)
        for bad in (None, '1', 1.5, True, -3, 0, [1], {'id': 1}):
            with self.subTest(employee_id=bad):
                self.deny(profiles.list_processes, bad, 'edu.hr.reward', exc=(AccessError, ValidationError))
                self.deny(profiles.set_work_status, bad, 'on_leave', self.yesterday(), 'Lý do',
                          exc=(AccessError, ValidationError))
        self.deny(profiles.create_process, self.emp_a.id, 'edu.hr.reward', None, exc=(AccessError, ValidationError))
        self.deny(profiles.create_process, self.emp_a.id, 'edu.hr.reward', [], exc=(AccessError, ValidationError))
        self.deny(profiles.list_processes, self.emp_a.id, 'edu.hr.reward', 'abc', exc=(AccessError, ValidationError))

    # ---------------------------------------------------------------- Danh sách lựa chọn cho form quá trình
    def test_process_options_follow_the_scope(self):
        position = self.env['edu.hr.position'].create({'name': 'Chức vụ chọn F'})
        options = self.profiles(self.head_a).get_process_options()
        self.assertEqual({item['id'] for item in options['departments']},
                         {self.faculty_a.id, self.subject_a.id, self.subject_a2.id})
        self.assertIn(position.id, {item['id'] for item in options['positions']})
        self.assertEqual(set(options['departments'][0]), {'id', 'name'})
        rector_ids = {item['id'] for item in self.profiles(self.rector).get_process_options()['departments']}
        self.assertTrue({self.faculty_a.id, self.faculty_b.id, self.center.id} <= rector_ids)
        self.deny(self.profiles(self.plain).get_process_options)
        self.deny(self.profiles(self.head_a).get_process_options, self.grant_head_b.id)
