"""Đợt I1 – điểm 6.2: cron nghỉ việc không để một quyết định lỗi chặn các quyết định khác (báo cáo 14, mục 6.2).

Quy tắc:
- Mỗi quyết định chạy trong savepoint riêng; MỌI ngoại lệ (không chỉ UserError/ValidationError) chỉ làm hỏng đúng quyết định đó:
  nó giữ nguyên "Chờ hiệu lực" và mọi thay đổi dở dang của nó bị hoàn lại.
- Lỗi hiện cho Admin trong nhật ký `edu.hr.audit.log` của hồ sơ (không thêm trường mới nên không cần `-u`).
- Log máy chủ chỉ ghi mã quyết định, tên lớp ngoại lệ và các dòng gọi hàm; KHÔNG ghi nội dung ngoại lệ (lỗi cơ sở dữ liệu có
  thể chứa giá trị như mã nhân sự), không ghi tên, email, lý do.
- Chống lặp: một quyết định lỗi chỉ thử lại và ghi lỗi một lần mỗi ngày (Bangkok); nút "Áp dụng" thủ công luôn thử ngay.
"""
from unittest.mock import patch

import psycopg2
from freezegun import freeze_time

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import EduHrCase, sd, st

LOGGER = 'odoo.addons.edu_hr.models.departure'
SECRET = 'Nguyễn Văn Bí Mật'
SECRET_CODE = 'BIMAT-0760'


@tagged('post_install', '-at_install', 'edu_hr')
class TestDepartureCronErrors(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.admin = env.ref('base.user_admin')
        cls.Decision = env['edu.hr.departure'].with_user(cls.admin)
        cls.Employee = env['hr.employee']
        cls.poison = cls._employee(SECRET, SECRET_CODE)
        cls.good_1 = cls._employee('Nhân sự tốt một', 'GOOD-1')
        cls.good_2 = cls._employee('Nhân sự tốt hai', 'GOOD-2')
        cls.decisions = {}
        for employee in (cls.poison, cls.good_1, cls.good_2):       # quyết định lỗi tạo TRƯỚC nên được xử lý trước
            decision = cls.Decision.create({
                'employee_id': employee.id, 'departure_type': 'resigned', 'effective_date': sd(2026, 12, 11),
                'reason': 'Lý do riêng tư của %s' % employee.name})
            decision.action_confirm()
            cls.decisions[employee] = decision

    @classmethod
    def _employee(cls, name, code):
        return cls.env['hr.employee'].create({
            'name': name, 'staff_code': code, 'is_staff': True, 'work_email': '%s@t.vn' % code.lower()})

    # ---- tiện ích ----
    def _failing(self, exception, employee=None, calls=None):
        """Làm riêng quyết định của `employee` (mặc định hồ sơ lỗi) phát sinh `exception` lúc ghi trạng thái."""
        target = (employee or self.poison).id
        original = type(self.Employee)._edu_write_departure

        def fake(this, decision, vals):
            if this.id == target:
                if calls is not None:
                    calls.append(decision.id)
                raise exception
            return original(this, decision, vals)
        return patch.object(type(self.Employee), '_edu_write_departure', fake)

    def _cron(self, when='2026-12-11 01:00:00'):
        with freeze_time(st(when)):
            return self.Decision._cron_apply_due_departures()

    def _errors(self, employee=None):
        return self.env['edu.hr.audit.log'].sudo().search([
            ('employee_id', '=', (employee or self.poison).id), ('field_name', '=like', 'departure.apply_error%')])

    def _status(self, employee):
        employee = employee.sudo().with_context(active_test=False)
        return employee.work_status, employee.active

    def _failure_is_isolated(self, exception):
        with self._failing(exception):
            applied = self._cron()
        self.assertEqual(applied, 2)
        for employee in (self.good_1, self.good_2):
            self.assertEqual(self.decisions[employee].state, 'applied')
            self.assertEqual(self._status(employee), ('resigned', False))
        decision = self.decisions[self.poison]
        self.assertEqual(decision.state, 'confirmed')
        self.assertEqual(self._status(self.poison), ('active', True), 'thay đổi dở dang của quyết định lỗi phải được hoàn lại')

    # ---- một quyết định lỗi không chặn quyết định sau nó ----
    def test_a_runtime_error_does_not_stop_the_decisions_after_it(self):
        self._failure_is_isolated(RuntimeError('lỗi bất ngờ'))

    def test_a_database_integrity_error_does_not_stop_the_decisions_after_it(self):
        self._failure_is_isolated(psycopg2.IntegrityError('duplicate key value violates unique constraint'))

    def test_a_user_error_does_not_stop_the_decisions_after_it(self):
        self._failure_is_isolated(UserError('Tài khoản quản trị được bảo vệ.'))

    def test_without_any_failure_every_due_decision_is_applied_and_nothing_is_reported(self):
        self.assertEqual(self._cron(), 3)
        self.assertEqual({d.state for d in self.decisions.values()}, {'applied'})
        self.assertFalse(self._errors())
        self.assertEqual(self._cron(), 0)

    def test_decisions_not_yet_due_are_left_alone(self):
        self.assertEqual(self._cron('2026-12-10 12:00:00'), 0)
        self.assertEqual({d.state for d in self.decisions.values()}, {'confirmed'})

    # ---- Admin thấy lỗi ----
    def test_the_failure_is_recorded_for_the_admin_in_the_audit_log(self):
        with self._failing(RuntimeError('chi tiết nội bộ')):
            self._cron()
        rows = self._errors()
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows.employee_id, rows.source, rows.staff_code), (self.poison, 'departure', SECRET_CODE))
        self.assertIn('RuntimeError', rows.new_value)
        self.assertIn('Chờ hiệu lực', rows.new_value)
        self.assertNotIn('chi tiết nội bộ', rows.new_value)
        self.assertIn(str(self.decisions[self.poison].id), rows.field_name)

    def test_a_business_refusal_shows_its_own_message_to_the_admin(self):
        with self._failing(UserError('Tài khoản quản trị được bảo vệ.')):
            self._cron()
        self.assertIn('Tài khoản quản trị được bảo vệ.', self._errors().new_value)

    # ---- log máy chủ không chứa dữ liệu cá nhân ----
    def test_the_server_log_has_the_decision_id_and_class_but_no_personal_data(self):
        error = psycopg2.IntegrityError('Key (staff_code)=(%s) already exists. %s' % (SECRET_CODE, SECRET))
        with self.assertLogs(LOGGER, level='ERROR') as logs, self._failing(error):
            self._cron()
        text = '\n'.join(logs.output)
        self.assertIn('id=%s' % self.decisions[self.poison].id, text)
        self.assertIn('IntegrityError', text)
        self.assertIn('_apply_due', text)                    # có các dòng gọi hàm để dò lỗi
        for private in (SECRET, SECRET_CODE, 'bimat-0760', 'Lý do riêng tư', 'already exists', self.poison.work_email):
            self.assertNotIn(private, text)
        self.assertEqual(len(logs.output), 1)

    # ---- chống lặp ----
    def test_a_failing_decision_is_tried_and_reported_once_per_day(self):
        calls = []
        with self._failing(RuntimeError('x'), calls=calls):
            self.assertEqual(self._cron('2026-12-11 01:00:00'), 2)
            self.assertEqual(self._cron('2026-12-11 01:05:00'), 0)
            self.assertEqual(self._cron('2026-12-11 14:00:00'), 0)
        self.assertEqual(len(calls), 1, 'cùng một ngày chỉ thử một lần')
        self.assertEqual(len(self._errors()), 1)

    def test_the_decision_is_tried_again_the_next_day_and_reported_again(self):
        calls = []
        with self._failing(RuntimeError('x'), calls=calls):
            self._cron('2026-12-11 01:00:00')
            self._cron('2026-12-12 01:00:00')
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(self._errors()), 2)

    def test_it_applies_by_itself_once_the_cause_is_gone(self):
        with self._failing(RuntimeError('x')):
            self._cron('2026-12-11 01:00:00')
        self.assertEqual(self._cron('2026-12-12 01:00:00'), 1)           # đã hết lỗi
        self.assertEqual(self.decisions[self.poison].state, 'applied')
        self.assertEqual(self._status(self.poison), ('resigned', False))

    def test_the_apply_button_retries_immediately_and_needs_no_marker_to_be_cleared(self):
        with self._failing(RuntimeError('x')):
            self._cron()
        with freeze_time(st('2026-12-11 02:00:00')):
            self.decisions[self.poison].with_user(self.admin).action_apply()
        self.assertEqual(self.decisions[self.poison].state, 'applied')

    def test_cancelling_a_failing_decision_ends_the_retries(self):
        calls = []
        with self._failing(RuntimeError('x'), calls=calls):
            self._cron('2026-12-11 01:00:00')
            self.decisions[self.poison].with_user(self.admin).action_cancel()
            self._cron('2026-12-12 01:00:00')
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.decisions[self.poison].state, 'cancelled')

    def test_a_failure_one_day_does_not_hide_a_different_decision(self):
        with self._failing(RuntimeError('x')):
            self._cron('2026-12-11 01:00:00')
        self.assertFalse(self._errors(self.good_1))
        self.assertEqual(self.decisions[self.good_1].state, 'applied')
