from freezegun import freeze_time

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import EduHrCase, sd, st


@tagged('post_install', '-at_install', 'edu_hr')
class TestDepartureDirectDoor(EduHrCase):
    """Cửa sửa trực tiếp trạng thái công tác trên hồ sơ là một cửa vào của tiến trình 9.0:
    chuyển sang Đã nghỉ việc/Đã nghỉ hưu (sửa hồ sơ hoặc tạo mới ở trạng thái đó) chỉ cho Admin kiêm Phụ trách.
    Người chỉ thuộc nhóm Phụ trách bị chặn, kể cả với hồ sơ chưa có tài khoản (Q16, 10/12/2026)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.today = sd(2026, 12, 10)
        cls.departing = {
            'work_status': 'resigned', 'work_status_date': cls.today, 'work_status_reason': 'Thôi việc theo nguyện vọng',
        }

    def _accountless(self, code):
        return self.env['hr.employee'].with_user(self.admin).create({
            'name': 'Hồ sơ chưa có tài khoản %s' % code, 'staff_code': code, 'is_staff': True,
        })

    def _decisions(self, employee):
        return self.env['edu.hr.departure'].with_context(active_test=False).sudo().search(
            [('employee_id', '=', employee.id)])

    def _assert_untouched(self, employee):
        employee = employee.sudo().with_context(active_test=False)
        employee.invalidate_recordset()
        self.assertTrue(employee.active)
        self.assertEqual(employee.work_status, 'active')
        self.assertFalse(self._decisions(employee))

    # --- Ca 1: người chỉ thuộc nhóm Phụ trách (không phải Admin), hồ sơ chưa có tài khoản ---
    def test_manager_without_admin_cannot_set_departure_on_accountless_profile(self):
        self.assertFalse(self.manager._edu_is_hr_admin())
        for status in ('resigned', 'retired'):
            employee = self._accountless('DOOR-1-%s' % status)
            with self.assertRaises(AccessError):
                with self.env.cr.savepoint():
                    employee.with_user(self.manager).write(dict(self.departing, work_status=status))
            self._assert_untouched(employee)

    def test_manager_without_admin_cannot_use_sudo_user_context_either(self):
        employee = self._accountless('DOOR-1-SUDO')
        with self.assertRaises(AccessError):
            with self.env.cr.savepoint():
                employee.with_user(self.manager).sudo().write(self.departing)
        self._assert_untouched(employee)

    def test_manager_still_edits_other_fields_and_non_departure_statuses(self):
        employee = self._accountless('DOOR-1-OK')
        employee.with_user(self.manager).write({'work_status': 'on_leave'})
        self.assertEqual(employee.sudo().work_status, 'on_leave')
        self.assertTrue(employee.sudo().active)

    # --- Ca 2: hồ sơ đã có tài khoản ---
    def test_profile_with_account_is_rejected_for_manager(self):
        employee = self.env['hr.employee'].with_user(self.admin).create({
            'name': 'Hồ sơ có tài khoản', 'staff_code': 'DOOR-2', 'is_staff': True, 'user_id': self.plain.id,
        })
        with self.assertRaises(UserError):
            with self.env.cr.savepoint():
                employee.with_user(self.manager).write(self.departing)
        self.assertTrue(self.plain.active)
        self._assert_untouched(employee)

    def test_admin_departure_on_profile_with_account_goes_through_decision_and_locks_account(self):
        employee = self.env['hr.employee'].with_user(self.admin).create({
            'name': 'Hồ sơ có tài khoản 2', 'staff_code': 'DOOR-2B', 'is_staff': True, 'user_id': self.plain.id,
        })
        with freeze_time(st('2026-12-10 03:00:00')):
            employee.with_user(self.admin).write(self.departing)
        decisions = self._decisions(employee)
        self.assertEqual(len(decisions), 1)
        self.assertEqual(decisions.state, 'applied')
        self.assertEqual(decisions.confirmed_by, self.admin)
        self.assertFalse(employee.sudo().active)
        self.assertFalse(self.plain.active)

    # --- Ca 3: ngày hiệu lực tương lai / thiếu ---
    def test_future_or_missing_effective_date_is_rejected_for_manager(self):
        employee = self._accountless('DOOR-3')
        for vals in (dict(self.departing, work_status_date=sd(2026, 12, 20)),
                     dict(self.departing, work_status_date=False)):
            with self.assertRaises(UserError):
                with self.env.cr.savepoint():
                    employee.with_user(self.manager).write(vals)
        self._assert_untouched(employee)

    def test_missing_effective_date_is_rejected_for_admin(self):
        employee = self._accountless('DOOR-3A')
        with self.assertRaises(ValidationError):
            with self.env.cr.savepoint():
                employee.with_user(self.admin).write(dict(self.departing, work_status_date=False))
        self._assert_untouched(employee)

    def test_future_effective_date_for_admin_only_waits_as_confirmed_decision(self):
        """Admin đặt ngày tương lai ngay trên hồ sơ: không nghỉ ngay, chỉ có một quyết định Đã xác nhận chờ hiệu lực."""
        employee = self._accountless('DOOR-3F')
        employee.with_user(self.admin).write(dict(self.departing, work_status_date=sd(2026, 12, 20)))
        employee = employee.sudo()
        self.assertTrue(employee.active)
        self.assertEqual(employee.work_status, 'active')
        decisions = self._decisions(employee)
        self.assertEqual(len(decisions), 1)
        self.assertEqual(decisions.state, 'confirmed')

    def test_missing_reason_is_rejected_for_admin(self):
        employee = self._accountless('DOOR-3B')
        with self.assertRaises(ValidationError):
            with self.env.cr.savepoint():
                employee.with_user(self.admin).write(dict(self.departing, work_status_reason=False))
        self._assert_untouched(employee)

    # --- Ca 4: tạo mới ngay ở trạng thái nghỉ việc ---
    def test_manager_without_admin_cannot_create_profile_in_departure_status(self):
        for status in ('resigned', 'retired'):
            with self.assertRaises(AccessError):
                with self.env.cr.savepoint():
                    self.env['hr.employee'].with_user(self.manager).create(dict(
                        self.departing, work_status=status, name='Tạo mới đã nghỉ %s' % status,
                        staff_code='DOOR-4-%s' % status, is_staff=True))
            self.assertFalse(self.employee('DOOR-4-%s' % status))

    def test_admin_can_create_profile_in_departure_status(self):
        employee = self.env['hr.employee'].with_user(self.admin).create(dict(
            self.departing, name='Tạo mới đã nghỉ', staff_code='DOOR-4-ADMIN', is_staff=True))
        record = self.employee('DOOR-4-ADMIN')
        self.assertEqual(record, employee.sudo())
        self.assertEqual(record.work_status, 'resigned')
        self.assertFalse(record.active)
        self.assertEqual(len(self._decisions(record)), 1)

    def test_manager_can_create_profile_in_active_status(self):
        employee = self.env['hr.employee'].with_user(self.manager).create({
            'name': 'Tạo mới đang công tác', 'staff_code': 'DOOR-4-OK', 'is_staff': True})
        self.assertEqual(employee.sudo().work_status, 'active')
