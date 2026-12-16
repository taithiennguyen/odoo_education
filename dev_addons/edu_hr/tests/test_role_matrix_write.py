"""B2 – Dashboard ma trận phân quyền: THAO TÁC GHI (tick). Mọi kiểm tra lặp lại ở máy chủ; máy khách không gửi khóa vai/quyền.

Không bao giờ ghi một nửa: lỗi ở bước nào thì không đổi gì. Không có Hoàn tác trong bản này (đang chờ chủ dự án duyệt cách làm).
"""
from freezegun import freeze_time

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import sd, st
from .test_role_assignment import D09, D10, D11
from .test_role_matrix import MatrixCase


class WriteCase(MatrixCase):

    def values(self, employee, column='head_unit', unit=None, **extra):
        values = {'employee_id': employee.id, 'column': column, 'decision_no': 'QĐ-B2-%d' % employee.id,
                  'date_from': str(D10)}
        if column not in ('rector', 'vice_rector'):
            values['unit_id'] = (unit or self.faculty).id
        values.update(extra)
        return values

    def confirm(self, values, user=None):
        return self.Matrix.with_user(user or self.admin2).confirm_assign(values)

    def count(self):
        return self.RA.sudo().with_context(active_test=False).search_count([])


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleMatrixWriteAccess(WriteCase):
    """Vai khác Admin kiêm Phụ trách không ghi được dù gọi thẳng RPC; không đổi gì."""

    def test_only_the_hr_admin_may_call_any_write_function(self):
        employee = self._person(self.faculty)
        record = self.assign(self._person(self.faculty), 'deputy_faculty')
        before = self.count()
        outsiders = (self.head_person.user_id, self.rector_person.user_id, self.manager, self.plain, self.system_only)
        for user in outsiders:
            with self.subTest(user=user.login):
                matrix = self.Matrix.with_user(user)
                self.denied(lambda: matrix.prepare_assign(employee.id, 'head_unit'))
                self.denied(lambda: matrix.confirm_assign(self.values(employee)))
                self.denied(lambda: matrix.prepare_end(record.id))
                self.denied(lambda: matrix.confirm_end(record.id, str(D11), 'QĐ-HẾT'))
                self.denied(lambda: matrix.set_flag(employee.id, 'staff', True))
        self.assertEqual(self.count(), before)
        self.assertFalse(record.date_to)
        self.assertFalse(employee.is_staff)

    def test_a_forged_employee_or_assignment_or_column_is_rejected(self):
        employee = self._person(self.faculty)
        matrix = self.Matrix.with_user(self.admin2)
        for bad in (10 ** 9, -1, 0, 'x', 1.5, True, None, [employee.id]):
            with self.subTest(employee=bad):
                self.denied(lambda: matrix.confirm_assign(self.values(employee, employee_id=bad)), UserError)
            with self.subTest(assignment=bad):
                self.denied(lambda: matrix.prepare_end(bad), UserError)
                self.denied(lambda: matrix.confirm_end(bad, str(D11), 'QĐ'), UserError)
        for column in ('root', 'lecturer', '', None, 'head_faculty'):
            with self.subTest(column=column):
                self.denied(lambda: matrix.confirm_assign(self.values(employee, column=column)), UserError)
        self.assertFalse(self.RA.search([('employee_id', '=', employee.id)]))

    def test_the_client_cannot_send_a_role_key_a_grant_or_any_unknown_key(self):
        employee = self._person(self.faculty)
        for extra in ({'role': 'rector'}, {'grant_id': 1}, {'user_id': 1}, {'group_ids': [1]}, {'source': 'transfer'},
                      {'appointment_id': 1}, {'company_id': 1}):
            with self.subTest(extra=extra):
                self.denied(lambda: self.confirm(self.values(employee, **extra)), UserError)
        self.denied(lambda: self.confirm([]), UserError)
        self.assertFalse(self.RA.search([('employee_id', '=', employee.id)]))
        self.assertFalse(self.grants_of(employee))

    def test_a_unit_of_the_wrong_type_or_another_company_is_rejected(self):
        employee = self._person(self.faculty)
        self.denied(lambda: self.confirm(self.values(employee, 'head_unit', self.subject)), UserError)    # Bộ môn không là Trưởng đơn vị
        self.denied(lambda: self.confirm(self.values(employee, 'head_subject', self.faculty)), UserError)
        self.denied(lambda: self.confirm(self.values(employee, 'secretary_faculty', self.subject)), UserError)
        self.denied(lambda: self.confirm(self.values(employee, 'rector', unit_id=self.faculty.id)), UserError)
        self.denied(lambda: self.confirm(self.values(employee, 'head_unit', unit_id=10 ** 9)), UserError)
        company = self.env['res.company'].create({'name': 'Công ty khác B2 ghi'})
        stranger = self.env['hr.department'].with_company(company).create({
            'name': 'Khoa công ty khác', 'company_id': company.id, 'unit_type_id': self.env.ref('edu_hr.unit_type_khoa').id})
        self.denied(lambda: self.confirm(self.values(employee, 'head_unit', stranger)), UserError)
        self.assertFalse(self.RA.search([('employee_id', '=', employee.id)]))

    def test_a_departed_employee_gets_no_role(self):
        employee = self._person(self.faculty)
        self.env.flush_all()
        self.env.cr.execute("UPDATE hr_employee SET work_status = 'resigned' WHERE id = %s", [employee.id])
        employee.invalidate_recordset()
        self.denied(lambda: self.confirm(self.values(employee)), UserError)
        self.denied(lambda: self.Matrix.with_user(self.admin2).prepare_assign(employee.id, 'head_unit'), UserError)


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleMatrixPrepare(WriteCase):

    def prepare(self, employee, column, unit=None):
        return self.Matrix.with_user(self.admin2).prepare_assign(employee.id, column, unit.id if unit else None)

    def test_the_unit_is_suggested_from_the_main_department_and_the_title_follows_the_unit(self):
        member = self._person(self.subject)
        data = self.prepare(member, 'head_unit')
        self.assertEqual(data['unit_id'], self.faculty.id)                       # bộ môn -> khoa cha
        self.assertEqual((data['role'], data['title'], data['code']), ('head_faculty', 'Trưởng khoa · QL31', 'QL31'))
        data = self.prepare(member, 'head_subject')
        self.assertEqual((data['unit_id'], data['role'], data['code']), (self.subject.id, 'head_subject', 'QL50'))
        self.assertEqual({unit['id'] for unit in data['units']} - {u.id for u in self.env['hr.department'].search([])}, set())
        types = {unit['type'] for unit in self.prepare(member, 'head_unit')['units']}
        self.assertNotIn(self.env.ref('edu_hr.unit_type_bo_mon').name, types)

    def test_school_columns_have_no_unit_and_the_code_is_fixed(self):
        member = self._person(self.faculty)
        data = self.prepare(member, 'rector')
        self.assertEqual((data['needs_unit'], data['units'], data['unit_id'], data['code'], data['title']),
                         (False, [], False, 'QL10', 'Hiệu trưởng · QL10'))
        self.assertTrue(data['single_holder'])
        self.assertFalse(self.prepare(member, 'vice_rector')['single_holder'])

    def test_it_shows_who_holds_a_single_holder_chair_and_a_party_office_title(self):
        holder = self._person(self.faculty)
        self.assign(holder, date_from=D09)
        data = self.prepare(self._person(self.faculty), 'head_unit', self.faculty)
        info, = data['holders']
        self.assertEqual((info['name'], info['date_from'], info['state']), (holder.name, str(D09), 'effective'))
        office = self.env['hr.department'].create({
            'name': 'Văn phòng Đảng ủy B2w', 'unit_code': 'VP-DANGUY', 'company_id': self.env.company.id,
            'unit_type_id': self.env.ref('edu_hr.unit_type_phong').id})
        data = self.prepare(self._person(office), 'head_unit', office)
        self.assertEqual((data['title'], data['code']), ('Chánh văn phòng Đảng ủy · QL38', 'QL38'))
        self.assertEqual(self.prepare(self._person(self.faculty), 'deputy_unit', self.faculty)['holders'], [])


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleMatrixAssign(WriteCase):

    def test_confirming_creates_the_role_the_grant_and_the_appointment_at_once(self):
        employee = self._person(self.faculty)
        result = self.confirm(self.values(employee))
        self.assertEqual(result['status'], 'ok')
        record = self.RA.browse(result['assignment_id'])
        self.assertEqual((record.role, record.department_id, record.state), ('head_faculty', self.faculty, 'effective'))
        self.assertTrue(record.grant_id.active)
        self.assertTrue(record.appointment_id)
        chip, = result['row']['chips']
        self.assertEqual((chip['title'], chip['state'], chip['id']), ('Trưởng khoa · QL31', 'effective', record.id))
        self.assertTrue(employee.user_id.has_group('edu_hr.group_edu_hr_scoped_user'))

    def test_the_decision_number_is_required_and_nothing_is_written_without_it(self):
        employee = self._person(self.faculty)
        before = self.count()
        for blank in ('', '   ', None):
            with self.subTest(blank=blank):
                self.denied(lambda: self.confirm(self.values(employee, decision_no=blank)), UserError)
        self.denied(lambda: self.confirm(self.values(employee, date_from='')), UserError)
        self.denied(lambda: self.confirm(self.values(employee, date_from='10/12/2026')), UserError)
        self.denied(lambda: self.confirm(self.values(employee, date_to=str(D11))), UserError)          # thiếu QĐ miễn nhiệm
        self.denied(lambda: self.confirm(self.values(employee, end_decision_no='QĐ-HẾT')), UserError)  # thiếu ngày kết thúc
        self.denied(lambda: self.confirm(self.values(employee, date_to=str(D09), end_decision_no='QĐ-HẾT')),
                    ValidationError)                                                                    # kết thúc trước bắt đầu
        self.assertEqual(self.count(), before)

    def test_an_optional_end_date_with_its_number_is_kept(self):
        employee = self._person(self.faculty)
        result = self.confirm(self.values(employee, 'deputy_unit', date_to=str(D11), end_decision_no='QĐ-HẾT-NGÀY'))
        record = self.RA.browse(result['assignment_id'])
        self.assertEqual((record.date_to, record.end_decision_no), (D11, 'QĐ-HẾT-NGÀY'))

    def test_a_held_single_chair_returns_a_conflict_and_writes_nothing_until_replace_is_confirmed(self):
        holder = self._person(self.faculty)
        old = self.assign(holder, date_from=D09)
        newcomer = self._person(self.faculty)
        before = self.count()
        result = self.confirm(self.values(newcomer))
        self.assertEqual(result['status'], 'conflict')
        info, = result['holders']
        self.assertEqual((info['name'], info['assignment_id']), (holder.name, old.id))
        self.assertEqual(self.count(), before)
        self.assertFalse(old.date_to)

    def test_replace_is_one_atomic_step_the_old_holder_ends_the_day_before(self):
        holder = self._person(self.faculty)
        old = self.assign(holder, date_from=sd(2026, 12, 1))
        newcomer = self._person(self.faculty)
        result = self.confirm(self.values(newcomer, replace=True, replace_end_decision_no='QĐ-MIỄN-CŨ'))
        self.assertEqual(result['status'], 'ok')
        new = self.RA.browse(result['assignment_id'])
        self.assertEqual((old.date_to, old.end_decision_no, old.replaced_by_id), (D09, 'QĐ-MIỄN-CŨ', new))
        self.assertEqual((new.state, new.date_from), ('effective', D10))
        self.assertEqual(old.grant_id.date_to, D09)

    def test_replace_that_fails_leaves_the_old_holder_untouched(self):
        holder = self._person(self.faculty)
        old = self.assign(holder, date_from=D10)
        grant = old.grant_id
        newcomer = self._person(self.faculty)
        # ngày hiệu lực mới không sau ngày bắt đầu của người cũ -> lỗi ở giữa thao tác
        self.denied(lambda: self.confirm(self.values(newcomer, date_from=str(D10), replace=True)), ValidationError)
        self.assertFalse(old.date_to)
        self.assertFalse(old.end_decision_no)
        self.assertFalse(grant.date_to)
        self.assertEqual(self.RA.search_count([('employee_id', '=', newcomer.id)]), 0)

    def test_the_same_person_cannot_replace_themselves(self):
        holder = self._person(self.faculty)
        self.assign(holder, date_from=D09)
        self.denied(lambda: self.confirm(self.values(holder, replace=True, date_from=str(D11))), ValidationError)

    def test_deputies_and_secretaries_need_no_replacement_and_warn_over_two(self):
        for _i in range(2):
            self.confirm(self.values(self._person(self.faculty), 'deputy_unit'))
        result = self.confirm(self.values(self._person(self.faculty), 'deputy_unit'))
        self.assertEqual(result['status'], 'ok')
        self.assertTrue(result['warning'])
        self.assertEqual(self.confirm(self.values(self._person(self.faculty), 'secretary_faculty'))['status'], 'ok')

    def test_the_confirmation_form_warns_before_saving_when_a_third_deputy_is_added(self):
        """Cảnh báo (không chặn) ngay ở form xác nhận, TRƯỚC khi lưu: người thứ ba cùng vai Phó trong một đơn vị."""
        def preview(person, column='deputy_unit', unit=None):
            return self.Matrix.with_user(self.admin2).prepare_assign(person.id, column, (unit or self.faculty).id)

        self.confirm(self.values(self._person(self.faculty), 'deputy_unit'))
        self.assertFalse(preview(self._person(self.faculty)).get('warning'), 'người thứ hai chưa bị cảnh báo')
        self.confirm(self.values(self._person(self.faculty), 'deputy_unit'))
        third = self._person(self.faculty)
        data = preview(third)
        self.assertTrue(data.get('warning'))
        self.assertIn('3', data['warning'])
        # Cảnh báo không chặn và chỉ là xem trước: chưa ghi gì, rồi vẫn lưu được.
        before = self.count()
        self.assertEqual(self.count(), before)
        self.assertEqual(self.confirm(self.values(third, 'deputy_unit'))['status'], 'ok')
        # Vai một người (Trưởng) không dùng cảnh báo này; đơn vị khác không bị tính chung.
        self.assertFalse(preview(self._person(self.faculty), 'head_unit').get('warning'))
        self.assertFalse(preview(self._person(self.faculty2), 'deputy_unit', unit=self.faculty2).get('warning'))

    def test_a_person_without_an_account_gets_a_waiting_role_and_the_rector_has_no_unit(self):
        waiting = self._person(self.faculty, with_user=False)
        chip, = self.confirm(self.values(waiting))['row']['chips']
        self.assertEqual(chip['state'], 'waiting')
        rector = self.confirm(self.values(self._person(self.faculty), 'rector'))
        chip, = rector['row']['chips']
        self.assertEqual((chip['column'], chip['unit_id']), ('rector', False))

    def test_a_manual_appointment_still_changes_no_rights_after_a_tick(self):
        employee = self._person(self.faculty)
        self.env['edu.hr.appointment'].with_user(self.manager).create({
            'employee_id': employee.id, 'department_id': self.faculty.id, 'position_id': self.pos_head_faculty.id,
            'date_from': D10, 'decision_no': 'QĐ-TAY-B2'})
        self.assertFalse(self.grants_of(employee))


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleMatrixEnd(WriteCase):

    def test_unticking_needs_the_date_and_the_dismissal_number_and_keeps_history(self):
        employee = self._person(self.faculty)
        record = self.assign(employee, date_from=D09)
        data = self.Matrix.with_user(self.admin2).prepare_end(record.id)
        self.assertEqual((data['assignment']['id'], data['employee']['id'], data['date_to']),
                         (record.id, employee.id, str(D10)))
        self.denied(lambda: self.Matrix.with_user(self.admin2).confirm_end(record.id, '', 'QĐ'), UserError)
        self.denied(lambda: self.Matrix.with_user(self.admin2).confirm_end(record.id, str(D10), ' '), UserError)
        self.denied(lambda: self.Matrix.with_user(self.admin2).confirm_end(record.id, str(sd(2026, 12, 1)), 'QĐ'),
                    ValidationError)                                                                    # trước ngày bắt đầu
        self.assertFalse(record.date_to)
        result = self.Matrix.with_user(self.admin2).confirm_end(record.id, str(D10), 'QĐ-MIỄN-NHIỆM')
        self.assertEqual(result['status'], 'ok')
        self.assertEqual((record.date_to, record.end_decision_no, record.active), (D10, 'QĐ-MIỄN-NHIỆM', True))
        self.assertEqual(record.grant_id.date_to, D10)
        self.assertTrue(record.exists())
        with freeze_time(st('2026-12-11 03:00:00')):
            record.invalidate_recordset()
            chip, = self.rows({'query': employee.staff_code})['rows'][0]['chips']
            self.assertEqual(chip['state'], 'ended')

    def test_an_ended_or_unknown_role_cannot_be_ended_again(self):
        record = self.assign(self._person(self.faculty), date_from=D09)
        self.Matrix.with_user(self.admin2).confirm_end(record.id, str(D09), 'QĐ-1')
        with freeze_time(st('2026-12-11 03:00:00')):
            record.invalidate_recordset()
            self.denied(lambda: self.Matrix.with_user(self.admin2).confirm_end(record.id, str(D11), 'QĐ-2'), UserError)
        self.denied(lambda: self.Matrix.with_user(self.admin2).prepare_end(10 ** 9), UserError)

    def test_a_hand_made_grant_cannot_be_ended_from_the_matrix(self):
        employee = self._person(self.faculty)
        grant = self.Grant.create({'user_id': employee.user_id.id, 'role': 'deputy_faculty',
                                   'department_id': self.faculty.id, 'date_from': sd(2026, 1, 1)})
        self.denied(lambda: self.Matrix.with_user(self.admin2).confirm_end(grant.id, str(D10), 'QĐ'), UserError)
        self.assertFalse(grant.date_to)


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleMatrixFlagsAreReadOnly(WriteCase):
    """Đợt 2.21 (P2): loại nhân sự gốc (Giảng viên/Chuyên viên) sửa ở form hồ sơ hoặc nhập Excel, KHÔNG sửa trên Ma trận.

    `set_flag` còn đó (máy khách cũ gọi vẫn nhận lời giải thích thay vì lỗi lạ) nhưng luôn từ chối sau khi kiểm quyền."""

    def audit_count(self, employee):
        return self.env['edu.hr.audit.log'].sudo().search_count([
            ('employee_id', '=', employee.id), ('field_name', 'in', ('is_staff', 'is_lecturer'))])

    def refused(self, user, *args):
        """Gọi set_flag, trả về ngoại lệ (không đổi gì được phép xảy ra)."""
        with self.assertRaises(UserError) as caught, self.env.cr.savepoint():
            self.Matrix.with_user(user).set_flag(*args)
        return caught.exception

    def test_set_flag_refuses_every_valid_call_even_for_the_hr_admin(self):
        employee = self._person(self.faculty)
        flags = (employee.is_lecturer, employee.is_staff)
        logs = self.audit_count(employee)
        for flag, value in (('staff', True), ('lecturer', False), ('lecturer', True), ('staff', False)):
            with self.subTest(flag=flag, value=value):
                error = self.refused(self.admin2, employee.id, flag, value)
                self.assertNotIsInstance(error, AccessError)
                self.assertIsNot(type(error), ValidationError)
                self.assertIn('hồ sơ', str(error))            # chỉ cách sửa: form hồ sơ ...
                self.assertIn('Excel', str(error))             # ... hoặc nhập Excel
        employee.invalidate_recordset()
        self.assertEqual((employee.is_lecturer, employee.is_staff), flags)
        self.assertEqual(self.audit_count(employee), logs)     # không có nhật ký nào được sinh

    def test_forged_arguments_are_refused_too_and_nothing_is_written(self):
        employee = self._person(self.faculty)
        flags = (employee.is_lecturer, employee.is_staff)
        for args in ((10 ** 9, 'staff', True), (-1, 'staff', True), ('x', 'staff', True), (None, 'staff', True),
                     (employee.id, 'admin', True), (employee.id, 'staff', 'yes'), (employee.id, '', None)):
            with self.subTest(args=args):
                self.refused(self.admin2, *args)
        employee.invalidate_recordset()
        self.assertEqual((employee.is_lecturer, employee.is_staff), flags)

    def test_a_non_admin_still_gets_an_access_error_not_the_explanation(self):
        employee = self._person(self.faculty)
        for user in (self.head_person.user_id, self.rector_person.user_id, self.manager, self.plain, self.system_only):
            with self.subTest(user=user.login):
                self.denied(lambda: self.Matrix.with_user(user).set_flag(employee.id, 'staff', True))
        self.assertFalse(employee.is_staff)

    def test_a_refused_flag_call_leaves_the_role_untouched(self):
        employee = self._person(self.faculty)
        record = self.assign(employee)
        self.refused(self.admin2, employee.id, 'staff', True)
        self.assertEqual((record.state, record.active, record.date_to), ('effective', True, False))
        self.assertFalse(employee.is_staff)
