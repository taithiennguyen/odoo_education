from datetime import date, datetime

from freezegun import freeze_time

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import EduHrCase, sd, sdt, st


@tagged('post_install', '-at_install', 'edu_hr')
class TestDeparture(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.employee = cls.env['hr.employee'].create({
            'name': 'Nhân sự kiểm tra nghỉ việc', 'staff_code': 'DEP-TEST', 'is_staff': True,
            'user_id': cls.plain.id,
        })
        cls.decisions = cls.env['edu.hr.departure'].with_user(cls.admin)

    def _decision(self, effective_date, departure_type='resigned', employee=None):
        return self.decisions.create({
            'employee_id': (employee or self.employee).id,
            'departure_type': departure_type,
            'effective_date': effective_date,
            'reason': 'Kết thúc công tác theo quyết định',
        })

    def test_departure_at_bangkok_effective_date_ends_session_and_keeps_history(self):
        cron = self.env.ref('edu_hr.ir_cron_edu_hr_apply_departures')
        employee = self.employee.with_user(self.admin)
        employee.write({'work_status': 'on_leave'})
        self.assertTrue(employee.active)
        self.assertTrue(self.plain.active)
        sid = 'edu_hr_departure_test_session'
        token = self.plain._compute_session_token(sid)

        effective = sd(2026, 12, 2)
        with freeze_time(st('2026-12-01 16:59:59')):
            decision = self._decision(effective)
            decision.action_confirm()
            self.assertEqual(decision.state, 'confirmed')
            self.assertTrue(self.env['ir.cron.trigger'].search_count([
                ('cron_id', '=', cron.id), ('call_at', '=', sdt(2026, 12, 1, 17)),
            ]))
            self.assertEqual(self.decisions._cron_apply_due_departures(), 0)
            self.assertEqual(employee.work_status, 'on_leave')
            self.assertTrue(employee.active)
            self.assertEqual(self.plain._compute_session_token(sid), token)

        with freeze_time(st('2026-12-01 17:00:00')):
            self.assertEqual(self.decisions._cron_apply_due_departures(), 1)
            self.assertEqual(self.decisions._cron_apply_due_departures(), 0)
            self.assertEqual(decision.state, 'applied')
            self.assertEqual(decision.revoked_user_id, self.plain)
            self.assertFalse(employee.active)
            self.assertEqual(employee.work_status, 'resigned')
            self.assertEqual(employee.user_id, self.plain)
            self.assertFalse(self.plain.active)
            self.assertEqual(self.plain.edu_hr_account_state, 'disable')
            self.assertNotEqual(self.plain._compute_session_token(sid), token)
            logs = self.env['edu.hr.status.log'].search([
                ('employee_id', '=', employee.id), ('status_to', '=', 'resigned'),
            ])
            self.assertEqual(len(logs), 1)
            self.assertEqual(logs.effective_date, effective)
            self.assertEqual(logs.user_id, self.admin)
            with self.assertRaises(UserError):
                decision.action_cancel()

    def test_pending_retirement_can_be_cancelled_and_replaced(self):
        with freeze_time(st('2026-12-01 09:00:00')):
            due = sd(2026, 12, 3)
            first = self._decision(due, 'retired')
            first.action_confirm()
            replacement = self._decision(due, 'retired')
            with self.assertRaises(UserError):
                replacement.action_confirm()
            with self.assertRaises(UserError):
                first.write({'effective_date': sd(2026, 12, 4)})
            first.action_cancel()
            replacement.action_confirm()
        with freeze_time(st('2026-12-03 08:00:00')):
            replacement.action_apply()
            self.assertEqual(first.state, 'cancelled')
            self.assertEqual(replacement.state, 'applied')
            self.assertEqual(self.employee.work_status, 'retired')
            self.assertEqual(self.employee.departure_reason_id, self.env.ref('hr.departure_retired'))
            self.assertFalse(self.plain.active)

    def test_historical_departure_can_be_confirmed_today(self):
        with freeze_time(st('2026-12-01 09:00:00')):
            decision = self._decision(sd(2026, 11, 29))
            decision.action_confirm()
            self.assertEqual(decision.state, 'applied')
            self.assertEqual(self.employee.departure_date, sd(2026, 11, 29))
            self.assertFalse(self.plain.active)

    def test_direct_write_and_forged_decision_state_cannot_bypass_confirmation(self):
        vals = {
            'employee_id': self.employee.id, 'departure_type': 'resigned',
            'effective_date': self.decisions._today(), 'reason': 'Lý do',
        }
        with self.assertRaises(AccessError):
            self.decisions.with_user(self.manager).create(vals)
        with self.assertRaises(AccessError):
            self.decisions.create(dict(vals, state='applied'))
        draft = self.decisions.with_context(default_state='applied').create(vals)
        self.assertEqual(draft.state, 'draft')
        with self.assertRaises(AccessError):
            draft.with_user(self.manager).action_confirm()
        with self.assertRaises(UserError):
            self.employee.with_user(self.manager).with_context(confirmed_departure=True).write({
                'work_status': 'resigned', 'work_status_date': vals['effective_date'],
                'work_status_reason': 'Lý do',
            })
        self.assertTrue(self.plain.active)

    def test_admin_status_save_creates_one_applied_departure(self):
        employee = self.employee.with_user(self.admin)
        with freeze_time(st('2026-12-01 09:00:00')):
            values = {
                'work_status': 'resigned', 'work_status_date': sd(2026, 12, 1),
                'work_status_reason': 'Kết thúc công tác',
            }
            employee.write(values)
            employee.write(values)
        decision = self.decisions.search([('employee_id', '=', employee.id)])
        self.assertEqual(len(decision), 1)
        self.assertEqual((decision.state, decision.departure_type), ('applied', 'resigned'))
        self.assertEqual(decision.confirmed_by, self.admin)
        self.assertEqual(decision.status_log_id.employee_id, employee)
        self.assertEqual(decision.recorded_by, self.admin)
        self.assertFalse(employee.active)
        self.assertFalse(self.plain.active)

    def test_future_profile_status_save_creates_pending_departure(self):
        employee = self.employee.with_user(self.admin)
        with freeze_time(st('2026-12-01 09:00:00')):
            employee.write({
                'work_status': 'retired', 'work_status_date': sd(2026, 12, 2),
                'work_status_reason': 'Đủ tuổi nghỉ hưu',
            })
            decision = self.decisions.search([('employee_id', '=', employee.id)])
            self.assertEqual(decision.state, 'confirmed')
            self.assertEqual(employee.work_status, 'active')
            self.assertTrue(employee.active)
            self.assertTrue(self.plain.active)
        with freeze_time(st('2026-12-02 09:00:00')):
            self.assertEqual(self.decisions._cron_apply_due_departures(), 1)
        self.assertEqual(decision.state, 'applied')
        self.assertEqual(decision.status_log_id.status_to, 'retired')
        self.assertFalse(self.plain.active)

    def test_backfill_reuses_decisions_and_keeps_historical_account_state(self):
        with freeze_time(st('2026-12-01 09:00:00')):
            decision = self._decision(sd(2026, 12, 1))
            decision.action_confirm()
            log_model = self.env['edu.hr.status.log'].sudo()
            applied_log = decision.status_log_id
            decision._link_status_log(log_model.browse())

            another_user = self._make_user('departure_history_only', [self.env.ref('base.group_user').id])
            another = self.env['hr.employee'].create({
                'name': 'Nhân sự có lịch sử cũ', 'staff_code': 'DEP-LEGACY', 'is_staff': True,
                'user_id': another_user.id,
            })
            historical_log = log_model.create({
                'employee_id': another.id,
                'status_from': 'active', 'status_to': 'retired',
                'effective_date': sd(2026, 11, 28), 'reason': 'Lịch sử nghỉ hưu đã ghi nhận',
                'user_id': self.manager.id,
            })
            self.decisions._backfill_departure_status_logs()
            self.decisions._backfill_departure_status_logs()
        self.assertEqual(decision.status_log_id, applied_log)
        existing = self.decisions.search([('employee_id', '=', another.id)])
        self.assertEqual(len(existing), 1)
        self.assertEqual(existing.state, 'applied')
        self.assertEqual(existing.status_log_id, historical_log)
        self.assertEqual(existing.recorded_by, self.manager)
        self.assertFalse(existing.confirmed_by)
        self.assertTrue(another.active)
        self.assertTrue(another_user.active)

    def test_system_administrator_cannot_be_offboarded(self):
        employee = self.admin.employee_id
        if not employee:
            employee = self.env['hr.employee'].create({
                'name': 'Quản trị thử', 'user_id': self.admin.id,
            })
        employee.write({'staff_code': 'DEP-SYSTEM', 'is_staff': True})
        decision = self._decision(self.decisions._today(), employee=employee)
        with self.assertRaises(UserError):
            decision.action_confirm()
        self.assertEqual(decision.state, 'draft')
        self.assertTrue(self.admin.active)

    # ------------------------------------------------------------------
    # Đợt C: tài khoản chuyển sang Disable; ca bảo vệ vẫn áp dụng quyết định nhưng bỏ qua khóa
    # ------------------------------------------------------------------
    def test_on_leave_keeps_account_active(self):
        self.employee.with_user(self.admin).write({'work_status': 'on_leave'})
        self.assertTrue(self.plain.active)
        self.assertEqual(self.plain.edu_hr_account_state, 'active')

    def test_departure_turns_already_inactive_account_into_disable(self):
        self.plain.write({'active': False})
        self.assertEqual(self.plain.edu_hr_account_state, 'inactive')
        with freeze_time(st('2026-12-01 09:00:00')):
            decision = self._decision(sd(2026, 12, 1))
            decision.action_confirm()
        self.assertEqual(decision.state, 'applied')
        self.assertEqual(self.plain.edu_hr_account_state, 'disable')
        self.assertFalse(self.plain.active)
        self.assertFalse(decision.revoked_user_id)      # không khóa thêm gì: đã khóa từ trước
        self.assertFalse(decision.account_note)

    def test_last_hr_manager_departure_applies_but_skips_lock_and_reports(self):
        employee = self.env['hr.employee'].create({
            'name': 'Phụ trách cuối nghỉ việc', 'staff_code': 'DEP-LASTHR', 'is_staff': True,
            'user_id': self.manager.id,
        })
        with freeze_time(st('2026-12-01 09:00:00')):
            decision = self._decision(sd(2026, 12, 2), employee=employee)
            decision.action_confirm()
        # Trước ngày hiệu lực, chỉ còn đúng một người Phụ trách nhân sự đang hoạt động.
        group = self.env.ref('edu_hr.group_edu_hr_manager')
        self.env['res.users'].with_context(active_test=False).search([
            ('group_ids', 'in', group.id), ('id', '!=', self.manager.id),
        ]).write({'group_ids': [Command.unlink(group.id)]})
        with freeze_time(st('2026-12-02 09:00:00')):
            self.assertEqual(self.decisions._cron_apply_due_departures(), 1)
            self.assertEqual(self.decisions._cron_apply_due_departures(), 0)   # chạy lặp không báo thêm
        self.assertEqual(decision.state, 'applied')
        self.assertEqual(employee.work_status, 'resigned')
        self.assertFalse(employee.active)
        # Tài khoản KHÔNG bị khóa
        self.assertTrue(self.manager.active)
        self.assertEqual(self.manager.edu_hr_account_state, 'active')
        self.assertFalse(decision.revoked_user_id)
        # Báo cho Phụ trách: ghi chú trên quyết định, nhật ký (đúng một dòng) và chatter của hồ sơ
        self.assertIn('Phụ trách nhân sự', decision.account_note)
        log = self.env['edu.hr.audit.log'].search([
            ('employee_id', '=', employee.id), ('field_name', '=', 'user.edu_hr_account_state'),
        ])
        self.assertEqual(len(log), 1)
        self.assertIn('Không khóa', log.new_value)
        self.assertIn('không khóa', ' '.join(employee.message_ids.mapped('body')).lower())
