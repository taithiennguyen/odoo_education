from datetime import date
from unittest.mock import patch

from freezegun import freeze_time
from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import EduHrCase, system_operation, sd, st

NOW = st('2026-12-10 03:00:00')        # 10:00 ngày 10/12/2026 giờ Bangkok
D10 = sd(2026, 12, 10)


@tagged('post_install', '-at_install', 'edu_hr')
class TestTransferDotE(EduHrCase):
    """Đợt E: điều chuyển có loại (đơn vị / lên chức vụ), số quyết định, 5 trạng thái, áp dụng lặp an toàn."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.dept_a = env['hr.department'].create({'name': 'ĐV E-A', 'unit_code': 'TE_A'})
        cls.dept_b = env['hr.department'].create({'name': 'ĐV E-B', 'unit_code': 'TE_B'})
        cls.pos_head = env['edu.hr.position'].create({'name': 'Trưởng bộ môn E', 'permission_hint': 'truong_don_vi'})
        cls.pos_deputy = env['edu.hr.position'].create({'name': 'Phó bộ môn E'})
        cls.pos_plain = env['edu.hr.position'].create({'name': 'Chuyên môn E'})
        cls.emp = env['hr.employee'].create({
            'name': 'Giảng viên Đợt E', 'staff_code': 'TE-1', 'is_lecturer': True,
            'department_id': cls.dept_a.id, 'position_id': cls.pos_deputy.id,
        })
        cls.emp2 = env['hr.employee'].create({
            'name': 'Giảng viên Đợt E hai', 'staff_code': 'TE-2', 'is_lecturer': True,
            'department_id': cls.dept_a.id,
        })
        cls.Transfer = env['edu.hr.transfer']

    def _vals(self, **extra):
        vals = {'employee_id': self.emp.id, 'effective_date': D10, 'decision_no': 'QĐ-E1'}
        vals.update(extra)
        return vals

    def _transfer(self, confirm=True, **extra):
        rec = self.Transfer.with_user(self.manager).create(self._vals(**extra))
        if confirm:
            rec.with_user(self.manager).action_confirm()
        return rec

    def _appointments(self, emp=None):
        return self.env['edu.hr.appointment'].with_context(active_test=False).search(
            [('employee_id', '=', (emp or self.emp).id)])

    # ---------------- loại điều chuyển ----------------
    def test_default_type_is_unit_and_requires_destination(self):
        rec = self.Transfer.with_user(self.manager).create(self._vals(department_to=self.dept_b.id))
        self.assertEqual(rec.transfer_type, 'unit')
        with self.assertRaises(ValidationError):
            self.Transfer.with_user(self.manager).create(self._vals(effective_date=sd(2026, 12, 11)))

    def test_position_type_requires_new_position(self):
        with self.assertRaises(ValidationError):
            self.Transfer.with_user(self.manager).create(self._vals(transfer_type='position'))

    def test_unit_transfer_rejects_same_unit_but_position_transfer_allows_it(self):
        with self.assertRaises(ValidationError):
            self._transfer(department_to=self.dept_a.id)
        rec = self._transfer(transfer_type='position', position_to_id=self.pos_head.id)
        self.assertEqual(rec.state, 'confirmed')

    @freeze_time(NOW)
    def test_position_promotion_in_same_unit_records_appointment_and_position_only(self):
        versions = len(self.emp.sudo().version_ids)
        rec = self._transfer(transfer_type='position', position_to_id=self.pos_head.id,
                             decision_date=sd(2026, 12, 9))
        self.assertEqual(self.Transfer._cron_apply_due_transfers(), 1)
        self.assertEqual(rec.state, 'applied')
        self.assertFalse(rec.version_id)                                   # đơn vị không đổi: không mở version mới
        self.assertEqual(len(self.emp.sudo().version_ids), versions)
        self.assertEqual(self.emp.sudo().position_id, self.pos_head)
        appointment = self._appointments()
        self.assertEqual(len(appointment), 1)
        self.assertEqual(rec.appointment_id, appointment)
        self.assertEqual((appointment.department_id, appointment.position_id, appointment.date_from,
                          appointment.decision_no, appointment.date),
                         (self.dept_a, self.pos_head, D10, 'QĐ-E1', sd(2026, 12, 9)))
        self.assertEqual(rec.position_from_id, self.pos_deputy)

    @freeze_time(NOW)
    def test_position_promotion_to_other_unit_also_opens_version(self):
        rec = self._transfer(transfer_type='position', position_to_id=self.pos_head.id,
                             department_to=self.dept_b.id)
        self.Transfer._cron_apply_due_transfers()
        self.assertEqual(rec.state, 'applied')
        self.assertTrue(rec.version_id)
        self.assertEqual(self.emp.sudo().department_id, self.dept_b)
        self.assertEqual(rec.appointment_id.department_id, self.dept_b)
        self.assertEqual(self.emp.sudo().position_id, self.pos_head)

    @freeze_time(NOW)
    def test_apply_is_idempotent_and_reuses_existing_appointment(self):
        existing = self.env['edu.hr.appointment'].create({
            'employee_id': self.emp.id, 'department_id': self.dept_a.id, 'position_id': self.pos_head.id,
            'date_from': D10, 'decision_no': 'QĐ-CŨ'})
        rec = self._transfer(transfer_type='position', position_to_id=self.pos_head.id)
        self.Transfer._cron_apply_due_transfers()
        self.Transfer._cron_apply_due_transfers()
        self.assertEqual(rec.appointment_id, existing)
        self.assertEqual(len(self._appointments()), 1)

    @freeze_time(NOW)
    def test_old_open_appointment_is_closed_only_when_exactly_one(self):
        old = self.env['edu.hr.appointment'].create({
            'employee_id': self.emp.id, 'department_id': self.dept_a.id, 'position_id': self.pos_deputy.id,
            'date_from': date(2025, 1, 1), 'decision_no': 'QĐ-0'})
        rec = self._transfer(transfer_type='position', position_to_id=self.pos_head.id)
        self.Transfer._cron_apply_due_transfers()
        self.assertEqual(old.date_to, sd(2026, 12, 9))                  # hiệu lực − 1 ngày
        self.assertEqual(rec.closed_appointment_id, old)
        self.assertFalse(rec.apply_warning)

    @freeze_time(NOW)
    def test_more_than_one_open_appointment_is_left_alone_with_warning(self):
        Appointment = self.env['edu.hr.appointment']
        first = Appointment.create({'employee_id': self.emp2.id, 'department_id': self.dept_a.id,
                                    'position_id': self.pos_deputy.id, 'date_from': date(2024, 1, 1),
                                    'decision_no': 'QĐ-1'})
        second = Appointment.create({'employee_id': self.emp2.id, 'department_id': self.dept_a.id,
                                     'position_id': self.pos_plain.id, 'date_from': date(2025, 1, 1),
                                     'decision_no': 'QĐ-2'})
        rec = self._transfer(employee_id=self.emp2.id, transfer_type='position', position_to_id=self.pos_head.id)
        self.Transfer._cron_apply_due_transfers()
        self.assertEqual(rec.state, 'applied')
        self.assertFalse(first.date_to or second.date_to)
        self.assertFalse(rec.closed_appointment_id)
        self.assertTrue(rec.apply_warning)
        self.assertTrue(self.env['edu.hr.audit.log'].search_count([
            ('employee_id', '=', self.emp2.id), ('source', '=', 'transfer')]))

    @freeze_time(NOW)
    def test_older_position_transfer_does_not_overwrite_newer_position(self):
        newer = self._transfer(transfer_type='position', position_to_id=self.pos_head.id,
                               effective_date=D10, decision_no='QĐ-NEW')
        self.Transfer._cron_apply_due_transfers()
        older = self._transfer(transfer_type='position', position_to_id=self.pos_plain.id,
                               effective_date=sd(2026, 12, 1), decision_no='QĐ-OLD')
        self.Transfer._cron_apply_due_transfers()
        self.assertEqual((newer.state, older.state), ('applied', 'applied'))
        self.assertEqual(self.emp.sudo().position_id, self.pos_head)

    def test_permission_notice_does_not_grant_anything_before_the_decision_is_applied(self):
        grants = self.env['edu.hr.scope.grant']
        before = grants.search_count([])
        rec = self.Transfer.with_user(self.manager).create(self._vals(
            transfer_type='position', position_to_id=self.pos_head.id))
        self.assertIn('tự cấp', rec.permission_notice)             # Đợt I4: nói đúng việc sắp xảy ra
        self.assertNotIn('KHÔNG tự cấp', rec.permission_notice)
        rec.with_user(self.manager).action_confirm()
        self.assertEqual(grants.search_count([]), before)          # xác nhận chưa cấp gì; chỉ áp dụng mới cấp
        plain = self.Transfer.with_user(self.manager).create(self._vals(
            effective_date=sd(2026, 12, 20), transfer_type='position', position_to_id=self.pos_plain.id))
        self.assertFalse(plain.permission_notice)

    # ---------------- 5 trạng thái ----------------
    @freeze_time(NOW)
    def test_five_states_flow(self):
        values = [s for s, _label in self.Transfer._fields['state'].selection]
        self.assertEqual(values, ['draft', 'confirmed', 'applied', 'cancelled', 'superseded'])
        rec = self.Transfer.with_user(self.manager).create(self._vals(department_to=self.dept_b.id))
        self.assertEqual(rec.state, 'draft')
        rec.with_user(self.manager).action_cancel()
        self.assertEqual(rec.state, 'cancelled')

    @freeze_time(NOW)
    def test_applying_adjusting_decision_marks_original_superseded(self):
        original = self._transfer(department_to=self.dept_b.id)
        self.Transfer._cron_apply_due_transfers()
        self.assertEqual(original.state, 'applied')
        action = original.with_user(self.manager).action_revert()
        ctx = action['context']
        adjust = self.Transfer.with_user(self.manager).create(self._vals(
            department_to=ctx['default_department_to'], reverts_id=ctx['default_reverts_id'],
            effective_date=sd(2026, 12, 11), decision_no='QĐ-E2'))
        adjust.with_user(self.manager).action_confirm()
        self.assertEqual(original.state, 'applied')                      # chưa tới hạn: chưa thay thế
        with freeze_time(st('2026-12-11 03:00:00')):
            self.Transfer._cron_apply_due_transfers()
            self.assertEqual(adjust.state, 'applied')
            self.assertEqual(original.state, 'superseded')
            self.assertEqual(self.emp.sudo().department_id, self.dept_a)
            self.assertTrue(original.exists())

    @freeze_time(NOW)
    def test_cancelled_or_superseded_transfer_does_not_block_same_date(self):
        first = self.Transfer.with_user(self.manager).create(self._vals(department_to=self.dept_b.id))
        first.with_user(self.manager).action_cancel()
        self.env.flush_all()
        again = self.Transfer.with_user(self.manager).create(self._vals(department_to=self.dept_b.id))
        self.assertEqual(again.state, 'draft')
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self.Transfer.with_user(self.manager).create(self._vals(department_to=self.dept_b.id))

    # ---------------- số quyết định ----------------
    def test_decision_no_required_when_user_creates_or_edits(self):
        with self.assertRaises(ValidationError):
            self.Transfer.with_user(self.manager).create(self._vals(department_to=self.dept_b.id, decision_no=' '))
        rec = self.Transfer.with_user(self.manager).create(self._vals(department_to=self.dept_b.id))
        with self.assertRaises(ValidationError):
            rec.with_user(self.manager).write({'decision_no': False})

    def _legacy_transfer(self, state='applied', **extra):
        """Dòng cũ không có số quyết định (như điều chuyển id 1 trên dữ liệu thật)."""
        with system_operation(self.env):
            rec = self.Transfer.sudo().create({
                'employee_id': self.emp.id, 'department_to': self.dept_b.id, 'effective_date': D10,
                **extra})
        self.env.flush_all()
        self.env.cr.execute('UPDATE edu_hr_transfer SET state = %s WHERE id = %s', [state, rec.id])
        self.env.invalidate_all()
        return rec

    def test_legacy_row_without_number_stays_readable_and_user_edit_requires_number(self):
        legacy = self._legacy_transfer()
        self.assertFalse(legacy.decision_no)
        self.assertEqual(legacy.with_user(self.manager).state, 'applied')
        # Đợt I1: dòng đã áp dụng bị khóa nội dung; chỉ bổ sung được đúng số quyết định còn trống, và phải có giá trị.
        with self.assertRaises(UserError):
            legacy.with_user(self.manager).write({'note': 'Người dùng sửa dòng cũ'})
        with self.assertRaises(ValidationError):
            legacy.with_user(self.manager).write({'decision_no': ' '})
        legacy.with_user(self.manager).write({'decision_no': 'QĐ-BỔ SUNG'})
        self.assertEqual(legacy.decision_no, 'QĐ-BỔ SUNG')
        with self.assertRaises(UserError):                               # có số rồi thì không đổi được nữa
            legacy.with_user(self.manager).write({'decision_no': 'QĐ-KHÁC'})

    @freeze_time(NOW)
    def test_system_apply_is_not_blocked_by_missing_number(self):
        legacy = self._legacy_transfer(state='confirmed')
        self.assertEqual(self.Transfer._cron_apply_due_transfers(), 1)
        self.assertEqual(legacy.state, 'applied')
        self.assertFalse(legacy.apply_error)
        self.assertFalse(legacy.decision_no)                              # không bịa số quyết định

    @freeze_time(NOW)
    def test_system_supersede_is_not_blocked_by_missing_number_on_row_one_like(self):
        legacy = self._legacy_transfer(state='applied', effective_date=sd(2026, 12, 1))
        self.emp.sudo().write({'department_id': self.dept_b.id})            # đơn vị hiện hành của hồ sơ là ĐV B
        adjust = self.Transfer.with_user(self.manager).create(self._vals(
            department_to=self.dept_a.id, reverts_id=legacy.id, effective_date=D10, decision_no='QĐ-ĐC'))
        adjust.with_user(self.manager).action_confirm()
        self.Transfer._cron_apply_due_transfers()
        self.assertEqual(adjust.state, 'applied')
        self.assertEqual(legacy.state, 'superseded')
        self.assertFalse(legacy.decision_no)

    @freeze_time(NOW)
    def test_system_closing_of_old_appointment_is_not_blocked_by_missing_number(self):
        with system_operation(self.env):
            old = self.env['edu.hr.appointment'].sudo().create({
                'employee_id': self.emp.id, 'department_id': self.dept_a.id,
                'position_id': self.pos_deputy.id, 'date_from': date(2025, 1, 1)})
        self.assertFalse(old.decision_no)
        self._transfer(transfer_type='position', position_to_id=self.pos_head.id)
        self.Transfer._cron_apply_due_transfers()
        self.assertEqual(old.date_to, sd(2026, 12, 9))
        self.assertFalse(old.decision_no)

    def test_client_context_cannot_bypass_decision_number(self):
        with self.assertRaises(ValidationError):
            self.Transfer.with_user(self.manager).with_context(
                edu_hr_system_op=True, edu_hr_system_write=True).create(
                self._vals(department_to=self.dept_b.id, decision_no=False))

    # ---------------- cron an toàn từng bản ghi ----------------
    @freeze_time(NOW)
    def test_one_failing_record_does_not_block_the_batch(self):
        bad = self._transfer(department_to=self.dept_b.id)
        good = self._transfer(employee_id=self.emp2.id, department_to=self.dept_b.id)
        bad_id = bad.id
        original = type(self.Transfer)._apply_one

        def fake(rec, today):
            if rec.id == bad_id:
                raise UserError('Lỗi giả lập khi áp dụng')
            return original(rec, today)

        with mute_logger('odoo.addons.edu_hr.models.transfer'),                 patch.object(type(self.Transfer), '_apply_one', fake):
            applied = self.Transfer._cron_apply_due_transfers()
        self.assertEqual(applied, 1)
        self.assertEqual(good.state, 'applied')
        self.assertEqual(bad.state, 'confirmed')
        self.assertIn('Lỗi giả lập', bad.apply_error)
        self.assertEqual(self.Transfer._cron_apply_due_transfers(), 1)    # lần sau thử lại và thành công
        self.assertFalse(bad.apply_error)

    # ---------------- ngày hiệu lực theo Bangkok, cron 5 phút ----------------
    def test_transfer_effective_on_bangkok_day_applies_at_bangkok_midnight(self):
        rec = self._transfer(department_to=self.dept_b.id, effective_date=sd(2026, 12, 2))
        with freeze_time(st('2026-12-01 16:59:59')):                         # 23:59:59 ngày 1 giờ Bangkok
            self.assertEqual(self.Transfer._cron_apply_due_transfers(), 0)
            self.assertEqual(rec.state, 'confirmed')
        with freeze_time(st('2026-12-01 17:00:00')):                         # 00:00 ngày 2 giờ Bangkok
            self.assertEqual(self.Transfer._cron_apply_due_transfers(), 1)
            self.assertEqual(rec.state, 'applied')

    def test_crons_run_every_five_minutes_as_system(self):
        for xml_id in ('edu_hr.ir_cron_edu_hr_apply_transfers', 'edu_hr.ir_cron_edu_hr_sync_concurrent'):
            cron = self.env.ref(xml_id)
            self.assertEqual((cron.interval_number, cron.interval_type), (5, 'minutes'), xml_id)
            self.assertTrue(cron.active)

    # ---------------- xung đột với kiêm nhiệm ----------------
    def _post(self, **extra):
        vals = {'employee_id': self.emp.id, 'department_id': self.dept_b.id, 'date_from': D10,
                'position_id': self.pos_plain.id, 'decision_no': 'QĐ-KN'}
        vals.update(extra)
        return self.env['edu.hr.concurrent.post'].with_user(self.manager).create(vals)

    def test_confirm_blocked_when_destination_has_running_or_pending_post(self):
        self._post()
        rec = self.Transfer.with_user(self.manager).create(self._vals(department_to=self.dept_b.id))
        with self.assertRaises(UserError):
            rec.with_user(self.manager).action_confirm()
        self.assertEqual(rec.state, 'draft')

    def test_confirm_allowed_when_post_ended_before_effective_date(self):
        self._post(date_from=date(2024, 1, 1), date_to=date(2024, 12, 31))
        rec = self.Transfer.with_user(self.manager).create(self._vals(department_to=self.dept_b.id))
        rec.with_user(self.manager).action_confirm()
        self.assertEqual(rec.state, 'confirmed')

    def test_creating_post_at_pending_transfer_destination_is_blocked(self):
        self._transfer(department_to=self.dept_b.id)
        with self.assertRaises(ValidationError):
            self._post()

    @freeze_time(NOW)
    def test_apply_rechecks_conflict_and_records_error_without_applying(self):
        rec = self._transfer(department_to=self.dept_b.id)
        self.env.flush_all()
        self.env.cr.execute(
            "INSERT INTO edu_hr_concurrent_post (employee_id, department_id, date_from, position_id, state)"
            " VALUES (%s, %s, %s, %s, 'running')", [self.emp.id, self.dept_b.id, D10, self.pos_plain.id])
        self.env.invalidate_all()
        with mute_logger('odoo.addons.edu_hr.models.transfer'):
            self.assertEqual(self.Transfer._cron_apply_due_transfers(), 0)
        self.assertEqual(rec.state, 'confirmed')
        self.assertTrue(rec.apply_error)
        self.assertEqual(self.emp.sudo().department_id, self.dept_a)

    # ---------------- quyền ----------------
    def test_plain_user_cannot_create_position_transfer(self):
        with self.assertRaises(AccessError):
            self.Transfer.with_user(self.plain).create(self._vals(
                transfer_type='position', position_to_id=self.pos_head.id))
