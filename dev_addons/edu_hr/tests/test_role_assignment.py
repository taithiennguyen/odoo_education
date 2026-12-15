"""Giai đoạn B1: Vai trò nhân sự (`edu.hr.role.assignment`) là NGUỒN DUY NHẤT của vai quản lý, biên dịch ra `edu.hr.scope.grant`.

Quyết định của chủ dự án (15/12/2026): chỉ Admin kiêm Phụ trách ghi được (ORM và RPC); tick có hiệu lực ngay; chưa có tài khoản
thì quyền sinh khi có tài khoản; tài khoản quản trị/HR rộng thì "tạm treo"; chức vụ một người chỉ một người giữ, đổi người bằng
"Thay thế" trong một transaction; kết thúc vai bắt buộc ngày + số quyết định miễn nhiệm, không xóa lịch sử; dòng Bổ nhiệm sinh từ
vai là chỉ đọc; dòng Bổ nhiệm nhập tay KHÔNG BAO GIỜ đổi quyền; `hr.employee.position_id` chỉ ghi từ vai/điều chuyển (P3).
"""
from datetime import timedelta

from freezegun import freeze_time

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import sd, st
from .test_scope_auto_transfer import NOW, ScopeAutoCase

D10 = sd(2026, 12, 10)
D09, D11 = sd(2026, 12, 9), sd(2026, 12, 11)


class RoleCase(ScopeAutoCase):
    """Nền dùng chung: tài khoản theo vai và hàm tạo vai bằng Admin kiêm Phụ trách."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.RA = env['edu.hr.role.assignment']
        cls.head_person = cls._person(cls.faculty)                 # có tài khoản nội bộ
        cls.Grant.create({'user_id': cls.head_person.user_id.id, 'role': 'head_faculty',
                          'department_id': cls.faculty.id, 'date_from': sd(2026, 1, 1)})   # Trưởng khoa (cấp tay)
        cls.rector_person = cls._person(cls.faculty)
        cls.Grant.create({'user_id': cls.rector_person.user_id.id, 'role': 'rector', 'date_from': sd(2026, 1, 1)})
        cls.pos_head_faculty = env.ref('edu_hr.position_truong_khoa')

    @classmethod
    def vals(cls, employee, role='head_faculty', unit=None, **extra):
        values = {'employee_id': employee.id, 'role': role, 'decision_no': 'QĐ-B1-%d' % employee.id,
                  'date_from': D10}
        if role not in ('rector', 'vice_rector'):
            values['department_id'] = (unit or cls.faculty).id
        values.update(extra)
        return values

    @classmethod
    def assign(cls, employee, role='head_faculty', unit=None, **extra):
        return cls.RA.with_user(cls.admin2).create(cls.vals(employee, role, unit, **extra))

    def denied(self, func, exc=AccessError):
        with self.assertRaises(exc), self.env.cr.savepoint():
            func()

    def grants_of(self, employee):
        return self.Grant.with_context(active_test=False).search([('user_id', '=', employee.user_id.id)])


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleAssignmentSecurity(RoleCase):
    """Chỉ Admin kiêm Phụ trách ghi được: chặn mọi vai khác kể cả qua ORM và RPC."""

    def test_only_hr_admin_may_create(self):
        employee = self._person(self.faculty)
        outsiders = (self.head_person.user_id, self.rector_person.user_id, self.manager, self.plain)
        for user in outsiders:
            with self.subTest(user=user.login):
                self.denied(lambda: self.RA.with_user(user).create(self.vals(employee)))
        self.assertFalse(self.RA.search([('employee_id', '=', employee.id)]))
        # quản trị hệ thống KHÔNG kèm nhóm Phụ trách cũng bị từ chối (định nghĩa duy nhất của Phụ trách nhân sự)
        system_only = self._make_user('b1_system_only', [self.env.ref('base.group_system').id])
        self.denied(lambda: self.RA.with_user(system_only).create(self.vals(employee)))
        self.assertTrue(self.assign(employee))                       # Admin kiêm Phụ trách thì được

    def test_the_rpc_save_path_is_denied_too(self):
        employee = self._person(self.faculty)
        for user in (self.head_person.user_id, self.rector_person.user_id):
            self.denied(lambda: self.RA.with_user(user).web_save([], self.vals(employee)))
        self.assertFalse(self.RA.search([('employee_id', '=', employee.id)]))

    def test_non_admin_cannot_end_replace_or_write_and_nobody_deletes(self):
        employee = self._person(self.faculty)
        record = self.assign(employee)
        for user in (self.head_person.user_id, self.rector_person.user_id, self.manager):
            with self.subTest(user=user.login):
                self.denied(lambda: record.with_user(user).action_end(D11, 'QĐ-HẾT'))
                self.denied(lambda: record.with_user(user).write({'note': 'sửa'}))
                self.denied(lambda: self.RA.with_user(user).replace_holder(self.vals(self._person(self.faculty))))
        self.denied(record.with_user(self.admin2).unlink)            # kể cả Admin: không xóa lịch sử
        self.assertTrue(record.exists())
        self.assertFalse(record.date_to)

    def test_system_admin_without_the_hr_group_cannot_change_roles_either(self):
        """ACL cho phép quản trị hệ thống ghi; lớp kiểm "Phụ trách nhân sự" (quản trị + nhóm Phụ trách) là lớp thứ hai."""
        system_only = self._make_user('b1_system_only_w', [self.env.ref('base.group_system').id])
        record = self.assign(self._person(self.faculty))
        self.denied(lambda: record.with_user(system_only).write({'note': 'sửa'}))
        self.denied(lambda: record.with_user(system_only).action_end(D11, 'QĐ-HẾT'))
        self.denied(lambda: self.RA.with_user(system_only).replace_holder(self.vals(self._person(self.faculty))))
        self.assertFalse(record.note)
        self.assertFalse(record.date_to)

    def test_identity_fields_cannot_be_rewritten_after_creation(self):
        record = self.assign(self._person(self.faculty))
        other = self._person(self.faculty)
        for vals in ({'employee_id': other.id}, {'role': 'deputy_faculty'}, {'department_id': self.faculty2.id},
                     {'date_from': D09}):
            with self.subTest(vals=vals):
                self.denied(lambda: record.with_user(self.admin2).write(vals), ValidationError)

    def test_head_of_faculty_manual_appointment_never_changes_anyone_rights(self):
        """Leo thang quyền: Trưởng khoa (qua RPC phạm vi) nhập Bổ nhiệm "Trưởng khoa" cho người khác: quyền KHÔNG đổi."""
        target = self._person(self.subject)
        values = {'department_id': self.faculty.id, 'position_id': self.pos_head_faculty.id,
                  'date_from': '2026-12-01', 'decision_no': 'QĐ-LEO-THANG'}
        before_grants = self.Grant.with_context(active_test=False).search_count([])
        row = self.env['edu.hr.scoped.profile'].with_user(self.head_person.user_id).create_process(
            target.id, 'edu.hr.appointment', values)
        self.assertTrue(self.env['edu.hr.appointment'].browse(row['id']).exists())
        self.assertFalse(self.grants_of(target))
        self.assertFalse(self.RA.search([('employee_id', '=', target.id)]))
        self.assertEqual(self.Grant.with_context(active_test=False).search_count([]), before_grants)
        self.assertFalse(target.user_id.has_group('edu_hr.group_edu_hr_scoped_user'))

    def test_rector_manual_appointment_never_changes_anyone_rights(self):
        target = self._person(self.subject)
        values = {'department_id': self.faculty.id, 'position_id': self.pos_head_faculty.id,
                  'date_from': '2026-12-01', 'decision_no': 'QĐ-HT-LEO'}
        self.env['edu.hr.scoped.profile'].with_user(self.rector_person.user_id).create_process(
            target.id, 'edu.hr.appointment', values)
        self.assertFalse(self.grants_of(target))
        self.assertFalse(self.RA.search([('employee_id', '=', target.id)]))

    def test_a_manager_orm_appointment_for_a_head_position_grants_nothing(self):
        target = self._person(self.faculty)
        self.env['edu.hr.appointment'].with_user(self.manager).create({
            'employee_id': target.id, 'department_id': self.faculty.id, 'position_id': self.pos_head_faculty.id,
            'date_from': D10, 'decision_no': 'QĐ-TAY'})
        self.assertFalse(self.grants_of(target))
        self.assertFalse(self.RA.search([('employee_id', '=', target.id)]))


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleAssignmentGrants(RoleCase):
    """Biên dịch ra `scope.grant`: hiệu lực ngay, chờ tài khoản, tạm treo."""

    def test_a_tick_is_effective_at_once_with_position_and_code(self):
        employee = self._person(self.faculty)
        record = self.assign(employee)
        grant = record.grant_id
        self.assertTrue(grant)
        self.assertEqual((grant.user_id, grant.role, grant.department_id), (employee.user_id, 'head_faculty', self.faculty))
        self.assertEqual(grant.effective_state, 'effective')
        self.assertEqual(record.state, 'effective')
        self.assertTrue(record.grant_created)
        self.assertEqual((record.position_id, record.vtvl_code), (self.pos_head_faculty, 'QL31'))
        self.assertTrue(employee.user_id.has_group('edu_hr.group_edu_hr_scoped_user'))
        self.assertEqual(employee.position_id, self.pos_head_faculty)         # P3: bản dẫn xuất lưu sẵn

    def test_the_effective_grant_really_lets_the_person_in(self):
        employee = self._person(self.faculty)
        colleague = self._person(self.subject)
        self.assign(employee)
        profile = self.env['edu.hr.scoped.profile'].with_user(employee.user_id).read_profile(colleague.id)
        self.assertEqual(profile['employee']['id'], colleague.id) if 'employee' in profile else self.assertTrue(profile)

    def test_without_an_account_the_role_is_kept_and_the_grant_appears_when_the_account_does(self):
        employee = self._person(self.faculty, with_user=False)
        record = self.assign(employee)
        self.assertEqual(record.state, 'waiting')
        self.assertFalse(record.grant_id)
        user = self._make_user('b1_late_account', [self.env.ref('base.group_user').id])
        employee.write({'user_id': user.id})                                    # cấp/liên kết tài khoản sau
        self.assertTrue(record.grant_id)
        self.assertEqual(record.grant_id.user_id, user)
        self.assertEqual(record.state, 'effective')

    def test_an_admin_or_hr_wide_account_is_suspended_not_granted(self):
        employee = self._person(self.faculty)
        employee.user_id.write({'group_ids': [(4, self.env.ref('base.group_system').id)]})
        record = self.assign(employee)
        self.assertEqual(record.state, 'suspended')
        self.assertFalse(record.grant_id)
        self.assertEqual(self.RA.search_count([('employee_id', '=', employee.id)]), 1)   # vai vẫn được lưu

    def test_a_future_dated_role_is_pending(self):
        employee = self._person(self.faculty)
        record = self.assign(employee, date_from=D11 + timedelta(days=3))
        self.assertEqual(record.state, 'pending')
        self.assertEqual(record.grant_id.effective_state, 'pending')

    def test_an_existing_manual_grant_is_linked_not_duplicated_nor_ended(self):
        employee = self._person(self.faculty)
        manual = self.Grant.create({'user_id': employee.user_id.id, 'role': 'deputy_faculty',
                                    'department_id': self.faculty.id, 'date_from': sd(2026, 1, 1)})
        record = self.assign(employee, 'deputy_faculty')
        self.assertEqual(record.grant_id, manual)
        self.assertFalse(record.grant_created)
        self.assertEqual(len(self.grants_of(employee)), 1)
        record.with_user(self.admin2).action_end(D11, 'QĐ-HẾT-PHÓ')
        self.assertFalse(manual.date_to)                                       # dòng cấp tay không bị đổi

    def test_roles_validate_the_unit_type_and_data(self):
        employee = self._person(self.faculty)
        self.denied(lambda: self.assign(employee, 'head_faculty', self.subject), ValidationError)   # loại đơn vị sai
        self.denied(lambda: self.assign(employee, 'head_faculty', decision_no=' '), ValidationError)
        self.denied(lambda: self.assign(employee, 'head_faculty', date_to=D09, end_decision_no='QĐ'), ValidationError)
        self.denied(lambda: self.assign(employee, 'head_faculty', date_to=D11), ValidationError)    # thiếu QĐ miễn nhiệm
        school = self.assign(employee, 'vice_rector')
        self.assertFalse(school.department_id)                                  # vai toàn trường không gắn đơn vị
        self.assertEqual((school.position_id.name, school.vtvl_code), ('Phó Hiệu trưởng', 'QL20'))

    def test_the_position_may_choose_the_role_through_role_for(self):
        employee = self._person(self.faculty)
        values = {'employee_id': employee.id, 'department_id': self.faculty.id, 'decision_no': 'QĐ-CV',
                  'date_from': D10, 'position_id': self.pos_head_faculty.id}
        record = self.RA.with_user(self.admin2).create(values)
        self.assertEqual(record.role, 'head_faculty')
        bad = dict(values, employee_id=self._person(self.faculty).id, department_id=self.subject.id)
        self.denied(lambda: self.RA.with_user(self.admin2).create(bad), ValidationError)  # Trưởng khoa ở Bộ môn: không cấp

    def test_the_party_office_exception_uses_ql38_ql48(self):
        office = self.env['hr.department'].create({
            'name': 'Văn phòng Đảng ủy I4', 'unit_code': 'VP-DANGUY', 'company_id': self.env.company.id,
            'unit_type_id': self.env.ref('edu_hr.unit_type_phong').id})
        plain_office = self.env['hr.department'].create({
            'name': 'Phòng thường B1', 'unit_code': 'P-B1', 'company_id': self.env.company.id,
            'unit_type_id': self.env.ref('edu_hr.unit_type_phong').id})
        head = self.assign(self._person(office), 'head_office', office)
        deputy = self.assign(self._person(office), 'deputy_office', office)
        other = self.assign(self._person(plain_office), 'head_office', plain_office)
        self.assertEqual((head.vtvl_code, deputy.vtvl_code, other.vtvl_code), ('QL38', 'QL48', 'QL33'))


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleAssignmentConflicts(RoleCase):
    """Một người đứng đầu, thay thế một transaction, nhiều Phó/Thư ký khoa, kết thúc vai."""

    def test_server_blocks_two_heads_in_overlapping_dates(self):
        first = self.assign(self._person(self.faculty))
        self.denied(lambda: self.assign(self._person(self.faculty)), ValidationError)
        # khác đơn vị thì được; sau khi người cũ kết thúc thì ngày không giao nhau cũng được
        self.assign(self._person(self.faculty2), 'head_faculty', self.faculty2)
        first.with_user(self.admin2).action_end(D10, 'QĐ-HẾT')
        later = self.assign(self._person(self.faculty), date_from=D11)
        self.assertEqual(later.state, 'pending')

    def test_the_same_person_cannot_hold_the_same_role_twice(self):
        person = self._person(self.faculty)
        self.assign(person, 'deputy_faculty')
        self.denied(lambda: self.assign(person, 'deputy_faculty'), ValidationError)

    def test_two_rectors_are_blocked_but_vice_rectors_are_many(self):
        self.assign(self._person(self.faculty), 'rector')
        self.denied(lambda: self.assign(self._person(self.faculty), 'rector'), ValidationError)
        for _i in range(3):
            self.assign(self._person(self.faculty), 'vice_rector')

    def test_deputies_and_secretaries_are_many_with_a_warning_over_two(self):
        records = [self.assign(self._person(self.faculty), 'deputy_faculty') for _i in range(2)]
        self.assertFalse(any(rec.warning for rec in records))
        third = self.assign(self._person(self.faculty), 'deputy_faculty')
        self.assertTrue(third.warning)
        self.assertTrue(records[0].warning)
        for _i in range(3):
            secretary = self.assign(self._person(self.faculty), 'secretary_faculty')
        self.assertTrue(secretary.warning)
        self.assertEqual(secretary.position_id.name, 'Thư ký khoa')

    def test_replace_ends_the_old_holder_the_day_before_and_starts_the_new_one(self):
        old_person, new_person = self._person(self.faculty), self._person(self.faculty)
        old = self.assign(old_person, date_from=sd(2026, 12, 1))
        new = self.RA.with_user(self.admin2).replace_holder(
            self.vals(new_person, date_from=D10, decision_no='QĐ-MỚI'), end_decision_no='QĐ-MIỄN-CŨ')
        self.assertEqual(old.date_to, D09)
        self.assertEqual(old.end_decision_no, 'QĐ-MIỄN-CŨ')
        self.assertEqual(old.replaced_by_id, new)
        self.assertEqual((new.date_from, new.state), (D10, 'effective'))
        self.assertEqual(old.grant_id.date_to, D09)                              # quyền người cũ hết hạn đúng ngày
        self.assertEqual(old.state, 'ended')
        self.assertEqual(new.grant_id.date_from, D10)
        holders = self.RA.search([('role', '=', 'head_faculty'), ('department_id', '=', self.faculty.id)])
        self.assertEqual(holders.filtered(lambda rec: rec.state == 'effective'), new)

    def test_replace_defaults_the_dismissal_number_to_the_new_decision(self):
        old = self.assign(self._person(self.faculty), date_from=sd(2026, 12, 1))
        self.RA.with_user(self.admin2).replace_holder(self.vals(self._person(self.faculty), decision_no='QĐ-CHUNG'))
        self.assertEqual(old.end_decision_no, 'QĐ-CHUNG')

    def test_replace_is_atomic_when_the_new_role_cannot_be_saved(self):
        old = self.assign(self._person(self.faculty), date_from=sd(2026, 12, 1))
        grant = old.grant_id
        bad = self.vals(self._person(self.faculty), decision_no=False)           # thiếu số quyết định -> tạo vai mới lỗi
        self.denied(lambda: self.RA.with_user(self.admin2).replace_holder(bad, end_decision_no='QĐ-X'), ValidationError)
        self.assertFalse(old.date_to)
        self.assertFalse(old.end_decision_no)
        self.assertFalse(grant.date_to)
        self.assertEqual(old.state, 'effective')

    def test_replace_rules(self):
        person = self._person(self.faculty)
        self.assign(person, date_from=sd(2026, 12, 1))
        self.denied(lambda: self.RA.with_user(self.admin2).replace_holder(self.vals(person)), ValidationError)   # cùng người
        other = self._person(self.faculty)
        early = self.vals(other, date_from=sd(2026, 12, 1))                     # không sau ngày bắt đầu của người cũ
        self.denied(lambda: self.RA.with_user(self.admin2).replace_holder(early), ValidationError)
        self.denied(lambda: self.RA.with_user(self.admin2).replace_holder(
            self.vals(other, 'deputy_faculty')), ValidationError)               # chỉ chức vụ một người mới có Thay thế

    def test_ending_a_role_needs_date_and_number_keeps_history_and_leaves_the_profile_alone(self):
        employee = self._person(self.faculty)
        job_before, unit_before = employee.job_id, employee.department_id
        record = self.assign(employee)
        self.assertEqual(employee.position_id, self.pos_head_faculty)
        self.denied(lambda: record.with_user(self.admin2).action_end(False, 'QĐ'), ValidationError)
        self.denied(lambda: record.with_user(self.admin2).action_end(D11, ' '), ValidationError)
        with freeze_time(NOW):
            record.with_user(self.admin2).action_end(D10, 'QĐ-MIỄN-NHIỆM')
        self.assertTrue(record.exists())
        self.assertEqual((record.date_to, record.end_decision_no, record.state), (D10, 'QĐ-MIỄN-NHIỆM', 'effective'))
        self.assertEqual(record.grant_id.date_to, D10)
        self.assertEqual(record.appointment_id.date_to, D10)
        self.assertEqual((employee.job_id, employee.department_id), (job_before, unit_before))   # không đụng hồ sơ
        with freeze_time(st('2026-12-11 03:00:00')):
            record.invalidate_recordset()
            record.grant_id.invalidate_recordset()
            self.assertEqual(record.state, 'ended')
            self.assertEqual(record.grant_id.effective_state, 'expired')

    def test_ending_before_the_start_date_is_refused(self):
        record = self.assign(self._person(self.faculty), date_from=D10)
        self.denied(lambda: record.with_user(self.admin2).action_end(D09, 'QĐ-SỚM'), ValidationError)
        self.assertFalse(record.date_to)

    def test_the_derived_position_is_cleared_once_the_last_role_has_ended(self):
        employee = self._person(self.faculty)
        record = self.assign(employee, date_from=D09)
        record.with_user(self.admin2).action_end(D10, 'QĐ-HẾT')
        self.assertEqual(employee.position_id, self.pos_head_faculty)          # còn hiệu lực đến hết ngày 10/12
        with freeze_time(st('2026-12-11 03:00:00')):
            record._edu_refresh_employee_position()
        self.assertFalse(employee.position_id)

    def test_the_highest_role_decides_the_profile_position(self):
        employee = self._person(self.faculty)
        self.assign(employee, 'deputy_faculty')
        self.assertEqual(employee.position_id.vtvl_id.code, 'QL41')
        head = self.assign(employee, 'head_center', self.center) if False else self.assign(employee)
        self.assertEqual(employee.position_id, self.pos_head_faculty)
        self.assertTrue(head)


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleAssignmentAppointmentAndProfile(RoleCase):
    """Dòng Bổ nhiệm chỉ đọc; P3 cho chức vụ trên hồ sơ; cờ Giảng viên/Chuyên viên chỉ ghi nhật ký."""

    def test_each_role_makes_one_read_only_appointment(self):
        employee = self._person(self.faculty)
        record = self.assign(employee)
        appointment = record.appointment_id
        self.assertTrue(appointment)
        self.assertEqual((appointment.assignment_id, appointment.employee_id, appointment.department_id,
                          appointment.position_id, appointment.date_from, appointment.decision_no),
                         (record, employee, self.faculty, self.pos_head_faculty, D10, record.decision_no))
        for user in (self.admin2, self.manager):
            with self.subTest(user=user.login):
                self.denied(lambda: appointment.with_user(user).write({'note': 'sửa'}), UserError)
                self.denied(lambda: appointment.with_user(user).unlink, UserError) if False else None
                self.denied(appointment.with_user(user).unlink, UserError)
                self.denied(lambda: appointment.with_user(user).write({'assignment_id': False}), UserError)
        self.assertTrue(appointment.exists())

    def test_a_manual_appointment_cannot_be_linked_to_a_role_by_a_client(self):
        record = self.assign(self._person(self.faculty))
        manual = self.env['edu.hr.appointment'].with_user(self.manager).create({
            'employee_id': self._person(self.faculty).id, 'department_id': self.faculty.id,
            'position_id': self.pos_head_faculty.id, 'date_from': D10, 'decision_no': 'QĐ-TAY'})
        self.denied(lambda: manual.with_user(self.manager).write({'assignment_id': record.id}), UserError)
        self.denied(lambda: self.env['edu.hr.appointment'].with_user(self.manager).create({
            'employee_id': manual.employee_id.id, 'department_id': self.faculty2.id, 'date_from': D10,
            'position_id': self.pos_head_faculty.id, 'decision_no': 'QĐ', 'assignment_id': record.id}), UserError)
        manual.with_user(self.manager).write({'note': 'sửa được'})              # dòng nhập tay vẫn sửa bình thường

    def test_a_matching_manual_appointment_is_adopted_not_duplicated(self):
        employee = self._person(self.faculty)
        manual = self.env['edu.hr.appointment'].with_user(self.manager).create({
            'employee_id': employee.id, 'department_id': self.faculty.id, 'position_id': self.pos_head_faculty.id,
            'date_from': D10, 'decision_no': 'QĐ-TAY'})
        record = self.assign(employee)
        self.assertEqual(record.appointment_id, manual)
        self.assertEqual(manual.assignment_id, record)

    def test_chuc_vu_on_the_profile_is_not_directly_writable(self):
        employee = self._person(self.faculty)
        for user in (self.manager, self.admin2):
            with self.subTest(user=user.login):
                self.denied(lambda: employee.with_user(user).write({'position_id': self.pos_head_faculty.id}), UserError)
                self.denied(lambda: employee.with_user(user).write({'position_title': 'Hiệu trưởng'}), UserError)
        self.denied(lambda: self.env['hr.employee'].with_user(self.manager).create({
            'name': 'Mới B1', 'staff_code': 'B1-NEW', 'is_lecturer': True, 'position_title': 'Hiệu trưởng'}), UserError)
        employee.with_user(self.manager).write({'position_id': False, 'position_title': False})   # không đổi: hợp lệ
        employee.sudo().write({'position_id': self.pos_head_faculty.id})       # mã máy chủ (sudo) vẫn ghi được
        self.assertEqual(employee.position_id, self.pos_head_faculty)

    def test_lecturer_and_staff_flags_only_log_and_need_no_decision(self):
        employee = self._person(self.faculty)
        record = self.assign(employee)
        employee.with_user(self.manager).write({'is_staff': True, 'is_lecturer': False})
        self.assertEqual((employee.is_staff, employee.is_lecturer), (True, False))
        logs = self.env['edu.hr.audit.log'].sudo().search([
            ('employee_id', '=', employee.id), ('field_name', 'in', ('is_staff', 'is_lecturer'))])
        self.assertEqual(set(logs.mapped('field_name')), {'is_staff', 'is_lecturer'})
        self.assertEqual((record.state, record.grant_id.active), ('effective', True))     # vai không đổi theo cờ

    def test_every_change_is_logged(self):
        employee = self._person(self.faculty)
        record = self.assign(employee)
        record.with_user(self.admin2).action_end(D10, 'QĐ-HẾT')
        rows = self.env['edu.hr.audit.log'].sudo().search([
            ('employee_id', '=', employee.id), ('field_name', '=', 'role_assignment:%d' % record.id)])
        self.assertEqual(len(rows), 2)


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleAssignmentTransferAndDeparture(RoleCase):
    """Hợp nhất với luồng điều chuyển/nghỉ việc (I4): vẫn đúng hành vi cũ, sửa lỗi lệch loại đơn vị."""

    @freeze_time(NOW)
    def test_promotion_creates_a_transfer_role_with_the_read_only_appointment(self):
        employee = self._person(self.faculty)
        self._promote(employee, self.pos_head_faculty, self.faculty)
        record = self.RA.search([('employee_id', '=', employee.id)])
        self.assertEqual((record.role, record.source, record.state), ('head_faculty', 'transfer', 'effective'))
        self.assertTrue(record.source_transfer_id)
        self.assertTrue(record.grant_id.exists())
        self.assertEqual(record.appointment_id, record.source_transfer_id.appointment_id)
        self.assertEqual(record.appointment_id.assignment_id, record)
        self.assertEqual(employee.position_id, self.pos_head_faculty)

    @freeze_time(NOW)
    def test_a_position_that_does_not_fit_the_unit_type_grants_nothing(self):
        """Lỗi cũ: "Trưởng khoa" tại một Bộ môn bị cấp nhầm vai Trưởng bộ môn."""
        employee = self._person(self.subject)
        self._promote(employee, self.pos_head_faculty, self.subject)
        self.assertFalse(self.grants_of(employee))
        self.assertFalse(self.RA.search([('employee_id', '=', employee.id)]))
        self.assertTrue(self._auto_rows(employee) or self._activities(employee))   # có báo cáo/việc cần làm
        self.assertOneActivityPerAdmin(employee)

    @freeze_time(NOW)
    def test_the_matching_position_for_the_subject_still_grants_head_subject(self):
        employee = self._person(self.subject)
        self._promote(employee, self.env.ref('edu_hr.position_truong_bo_mon'), self.subject)
        record = self.RA.search([('employee_id', '=', employee.id)])
        self.assertEqual((record.role, record.vtvl_code), ('head_subject', 'QL50'))

    @freeze_time(NOW)
    def test_a_transfer_never_takes_a_chair_that_the_matrix_already_gave(self):
        holder = self._person(self.faculty)
        self.assign(holder)
        newcomer = self._person(self.faculty)
        self._promote(newcomer, self.pos_head_faculty, self.faculty)
        self.assertFalse(self.RA.search([('employee_id', '=', newcomer.id)]))
        self.assertFalse(self.grants_of(newcomer))
        self.assertOneActivityPerAdmin(newcomer)
        holder_note = self.env['mail.message'].sudo().search([
            ('model', '=', 'hr.employee'), ('res_id', '=', newcomer.id), ('body', 'ilike', holder.name)])
        self.assertFalse(holder_note)                                           # không lộ tên người đang giữ

    @freeze_time(NOW)
    def test_moving_to_another_unit_ends_the_role_of_the_old_unit_with_its_grant(self):
        """I4: điều chuyển đổi đơn vị kết thúc mọi quyền theo đơn vị cũ (kể cả dòng do Ma trận sinh); vai liên kết cũng kết thúc."""
        employee = self._person(self.faculty)
        record = self.assign(employee, 'deputy_faculty', date_from=D09)
        grant = record.grant_id
        self._move(employee, self.center, day=D10)
        grant.invalidate_recordset()
        record.invalidate_recordset()
        self.assertEqual(grant.date_to, D09)
        self.assertEqual(record.date_to, D09)
        self.assertTrue(record.end_decision_no)
        self.assertEqual(record.state, 'ended')

    @freeze_time(NOW)
    def test_the_transfer_role_ends_with_its_grant_when_a_new_promotion_replaces_it(self):
        employee = self._person(self.faculty)
        self._promote(employee, self.hint['pho_don_vi'], self.faculty, day=D09)
        deputy = self.RA.search([('employee_id', '=', employee.id)])
        self.assertEqual(deputy.role, 'deputy_faculty')
        self._promote(employee, self.hint['truong_don_vi'], self.faculty, day=D10)
        self.assertEqual(deputy.date_to, D09)
        head = self.RA.search([('employee_id', '=', employee.id), ('role', '=', 'head_faculty')])
        self.assertEqual(head.state, 'effective')

    def test_departure_ends_every_role_even_without_an_account(self):
        with_account = self._person(self.faculty)
        without = self._person(self.faculty2, with_user=False)
        r1 = self.assign(with_account, 'deputy_faculty')
        r2 = self.assign(without, 'deputy_faculty', self.faculty2)
        for employee in (with_account, without):
            decision = self.env['edu.hr.departure'].with_user(self.admin).create({
                'employee_id': employee.id, 'departure_type': 'resigned', 'effective_date': D11,
                'reason': 'Lý do riêng tư của nhân sự'})
            decision.action_confirm()
        with freeze_time(st('2026-12-11 03:00:00')):
            self.env['edu.hr.departure'].with_user(self.admin)._cron_apply_due_departures()
        for record in (r1, r2):
            self.assertEqual(record.date_to, D11)
            self.assertTrue(record.end_decision_no)
        self.assertFalse(r1.grant_id.active)


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleAssignmentReadOnlyBoard(RoleCase):
    """Hiệu trưởng/Phó xem hồ sơ toàn trường chỉ đọc (vai sinh từ Vai trò nhân sự giống hệt vai cấp tay)."""

    def test_rector_and_vice_rector_read_all_profiles_and_cannot_write(self):
        rector = self._person(self.faculty2)
        vice = self._person(self.faculty2)
        other = self._person(self.subject_b if hasattr(self, 'subject_b') else self.subject)
        self.assign(rector, 'rector')
        self.assign(vice, 'vice_rector')
        for person in (rector, vice):
            with self.subTest(person=person.name):
                profiles = self.env['edu.hr.scoped.profile'].with_user(person.user_id)
                self.assertTrue(profiles.read_profile(other.id))
                self.denied(lambda: profiles.update_profile(other.id, {'alias_name': 'Sửa'}))
                self.denied(lambda: profiles.remove_profile(other.id, self.subject.id))
        self.assertFalse(other.alias_name)


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleAssignmentResync(RoleCase):
    """B2 (việc nhỏ từ rủi ro B1): cron đồng bộ lại hằng đêm và nút "Đồng bộ lại"."""

    def audits(self, record, label_like='Tạm treo'):
        return self.env['edu.hr.audit.log'].sudo().search([
            ('field_name', '=', 'role_assignment:%d' % record.id), ('field_label', 'ilike', label_like)])

    def test_the_nightly_cron_exists_and_runs_as_the_system(self):
        cron = self.env.ref('edu_hr.ir_cron_edu_hr_resync_role_assignments')
        self.assertEqual((cron.model_id.model, cron.interval_type, cron.active), ('edu.hr.role.assignment', 'days', True))
        self.assertIn('_cron_resync', cron.code)
        self.assertEqual(cron.user_id, self.env.ref('base.user_root'))

    def test_resync_clears_the_profile_position_once_the_role_expired_by_date(self):
        employee = self._person(self.faculty)
        record = self.assign(employee, date_from=D09)
        record.with_user(self.admin2).action_end(D10, 'QĐ-HẾT')
        self.assertEqual(employee.position_id, self.pos_head_faculty)            # hết hạn vào cuối ngày 10/12: còn giữ
        with freeze_time(st('2026-12-10 03:00:00')):
            self.RA._cron_resync()
        self.assertEqual(employee.position_id, self.pos_head_faculty)            # vẫn đúng ngày cuối: chưa gỡ
        with freeze_time(st('2026-12-11 03:00:00')):
            self.RA._cron_resync()
            self.assertFalse(employee.position_id)
            self.assertEqual(record.state, 'ended')

    def test_resync_keeps_a_position_that_does_not_belong_to_any_role(self):
        employee = self._person(self.faculty)
        employee.sudo().write({'position_id': self.pos_head_faculty.id})         # gán thủ công bằng mã máy chủ (không có vai)
        self.RA._cron_resync()
        self.assertEqual(employee.position_id, self.pos_head_faculty)

    def test_resync_suspends_the_role_of_an_account_that_became_wide_and_logs_once(self):
        employee = self._person(self.faculty)
        record = self.assign(employee)
        grant = record.grant_id
        self.assertEqual(record.state, 'effective')
        employee.user_id.write({'group_ids': [(4, self.env.ref('hr.group_hr_user').id)]})   # được cấp quyền HR rộng sau đó
        result = self.RA._cron_resync()
        self.assertEqual(record.state, 'suspended')
        self.assertEqual(grant.effective_state, 'suspended')
        self.assertTrue(grant.active)                                             # treo, không xóa: gỡ quyền rộng thì có lại
        self.assertEqual(len(self.audits(record)), 1)
        self.RA._cron_resync()
        self.assertEqual(len(self.audits(record)), 1)                              # chạy lặp không ghi trùng
        self.assertEqual(result['suspended'], 1)
        employee.user_id.write({'group_ids': [(3, self.env.ref('hr.group_hr_user').id)]})
        self.RA._cron_resync()
        self.assertEqual(record.state, 'effective')

    def test_resync_creates_the_grant_that_a_linked_account_missed(self):
        employee = self._person(self.faculty, with_user=False)
        record = self.assign(employee)
        self.assertEqual(record.state, 'waiting')
        user = self._make_user('b2_missed_link', [self.env.ref('base.group_user').id])
        employee._write({'user_id': user.id})                                      # bỏ qua hook của hr.employee.write
        self.assertFalse(record.grant_id)
        result = self.RA._cron_resync()
        self.assertTrue(record.grant_id)
        self.assertEqual(record.state, 'effective')
        self.assertEqual(result['granted'], 1)

    def test_the_resync_button_is_only_for_the_hr_admin(self):
        for user in (self.head_person.user_id, self.rector_person.user_id, self.manager, self.plain):
            with self.subTest(user=user.login):
                self.denied(lambda: self.RA.with_user(user).action_resync_all())
        system_only = self._make_user('b2_system_only', [self.env.ref('base.group_system').id])
        self.denied(lambda: self.RA.with_user(system_only).action_resync_all())
        action = self.RA.with_user(self.admin2).action_resync_all()
        self.assertEqual(action['tag'], 'display_notification')
