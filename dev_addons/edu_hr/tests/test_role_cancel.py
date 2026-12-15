"""B2 (bổ sung): "Hủy vai nhập nhầm" – chỉ Admin kiêm Phụ trách, chỉ trong 24 giờ kể từ lúc tạo vai, lý do bắt buộc, có nhật ký.

Không xóa vai (lưu trữ). Sau 24 giờ chỉ còn "Kết thúc vai" kèm số quyết định miễn nhiệm.
"""
from datetime import timedelta

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import FROZEN_DATETIME
from .test_role_assignment import D10
from .test_role_matrix_write import WriteCase

LABEL = 'Vai trò nhân sự (hủy nhập nhầm)'


class CancelCase(WriteCase):

    def age(self, record, **delta):
        """Đẩy `create_date` của vai về quá khứ (SQL: ORM không cho ghi trường này)."""
        self.env.flush_all()
        self.env.cr.execute('UPDATE edu_hr_role_assignment SET create_date = %s WHERE id = %s',
                            [FROZEN_DATETIME - timedelta(**delta), record.id])   # mốc đóng băng, không đọc đồng hồ thật
        record.invalidate_recordset()

    def cancel(self, record, reason='Nhập nhầm người', user=None):
        return record.with_user(user or self.admin2).action_cancel_mistaken(reason)

    def logs(self, record):
        return self.env['edu.hr.audit.log'].sudo().search([
            ('field_name', '=', 'role_assignment:%d' % record.id), ('field_label', '=', LABEL)])


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleCancelRules(CancelCase):

    def test_a_fresh_role_is_archived_with_its_grant_appointment_position_and_a_log(self):
        person = self._person(self.faculty)
        record = self.assign(person, 'head_faculty')
        grant, appointment = record.grant_id, record.appointment_id
        self.assertTrue(grant.active and record.grant_created and appointment and record.appointment_created)
        self.assertEqual(person.position_id, record.position_id)
        self.assertTrue(self.cancel(record, '  Nhập nhầm người  '))
        self.assertFalse(record.active)                                         # lưu trữ, không xóa
        self.assertTrue(record.exists())
        self.assertFalse(grant.active)                                           # dòng quyền do vai tạo cũng lưu trữ
        self.assertFalse(appointment.exists())                                   # dòng Bổ nhiệm do vai sinh ra được gỡ
        self.assertFalse(person.sudo().position_id)
        log = self.logs(record)
        self.assertEqual(len(log), 1)
        self.assertIn('Nhập nhầm người', log.new_value)
        self.assertEqual(log.user_id, self.admin2)

    def test_the_24_hour_boundary_both_sides(self):
        inside = self.assign(self._person(self.faculty), 'head_faculty')
        self.age(inside, hours=23, minutes=59)
        self.assertTrue(self.cancel(inside))
        self.assertFalse(inside.active)
        outside = self.assign(self._person(self.faculty), 'head_faculty', date_from=D10 + timedelta(days=1))
        self.age(outside, hours=24, minutes=1)
        self.denied(lambda: self.cancel(outside), ValidationError)
        self.assertTrue(outside.active and outside.grant_id.active)              # không đổi gì
        self.assertFalse(self.logs(outside))
        self.assertIn('24 giờ', outside._edu_cancel_problem())

    def test_a_reason_is_required(self):
        record = self.assign(self._person(self.faculty), 'deputy_faculty')
        for reason in ('', '   ', None, False, 5, 'x' * 501):
            with self.subTest(reason=reason):
                self.denied(lambda: self.cancel(record, reason), ValidationError)
        self.assertTrue(record.active)
        self.assertFalse(self.logs(record))

    def test_only_the_hr_admin_may_cancel(self):
        record = self.assign(self._person(self.faculty), 'deputy_faculty')
        for user in (self.head_person.user_id, self.rector_person.user_id, self.manager, self.plain, self.system_only):
            with self.subTest(user=user.login):
                self.denied(lambda: self.cancel(record, user=user), AccessError)
        self.assertTrue(record.active)
        self.assertFalse(self.logs(record))

    def test_roles_that_are_ended_replaced_archived_or_from_a_transfer_cannot_be_cancelled(self):
        ended = self.assign(self._person(self.faculty), 'deputy_faculty')
        ended.with_user(self.admin2).action_end(D10 + timedelta(days=5), 'QĐ-HẾT')
        self.denied(lambda: self.cancel(ended), ValidationError)
        old = self.assign(self._person(self.faculty), 'head_faculty')
        new = self.RA.with_user(self.admin2).replace_holder(
            self.vals(self._person(self.faculty), 'head_faculty', date_from=D10 + timedelta(days=2)))
        self.denied(lambda: self.cancel(new), ValidationError)                   # đã thay người trước
        self.denied(lambda: self.cancel(old), ValidationError)                   # đã bị thay
        done = self.assign(self._person(self.faculty), 'deputy_faculty')
        self.cancel(done)
        self.denied(lambda: self.cancel(done), ValidationError)                  # đã lưu trữ
        via_transfer = self.assign(self._person(self.faculty), 'deputy_faculty')
        via_transfer._edu_write_raw({'source': 'transfer'})
        self.denied(lambda: self.cancel(via_transfer), ValidationError)

    def test_a_manual_grant_and_a_pre_existing_appointment_are_left_alone(self):
        manual = self.Grant.search([('user_id', '=', self.head_person.user_id.id), ('role', '=', 'head_faculty')])
        existing = self.env['edu.hr.appointment'].sudo().create({
            'employee_id': self.head_person.id, 'department_id': self.faculty.id,
            'position_id': self.env.ref('edu_hr.position_truong_khoa').id,
            'date_from': D10, 'decision_no': 'QĐ-TAY'})
        record = self.assign(self.head_person, 'head_faculty')
        self.assertEqual(record.grant_id, manual)
        self.assertFalse(record.grant_created)
        self.assertEqual(record.appointment_id, existing)
        self.assertFalse(record.appointment_created)
        self.cancel(record)
        self.assertTrue(manual.active)                                           # quyền cấp tay giữ nguyên
        self.assertTrue(existing.exists())                                       # Bổ nhiệm nhập tay giữ nguyên
        self.assertFalse(existing.assignment_id)

    def test_the_same_person_can_be_assigned_again_after_a_cancel(self):
        person = self._person(self.faculty)
        record = self.assign(person, 'head_faculty')
        self.cancel(record)
        again = self.assign(person, 'head_faculty')
        self.assertTrue(again.active and again.grant_id.active)
        self.assertNotEqual(again, record)


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleCancelDashboard(CancelCase):

    def chip(self, employee):
        return [chip for chip in self.row_of(employee)['chips'] if chip['kind'] == 'assignment'][0]

    def test_the_chip_offers_cancel_only_inside_the_window(self):
        person = self._person(self.faculty)
        record = self.assign(person, 'head_faculty')
        self.assertTrue(self.chip(person)['can_cancel'])
        self.age(record, hours=25)
        self.assertFalse(self.chip(person)['can_cancel'])

    def test_prepare_and_confirm_cancel(self):
        person = self._person(self.faculty)
        record = self.assign(person, 'head_faculty')
        matrix = self.Matrix.with_user(self.admin2)
        data = matrix.prepare_cancel(record.id)
        self.assertEqual((data['employee']['id'], data['assignment']['id']), (person.id, record.id))
        result = matrix.confirm_cancel(record.id, 'Chọn nhầm người')
        self.assertEqual(result['status'], 'ok')
        self.assertFalse([chip for chip in result['row']['chips'] if chip['kind'] == 'assignment' and chip['state'] != 'ended'])
        self.assertFalse(record.active)

    def test_the_service_checks_access_the_record_and_the_window_again(self):
        person = self._person(self.faculty)
        record = self.assign(person, 'head_faculty')
        for user in (self.head_person.user_id, self.manager, self.plain, self.system_only):
            with self.subTest(user=user.login):
                matrix = self.Matrix.with_user(user)
                self.denied(lambda: matrix.prepare_cancel(record.id))
                self.denied(lambda: matrix.confirm_cancel(record.id, 'x'))
        matrix = self.Matrix.with_user(self.admin2)
        for bad in (10 ** 9, -1, 0, 'x', True, None):
            with self.subTest(forged=bad):
                self.denied(lambda: matrix.confirm_cancel(bad, 'Lý do'), UserError)
        self.denied(lambda: matrix.confirm_cancel(record.id, ''), UserError)
        self.age(record, hours=30)
        self.denied(lambda: matrix.confirm_cancel(record.id, 'Quá hạn'), UserError)
        self.assertTrue(record.active)
