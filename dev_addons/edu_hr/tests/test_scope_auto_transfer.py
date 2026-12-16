"""Đợt I4: quyền truy cập hồ sơ theo phạm vi (`edu.hr.scope.grant`) TỰ ĐỘNG theo điều chuyển.

Quyết định của chủ dự án (08/12/2026):
- Quyết định "Lên chức vụ" được ÁP DỤNG (đến ngày hiệu lực) mà chức vụ đến có `permission_hint` thì tự cấp vai tương ứng
  tại đơn vị đến, hiệu lực từ ngày hiệu lực. Hint "khác" không cấp gì. Ban Giám hiệu: tên chức vụ chuẩn hóa đúng
  "Hiệu trưởng" -> `rector`, còn lại `vice_rector`; mỗi lần cấp tạo thêm một việc cần làm cho từng Admin kiêm Phụ trách.
- Điều chuyển đổi đơn vị kết thúc (không xóa) dòng quyền theo đơn vị mà đơn vị đến KHÁC đơn vị được cấp (so đúng đơn vị,
  không so theo phạm vi gồm bộ môn con): `date_to = ngày hiệu lực - 1`. Quyền toàn trường không bị điều chuyển đơn vị kết thúc.
- "Mỗi người một vai tự động hiện hành": cấp vai tự động mới thì kết thúc các dòng tự động cũ; dòng cấp tay giữ nguyên, chỉ báo.
- Quyết định điều chỉnh kết thúc mọi dòng tự cấp của quyết định cũ; nút "Đánh dấu bị thay thế" gọi cùng hàm.
- Không đủ điều kiện (không có tài khoản, tài khoản có quyền rộng, đơn vị không có vai phù hợp, lỗi bất ngờ): KHÔNG chặn việc áp
  dụng; có nhật ký và đúng một việc cần làm cho mỗi Admin kiêm Phụ trách. Kiêm nhiệm không tự cấp quyền.
- Nghỉ việc/hưu được áp dụng: lưu trữ mọi dòng quyền của tài khoản; lỗi bước này không làm hỏng việc khóa tài khoản.
"""
from unittest.mock import patch

from freezegun import freeze_time

from odoo.tests import tagged

from ..models.process import system_operation
from .common import EduHrCase, sd, st

NOW = st('2026-12-10 03:00:00')        # 10:00 ngày 10/12/2026 giờ Bangkok
D10, D09, D13 = sd(2026, 12, 10), sd(2026, 12, 9), sd(2026, 12, 13)
MARK = 'scope.grant.auto:'
AUTO_LOGGER = 'odoo.addons.edu_hr.models.scope_auto'


class ScopeAutoCase(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        company = env.company.id

        def unit(name, kind, parent=None):
            return env['hr.department'].create({
                'name': name, 'company_id': company, 'unit_type_id': env.ref('edu_hr.unit_type_' + kind).id,
                'parent_id': parent.id if parent else False})

        cls.faculty = unit('Khoa I4', 'khoa')
        cls.subject = unit('Bộ môn I4 con', 'bo_mon', cls.faculty)
        cls.faculty2 = unit('Khoa I4 hai', 'khoa')
        cls.center = unit('Trung tâm I4', 'trung_tam')
        cls.school = unit('Trường I4', 'truong')                    # loại ngoài sáu loại có vai
        cls.hint = {key: env['edu.hr.position'].create({'name': 'CV %s' % key, 'permission_hint': key})
                    for key in ('truong_don_vi', 'pho_don_vi', 'thu_ky', 'khac')}
        cls.pos_rector = env.ref('edu_hr.position_hieu_truong')       # dữ liệu nền (từ 11/12/2026)
        cls.pos_vice = env.ref('edu_hr.position_pho_hieu_truong')
        cls.Transfer = env['edu.hr.transfer']
        cls.Grant = env['edu.hr.scope.grant']
        cls.admin = env.ref('base.user_admin')
        cls.admin2 = cls._make_user('i4_admin_two', [
            env.ref('edu_hr.group_edu_hr_manager').id, env.ref('base.group_system').id])
        cls.admins = env['res.users'].search([]).filtered(lambda user: user._edu_is_hr_admin())
        cls.counter = 0

    @classmethod
    def _person(cls, unit=None, with_user=True, **extra):
        cls.counter += 1
        code = 'I4-%d' % cls.counter
        user = cls._make_user('i4_user_%d' % cls.counter, [cls.env.ref('base.group_user').id]) if with_user else False
        return cls.env['hr.employee'].create({
            'name': 'Nhân sự %s' % code, 'staff_code': code, 'is_lecturer': True,
            'department_id': (unit or cls.faculty).id, 'user_id': user.id if user else False,
            **extra})

    # ---- tiện ích ----
    def _decision(self, employee, day=D10, apply=True, **extra):
        self.counter += 1
        rec = self.Transfer.with_user(self.manager).create({
            'employee_id': employee.id, 'effective_date': day, 'decision_no': 'QĐ-I4-%d' % self.counter, **extra})
        rec.with_user(self.manager).action_confirm()
        if apply:
            self.Transfer._cron_apply_due_transfers()
        return rec

    def _promote(self, employee, hint_or_position, unit=None, **extra):
        position = hint_or_position if hasattr(hint_or_position, '_name') else self.hint[hint_or_position]
        return self._decision(employee, transfer_type='position', position_to_id=position.id,
                              department_to=unit.id if unit else False, **extra)

    def _move(self, employee, unit, **extra):
        return self._decision(employee, department_to=unit.id, **extra)

    def _grants(self, employee, active=None):
        domain = [('user_id', '=', employee.user_id.id)]
        if active is not None:
            domain.append(('active', '=', active))
        return self.Grant.with_context(active_test=False).search(domain, order='id')

    def _activities(self, employee):
        return self.env['mail.activity'].sudo().search([
            ('res_model', '=', 'hr.employee'), ('res_id', '=', employee.id)])

    def _auto_rows(self, employee, transfer=None):
        return self.env['edu.hr.audit.log'].sudo().search([
            ('employee_id', '=', employee.id), ('source', '=', 'transfer'),
            ('field_name', '=like', MARK + (('%d:' % transfer.id) if transfer else '') + '%')])

    def _notes(self, employee, text):
        return self.env['mail.message'].sudo().search([
            ('model', '=', 'hr.employee'), ('res_id', '=', employee.id), ('body', 'ilike', text)])

    def assertOneActivityPerAdmin(self, employee, count=1):
        activities = self._activities(employee)
        self.assertEqual(len(activities), count * len(self.admins), activities.mapped('summary'))
        self.assertEqual(set(activities.user_id), set(self.admins))


@tagged('post_install', '-at_install', 'edu_hr')
class TestScopeAutoGrant(ScopeAutoCase):
    """Tự cấp khi quyết định "Lên chức vụ" được áp dụng."""

    def test_fixture_has_two_hr_admins(self):
        self.assertGreaterEqual(len(self.admins), 2)
        self.assertIn(self.admin, self.admins)
        self.assertIn(self.admin2, self.admins)

    @freeze_time(NOW)
    def test_head_deputy_and_secretary_get_the_matching_role_at_the_unit_from_the_effective_date(self):
        cases = (('truong_don_vi', self.faculty, 'head_faculty'), ('pho_don_vi', self.faculty, 'deputy_faculty'),
                 ('thu_ky', self.faculty, 'secretary_faculty'), ('truong_don_vi', self.subject, 'head_subject'),
                 ('pho_don_vi', self.center, 'deputy_center'))
        for hint, unit, role in cases:
            with self.subTest(hint=hint, unit=unit.name):
                employee = self._person(self.center if unit == self.faculty else self.faculty)
                rec = self._promote(employee, hint, unit)
                self.assertEqual(rec.state, 'applied')
                grant = self._grants(employee)
                self.assertEqual((len(grant), grant.role, grant.department_id, grant.date_from, grant.date_to, grant.active),
                                 (1, role, unit, D10, False, True))
                self.assertEqual(grant.company_id, rec.company_id)
                self.assertTrue(employee.user_id.has_group('edu_hr.group_edu_hr_scoped_user'))
                self.assertEqual(len(self._auto_rows(employee, rec)), 1)       # dấu nguồn: quyết định -> dòng quyền
                self.assertTrue(self._notes(employee, 'tự cấp'))                # dấu hiệu Admin nhìn thấy
                self.assertFalse(self._activities(employee))                    # không có việc cần làm khi cấp bình thường

    @freeze_time(NOW)
    def test_campus_journal_and_clinic_get_their_own_head_and_deputy_roles_for_the_unit_only(self):
        """Phụ lục I (12/12/2026): Phân hiệu, Tạp chí, Trạm Y tế có vai Trưởng/Phó riêng; phạm vi chỉ là đơn vị đó."""
        Dept = self.env['hr.department']
        for kind, head, deputy in (('phan_hieu', 'head_campus', 'deputy_campus'),
                                   ('tap_chi', 'head_journal', 'deputy_journal'),
                                   ('tram_y_te', 'head_clinic', 'deputy_clinic')):
            unit = Dept.create({'name': 'Đơn vị %s I4' % kind, 'company_id': self.env.company.id,
                                'unit_type_id': self.env.ref('edu_hr.unit_type_' + kind).id})
            child = Dept.create({'name': 'Con %s I4' % kind, 'parent_id': unit.id, 'company_id': self.env.company.id,
                                 'unit_type_id': self.env.ref('edu_hr.unit_type_phong').id})
            for hint, role in (('truong_don_vi', head), ('pho_don_vi', deputy)):
                with self.subTest(unit=kind, hint=hint):
                    employee = self._person(self.center)
                    rec = self._promote(employee, hint, unit)
                    self.assertEqual(rec.state, 'applied')
                    grant = self._grants(employee)
                    self.assertEqual((len(grant), grant.role, grant.department_id, grant.date_from, grant.scope),
                                     (1, role, unit, D10, 'unit'))
                    self.assertEqual(self.env['edu.hr.scoped.profile']._unit_ids(grant, grant.company_id.id), {unit.id})
                    self.assertNotIn(child.id, self.env['edu.hr.scoped.profile']._unit_ids(grant, grant.company_id.id))
            # Thư ký khoa chỉ ở Khoa: không cấp ở loại đơn vị mới
            employee = self._person(self.center)
            self._promote(employee, 'thu_ky', unit)
            self.assertFalse(self._grants(employee))

    @freeze_time(NOW)
    def test_other_hint_grants_nothing(self):
        employee = self._person()
        rec = self._promote(employee, 'khac', self.faculty)
        self.assertEqual(rec.state, 'applied')
        self.assertFalse(self._grants(employee))
        self.assertFalse(self._activities(employee))
        self.assertFalse(self._auto_rows(employee))

    @freeze_time(NOW)
    def test_board_of_rectors_position_grants_school_scope_and_one_activity_for_each_admin(self):
        for position, role in ((self.pos_rector, 'rector'), (self.pos_vice, 'vice_rector')):
            with self.subTest(position=position.name):
                employee = self._person()
                rec = self._promote(employee, position)
                self.assertEqual(rec.state, 'applied')
                grant = self._grants(employee)
                self.assertEqual((len(grant), grant.role, grant.scope, grant.department_id.id, grant.date_from),
                                 (1, role, 'school', False, D10))
                self.assertOneActivityPerAdmin(employee)
                summary = self._activities(employee)[:1].summary
                self.assertIn('Ban Giám hiệu', summary)
                self.assertIn(rec.decision_no, summary)

    @freeze_time(NOW)
    def test_rector_role_needs_the_exact_normalised_name(self):
        # Danh mục không cho hai tên chỉ khác hoa/thường hay khoảng trắng, nên chỉ kiểm tên khác hẳn.
        deputy_like = self.env['edu.hr.position'].create({'name': 'Hiệu trưởng thường trực', 'permission_hint': 'ban_giam_hieu'})
        for position, role in ((self.pos_rector, 'rector'), (deputy_like, 'vice_rector')):
            employee = self._person()
            self._promote(employee, position)
            self.assertEqual(self._grants(employee).role, role, position.name)

    @freeze_time(NOW)
    def test_future_dated_promotion_grants_nothing_until_its_effective_date(self):
        employee = self._person()
        rec = self._promote(employee, 'truong_don_vi', self.faculty, day=D13)
        self.assertEqual(rec.state, 'confirmed')
        self.assertFalse(self._grants(employee))
        with freeze_time(st('2026-12-12 03:00:00')):
            self.Transfer._cron_apply_due_transfers()
            self.assertFalse(self._grants(employee))
        with freeze_time(st('2026-12-13 03:00:00')):
            self.Transfer._cron_apply_due_transfers()
            grant = self._grants(employee)
            self.assertEqual((grant.role, grant.date_from), ('head_faculty', D13))

    @freeze_time(NOW)
    def test_overdue_promotion_is_granted_from_its_effective_date_not_from_today(self):
        employee = self._person()
        self._promote(employee, 'pho_don_vi', self.faculty, day=sd(2026, 12, 1))
        self.assertEqual(self._grants(employee).date_from, sd(2026, 12, 1))

    @freeze_time(NOW)
    def test_cancelled_confirmed_promotion_never_grants(self):
        employee = self._person()
        rec = self._promote(employee, 'truong_don_vi', self.faculty, day=D13)
        rec.with_user(self.manager).action_cancel()
        with freeze_time(st('2026-12-14 03:00:00')):
            self.Transfer._cron_apply_due_transfers()
        self.assertFalse(self._grants(employee))

    @freeze_time(NOW)
    def test_concurrent_post_does_not_grant_scope_rights(self):
        employee = self._person()
        # P4b (Đợt 2.21): kiêm nhiệm MỚI không nhận chức vụ quản lý; dữ liệu cũ (ghi bằng thao tác hệ thống như migration) có thể
        # còn, và kiêm nhiệm vẫn không bao giờ tự cấp quyền theo phạm vi, kể cả khi chức vụ có gợi ý Trưởng đơn vị.
        with system_operation(self.env):
            self.env['edu.hr.concurrent.post'].create({
                'employee_id': employee.id, 'department_id': self.faculty2.id, 'date_from': D10,
                'position_id': self.hint['truong_don_vi'].id, 'decision_no': 'QĐ-KN-I4'})
        self.assertFalse(self._grants(employee))
        post = self.env['edu.hr.concurrent.post'].with_user(self.manager).create({         # chức vụ mới (không quản lý): cũng không cấp
            'employee_id': employee.id, 'department_id': self.center.id, 'date_from': D10,
            'position_id': self.env.ref('edu_hr.position_chuyen_vien').id, 'decision_no': 'QĐ-KN-I4-2'})
        self.assertTrue(post.exists())
        self.assertFalse(self._grants(employee))

    @freeze_time(NOW)
    def test_pure_unit_transfer_never_grants_a_new_role(self):
        employee = self._person()
        self._move(employee, self.faculty2)
        self.assertFalse(self._grants(employee))

    # ---------------------------------------------------------------- không đủ điều kiện
    @freeze_time(NOW)
    def test_employee_without_account_is_not_granted_but_the_transfer_still_applies(self):
        employee = self._person(with_user=False)
        rec = self._promote(employee, 'truong_don_vi', self.faculty)
        self.assertEqual(rec.state, 'applied')
        self.assertEqual(employee.sudo().position_id, self.hint['truong_don_vi'])
        self.assertFalse(self.Grant.with_context(active_test=False).search([('department_id', '=', self.faculty.id)]))
        self.assertOneActivityPerAdmin(employee)
        rows = self.env['edu.hr.audit.log'].sudo().search([
            ('employee_id', '=', employee.id), ('source', '=', 'transfer'), ('field_name', '=like', 'scope.grant.skip:%')])
        self.assertEqual(len(rows), 1)
        self.assertNotIn('@', rows.new_value)

    @freeze_time(NOW)
    def test_account_with_wide_hr_rights_is_not_granted_and_gets_one_activity_per_admin(self):
        employee = self._person()
        employee.user_id.group_ids = [(4, self.env.ref('hr.group_hr_user').id)]
        rec = self._promote(employee, 'pho_don_vi', self.faculty)
        self.assertEqual(rec.state, 'applied')
        self.assertFalse(self._grants(employee))
        self.assertOneActivityPerAdmin(employee)

    @freeze_time(NOW)
    def test_secretary_in_a_subject_or_unit_outside_the_six_types_is_not_eligible(self):
        for hint, unit in (('thu_ky', self.subject), ('truong_don_vi', self.school), ('pho_don_vi', self.school)):
            with self.subTest(hint=hint, unit=unit.name):
                employee = self._person(self.center)
                rec = self._promote(employee, hint, unit)
                self.assertEqual(rec.state, 'applied')
                self.assertFalse(self._grants(employee))
                self.assertOneActivityPerAdmin(employee)
                self.assertEqual(len(self._auto_rows(employee)), 0)

    @freeze_time(NOW)
    def test_unexpected_error_in_the_granting_step_does_not_block_the_transfer(self):
        employee = self._person()
        assignments = type(self.env['edu.hr.role.assignment'])         # B1: vai tự cấp đi qua Vai trò nhân sự
        with patch.object(assignments, '_edu_sync_grant', side_effect=ValueError('Bí mật 0760')), \
                self.assertLogs(AUTO_LOGGER, level='ERROR') as logs:
            rec = self._promote(employee, 'truong_don_vi', self.faculty)
        self.assertEqual(rec.state, 'applied')
        self.assertFalse(self._grants(employee))
        self.assertOneActivityPerAdmin(employee)
        self.assertNotIn('Bí mật 0760', '\n'.join(logs.output))          # log chỉ có tên lớp ngoại lệ
        self.assertEqual(self.env['edu.hr.transfer'].browse(rec.id).sudo().apply_error, False)

    @freeze_time(NOW)
    def test_no_hr_admin_means_audit_note_and_warning_log_only(self):
        employee = self._person(with_user=False)
        type_users = type(self.env['res.users'])
        with patch.object(type_users, '_edu_is_hr_admin', lambda self: False), \
                self.assertLogs(AUTO_LOGGER, level='WARNING'):
            rec = self._promote(employee, 'truong_don_vi', self.faculty)
        self.assertEqual(rec.state, 'applied')
        self.assertFalse(self._activities(employee))
        self.assertTrue(self.env['edu.hr.audit.log'].sudo().search([
            ('employee_id', '=', employee.id), ('field_name', '=like', 'scope.grant.skip:%')]))
        self.assertTrue(self._notes(employee, 'không'))

    # ---------------------------------------------------------------- không tạo trùng
    @freeze_time(NOW)
    def test_rerunning_the_cron_or_the_hook_never_duplicates_grants_activities_or_marks(self):
        ok, no_account = self._person(), self._person(with_user=False)
        rec_ok = self._promote(ok, 'truong_don_vi', self.faculty)
        rec_no = self._promote(no_account, 'truong_don_vi', self.faculty)
        auto = self.env['edu.hr.scope.auto']
        for _ in range(2):
            self.Transfer._cron_apply_due_transfers()
            auto._on_transfer_applied(rec_ok)
            auto._on_transfer_applied(rec_no)
        self.assertEqual(len(self._grants(ok)), 1)
        self.assertEqual(len(self._auto_rows(ok)), 1)
        self.assertOneActivityPerAdmin(no_account)

    @freeze_time(NOW)
    def test_existing_equivalent_grant_is_reused_not_duplicated(self):
        employee = self._person()
        manual = self.Grant.create({'user_id': employee.user_id.id, 'role': 'head_faculty',
                                    'department_id': self.faculty.id, 'date_from': sd(2026, 11, 1)})
        self._promote(employee, 'truong_don_vi', self.faculty)
        self.assertEqual(self._grants(employee), manual)
        self.assertFalse(self._activities(employee))


@tagged('post_install', '-at_install', 'edu_hr')
class TestScopeAutoEnd(ScopeAutoCase):
    """Tự kết thúc khi điều chuyển đơn vị; mỗi người một vai tự động hiện hành."""

    def _manual_head(self, employee, unit=None, role='head_faculty', **extra):
        return self.Grant.create({'user_id': employee.user_id.id, 'role': role,
                                  'department_id': (unit or self.faculty).id, 'date_from': sd(2026, 11, 1), **extra})

    @freeze_time(NOW)
    def test_moving_to_a_different_unit_ends_the_old_grant_the_day_before(self):
        for destination in (self.faculty2, self.center):
            with self.subTest(destination=destination.name):
                employee = self._person(self.faculty)
                grant = self._manual_head(employee)
                self._move(employee, destination)
                self.assertEqual((grant.date_to, grant.active), (D09, True))
                self.assertEqual(grant.effective_state, 'expired')
                self.assertEqual(len(self._grants(employee)), 1)            # không xóa, không tạo thêm
                self.assertTrue(self._notes(employee, 'kết thúc'))

    @freeze_time(NOW)
    def test_head_of_a_faculty_moving_down_to_its_own_subject_loses_the_faculty_role(self):
        employee = self._person(self.faculty)
        grant = self._manual_head(employee)
        self._move(employee, self.subject)
        self.assertEqual(grant.date_to, D09)

    @freeze_time(NOW)
    def test_moving_into_the_granted_unit_itself_keeps_the_grant(self):
        employee = self._person(self.subject)
        grant = self._manual_head(employee)
        self._move(employee, self.faculty)
        self.assertEqual((grant.date_to, grant.active), (False, True))

    @freeze_time(NOW)
    def test_position_promotion_in_the_same_unit_does_not_end_grants_elsewhere(self):
        employee = self._person(self.faculty)
        elsewhere = self._manual_head(employee, self.center, 'head_center')
        self._promote(employee, 'khac')                                    # đơn vị đến để trống: không đổi đơn vị
        self.assertEqual(elsewhere.date_to, False)

    @freeze_time(NOW)
    def test_future_dated_move_ends_the_grant_only_on_its_effective_date(self):
        employee = self._person(self.faculty)
        grant = self._manual_head(employee)
        self._move(employee, self.faculty2, day=D13)
        self.assertEqual(grant.date_to, False)
        with freeze_time(st('2026-12-13 03:00:00')):
            self.Transfer._cron_apply_due_transfers()
            self.assertEqual(grant.date_to, sd(2026, 12, 12))

    @freeze_time(NOW)
    def test_grant_starting_on_or_after_the_effective_date_is_archived_instead(self):
        employee = self._person(self.faculty)
        grant = self._manual_head(employee, date_from=D10)
        self._move(employee, self.faculty2)
        self.assertFalse(grant.active)
        self.assertEqual(grant.effective_state, 'archived')

    @freeze_time(NOW)
    def test_ending_works_even_when_the_account_became_ineligible(self):
        employee = self._person(self.faculty)
        grant = self._manual_head(employee)
        employee.user_id.group_ids = [(4, self.env.ref('hr.group_hr_user').id)]      # quyền bị tạm treo
        rec = self._move(employee, self.faculty2)
        self.assertEqual(rec.state, 'applied')
        self.assertFalse(grant.active)                                       # đóng bằng lưu trữ, không lỗi ràng buộc
        self.assertEqual(grant.date_to, D09)

    @freeze_time(NOW)
    def test_school_scope_grant_survives_a_unit_transfer(self):
        employee = self._person(self.faculty)
        self._promote(employee, self.pos_rector)
        grant = self._grants(employee)
        self._move(employee, self.center, day=sd(2026, 12, 11))
        with freeze_time(st('2026-12-11 03:00:00')):
            self.Transfer._cron_apply_due_transfers()
        self.assertEqual((grant.date_to, grant.active), (False, True))

    @freeze_time(NOW)
    def test_deputy_promoted_to_head_in_the_same_unit_ends_only_the_old_auto_grant(self):
        employee = self._person(self.faculty)
        first = self._promote(employee, 'pho_don_vi', self.faculty, day=sd(2026, 12, 1))
        old_auto = self._grants(employee)
        self.assertEqual(old_auto.role, 'deputy_faculty')
        manual = self._manual_head(employee, role='secretary_faculty')       # dòng cấp tay cùng đơn vị
        second = self._promote(employee, 'truong_don_vi', self.faculty)
        self.assertEqual(first.state, second.state)
        self.assertEqual((old_auto.date_to, old_auto.active), (D09, True))
        self.assertEqual((manual.date_to, manual.active), (False, True))     # giữ nguyên
        new = self._grants(employee).filtered(lambda grant: grant.role == 'head_faculty')
        self.assertEqual((len(new), new.date_from), (1, D10))
        self.assertTrue(self._notes(employee, 'cấp tay'))                    # chỉ báo, không đụng

    @freeze_time(NOW)
    def test_new_automatic_role_replaces_the_school_role_too(self):
        employee = self._person(self.faculty)
        self._promote(employee, self.pos_vice, day=sd(2026, 12, 1))
        school = self._grants(employee)
        self._promote(employee, 'truong_don_vi', self.faculty)
        self.assertEqual(school.date_to, D09)
        self.assertEqual(len(self._grants(employee, active=True).filtered(lambda grant: not grant.date_to)), 1)

    @freeze_time(NOW)
    def test_a_role_that_is_not_granted_does_not_end_the_current_automatic_role(self):
        employee = self._person(self.faculty)
        self._promote(employee, 'truong_don_vi', self.faculty, day=sd(2026, 12, 1))
        grant = self._grants(employee)
        self._promote(employee, 'khac', self.faculty)
        self.assertEqual((grant.date_to, grant.active), (False, True))


@tagged('post_install', '-at_install', 'edu_hr')
class TestScopeAutoAdjustment(ScopeAutoCase):
    """Quyết định điều chỉnh / đánh dấu bị thay thế kết thúc quyền do quyết định cũ tự cấp."""

    @freeze_time(NOW)
    def test_adjusting_decision_ends_the_grants_the_original_created_then_applies_its_own_rule(self):
        employee = self._person(self.faculty)
        original = self._promote(employee, 'truong_don_vi', self.faculty, day=sd(2026, 12, 1))
        grant = self._grants(employee)
        self.assertEqual(grant.role, 'head_faculty')
        action = original.with_user(self.manager).action_revert()
        context = action['context']
        adjust = self._decision(
            employee, transfer_type='position', position_to_id=self.hint['pho_don_vi'].id,
            department_to=self.faculty.id, reverts_id=context['default_reverts_id'])
        self.assertEqual((adjust.state, original.state), ('applied', 'superseded'))
        self.assertEqual((grant.date_to, grant.active), (D09, True))
        current = self._grants(employee).filtered(lambda item: not item.date_to)
        self.assertEqual(current.role, 'deputy_faculty')                     # quy tắc của quyết định mới
        self.assertEqual(len(self._grants(employee)), 2)                     # không nhân đôi, không xóa

    @freeze_time(NOW)
    def test_adjusting_decision_with_no_role_leaves_no_wrong_grant(self):
        employee = self._person(self.faculty)
        original = self._promote(employee, 'truong_don_vi', self.faculty, day=sd(2026, 12, 1))
        grant = self._grants(employee)
        context = original.with_user(self.manager).action_revert()['context']
        self._decision(employee, transfer_type='position', position_to_id=self.hint['khac'].id,
                       reverts_id=context['default_reverts_id'])
        self.assertEqual(grant.date_to, D09)
        self.assertFalse(self._grants(employee).filtered(lambda item: not item.date_to))

    @freeze_time(NOW)
    def test_manual_supersede_button_ends_the_grants_through_the_same_function(self):
        employee = self._person(self.faculty)
        original = self._promote(employee, 'truong_don_vi', self.faculty, day=sd(2026, 12, 1))
        grant = self._grants(employee)
        manual = self.Grant.create({'user_id': employee.user_id.id, 'role': 'secretary_faculty',
                                    'department_id': self.faculty.id, 'date_from': sd(2026, 11, 1)})
        original.with_user(self.manager).action_supersede()
        self.assertEqual(original.state, 'superseded')
        self.assertEqual((grant.date_to, grant.active), (D09, True))
        self.assertEqual(manual.date_to, False)
        original.with_user(self.manager).action_supersede()                  # lặp: không đổi
        self.assertEqual(grant.date_to, D09)

    @freeze_time(NOW)
    def test_superseded_original_with_no_auto_grants_changes_nothing(self):
        employee = self._person(self.faculty)
        manual = self.Grant.create({'user_id': employee.user_id.id, 'role': 'head_faculty',
                                    'department_id': self.faculty.id, 'date_from': sd(2026, 11, 1)})
        original = self._promote(employee, 'khac', self.faculty)
        original.with_user(self.manager).action_supersede()
        self.assertEqual((manual.date_to, manual.active), (False, True))


@tagged('post_install', '-at_install', 'edu_hr')
class TestScopeAutoNotices(ScopeAutoCase):
    """Dòng thông báo trên form điều chuyển nói đúng việc sắp xảy ra (chỉ Python, không cần `-u`)."""

    def _draft(self, employee, **extra):
        return self.Transfer.with_user(self.manager).create({
            'employee_id': employee.id, 'effective_date': D13, 'decision_no': 'QĐ-I4-N', **extra})

    def test_notice_says_the_role_unit_and_date_that_will_be_granted(self):
        employee = self._person(self.center)
        rec = self._draft(employee, transfer_type='position', department_to=self.faculty.id,
                          position_to_id=self.hint['truong_don_vi'].id)
        notice = rec.permission_notice
        self.assertIn('tự cấp', notice)
        self.assertIn('Trưởng khoa', notice)
        self.assertIn(self.faculty.name, notice)
        self.assertIn('13/12/2026', notice)
        self.assertNotIn('KHÔNG tự cấp', notice)
        self.assertFalse(self._grants(employee))                      # xem trước không cấp gì

    def test_notice_for_the_board_of_rectors_mentions_the_review_activity(self):
        rec = self._draft(self._person(), transfer_type='position', position_to_id=self.pos_vice.id)
        self.assertIn('Phó Hiệu trưởng', rec.permission_notice)
        self.assertIn('toàn trường', rec.permission_notice)
        self.assertIn('việc cần làm', rec.permission_notice)

    def test_notice_when_the_unit_has_no_matching_role_says_nothing_will_be_granted(self):
        rec = self._draft(self._person(self.center), transfer_type='position', department_to=self.school.id,
                          position_to_id=self.hint['truong_don_vi'].id)
        self.assertIn('không tự cấp được', rec.permission_notice)
        self.assertIn('việc cần làm', rec.permission_notice)

    def test_no_notice_for_the_other_hint_or_for_a_unit_transfer(self):
        self.assertFalse(self._draft(self._person(), transfer_type='position',
                                     position_to_id=self.hint['khac'].id).permission_notice)
        self.assertFalse(self._draft(self._person(), department_to=self.faculty2.id).permission_notice)

    def test_scope_warning_says_the_grant_will_be_ended_automatically(self):
        employee = self._person(self.faculty)
        self.Grant.create({'user_id': employee.user_id.id, 'role': 'head_faculty',
                           'department_id': self.faculty.id, 'date_from': sd(2026, 11, 1)})
        for destination in (self.faculty2, self.subject):                  # kể cả bộ môn con của chính khoa
            rec = self._draft(employee, department_to=destination.id)
            warning = rec.scope_warning
            self.assertTrue(warning, destination.name)
            self.assertIn('tự kết thúc', warning)
            self.assertIn('Trưởng khoa', warning)
            self.assertIn(self.faculty.name, warning)
            self.assertIn('12/12/2026', warning)                          # đến hết ngày hiệu lực - 1
            self.assertNotIn('KHÔNG tự kết thúc', warning)
            rec.unlink()

    def test_scope_warning_is_empty_when_nothing_will_be_ended(self):
        employee = self._person(self.subject)
        self.Grant.create({'user_id': employee.user_id.id, 'role': 'head_faculty',
                           'department_id': self.faculty.id, 'date_from': sd(2026, 11, 1)})
        self.assertFalse(self._draft(employee, department_to=self.faculty.id).scope_warning)   # vào đúng đơn vị được cấp
        school = self._person(self.faculty)
        self.Grant.create({'user_id': school.user_id.id, 'role': 'rector', 'date_from': sd(2026, 11, 1)})
        self.assertFalse(self._draft(school, department_to=self.center.id).scope_warning)       # toàn trường không bị ảnh hưởng

    def test_unit_warning_on_a_grant_names_the_transfer_rule(self):
        employee = self._person(self.faculty)
        grant = self.Grant.create({'user_id': employee.user_id.id, 'role': 'head_faculty',
                                   'department_id': self.faculty.id, 'date_from': sd(2026, 11, 1)})
        employee.create_version({'date_version': self.Grant._scope_today(), 'department_id': self.center.id}).write({
            'department_id': self.center.id})                               # ghi thẳng vào hồ sơ, không qua điều chuyển
        grant.invalidate_recordset()
        warning = grant.unit_warning
        self.assertTrue(warning)
        self.assertIn('điều chuyển', warning)
        self.assertNotIn('KHÔNG tự kết thúc', warning)
