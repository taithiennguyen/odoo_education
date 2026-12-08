"""Đợt I1 – điểm 1.1: quyết định điều chuyển khóa theo trạng thái (báo cáo 14, mục 1.1).

Quy tắc (giống cách `edu.hr.departure` làm, chỉ khác cổng):
- Nháp: sửa nội dung và xóa được. Các trạng thái khác: khóa mọi trường nghiệp vụ, chỉ cho bổ sung tệp đính kèm.
- `state` và các trường do máy chủ quản lý (ngày áp dụng, phiên bản, bổ nhiệm, lỗi áp dụng, quyết định bị điều chỉnh)
  người dùng không ghi trực tiếp, kể cả khi tạo mới; chỉ đổi qua `action_*` hoặc thao tác hệ thống (`system_operation`).
- Xóa: chỉ Nháp hoặc Đã hủy, với mọi vai kể cả Administrator, sudo và superuser.
"""
from datetime import timedelta
from unittest.mock import patch

from odoo import Command, SUPERUSER_ID
from odoo.exceptions import UserError
from odoo.tests import tagged

from .attachment_common import pdf
from .common import EduHrCase, FROZEN_TODAY, system_operation

DAY = timedelta(days=1)


@tagged('post_install', '-at_install', 'edu_hr')
class TestTransferLock(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.Transfer = env['edu.hr.transfer']
        cls.admin = env.ref('base.user_admin')
        cls.officer = cls._make_user('lock_officer', [env.ref('hr.group_hr_user').id])
        cls.dept_a = env['hr.department'].create({'name': 'Khóa A', 'unit_code': 'LOCK_A'})
        cls.dept_b = env['hr.department'].create({'name': 'Khóa B', 'unit_code': 'LOCK_B'})
        cls.dept_c = env['hr.department'].create({'name': 'Khóa C', 'unit_code': 'LOCK_C'})
        cls.emp = env['hr.employee'].create({
            'name': 'Người bị khóa', 'staff_code': 'LOCK-1', 'work_email': 'lock1@t.vn',
            'is_staff': True, 'department_id': cls.dept_a.id})
        # phiên bản gốc lùi về quá khứ để các quyết định có ngày hiệu lực trong quá khứ làm đổi đơn vị hiện hành
        cls.emp.sudo().current_version_id.date_version = FROZEN_TODAY - 100 * DAY
        # đã áp dụng (qua đường thật: xác nhận rồi áp dụng), nháp, chờ hiệu lực, đã hủy, đã bị thay thế
        cls.applied = cls._decision(FROZEN_TODAY - 5 * DAY, cls.dept_b)
        cls.applied.with_user(cls.manager).action_confirm()
        cls.Transfer._cron_apply_due_transfers()
        cls.draft = cls._decision(FROZEN_TODAY + 10 * DAY, cls.dept_c)
        cls.confirmed = cls._decision(FROZEN_TODAY + 20 * DAY, cls.dept_a)
        cls.confirmed.with_user(cls.manager).action_confirm()
        cls.cancelled = cls._decision(FROZEN_TODAY + 30 * DAY, cls.dept_c)
        cls.cancelled.with_user(cls.manager).action_cancel()
        cls.superseded = cls._decision(FROZEN_TODAY - 40 * DAY, cls.dept_c)
        with system_operation(env):
            cls.superseded.sudo().write({'state': 'superseded'})
        assert [r.state for r in (cls.applied, cls.draft, cls.confirmed, cls.cancelled, cls.superseded)] == [
            'applied', 'draft', 'confirmed', 'cancelled', 'superseded']

    @classmethod
    def _decision(cls, effective, dept, user=None, **extra):
        return cls.Transfer.with_user(user or cls.manager).create(dict({
            'employee_id': cls.emp.id, 'department_to': dept.id, 'effective_date': effective,
            'decision_no': 'QĐ-KHÓA'}, **extra))

    # ---- tiện ích ----
    @property
    def roles(self):
        return (self.manager, self.officer, self.admin)

    def _snapshot(self, record):
        record = record.sudo()
        record.invalidate_recordset()
        return {
            'row': record.read(load=False)[0] if record.exists() else None,
            'all': sorted(self.Transfer.sudo().search([('employee_id', '=', self.emp.id)]).ids),
            'versions': sorted(self.emp.sudo().with_context(active_test=False).version_ids.ids),
            'audit': self.env['edu.hr.audit.log'].sudo().search_count([('employee_id', '=', self.emp.id)]),
        }

    def _refused(self, record, user, func):
        before = self._snapshot(record)
        with self.assertRaises(UserError), self.env.cr.savepoint():
            func(record.with_user(user))
        self.assertEqual(self._snapshot(record), before, 'bị từ chối nhưng dữ liệu vẫn đổi')

    # ---- 1. nội dung khóa khi không còn Nháp ----
    def test_content_is_locked_once_the_decision_is_no_longer_a_draft(self):
        edits = (
            {'note': 'sửa ghi chú'}, {'decision_no': 'QĐ-ĐỔI'}, {'effective_date': FROZEN_TODAY + 3 * DAY},
            {'department_to': self.dept_a.id}, {'transfer_type': 'position'}, {'decision_date': FROZEN_TODAY},
        )
        for record in (self.applied, self.confirmed, self.cancelled, self.superseded):
            for user in self.roles:
                for vals in edits:
                    with self.subTest(state=record.state, user=user.login, vals=sorted(vals)):
                        self._refused(record, user, lambda rec: rec.write(vals))

    def test_the_refusal_message_is_in_vietnamese_and_points_to_the_adjustment(self):
        with self.assertRaises(UserError) as caught, self.env.cr.savepoint():
            self.applied.with_user(self.manager).write({'note': 'x'})
        self.assertIn('Nháp', str(caught.exception))
        self.assertIn('điều chỉnh', str(caught.exception))

    def test_a_draft_stays_editable(self):
        self.draft.with_user(self.manager).write({
            'note': 'sửa', 'decision_no': 'QĐ-MỚI', 'effective_date': FROZEN_TODAY + 11 * DAY,
            'department_to': self.dept_b.id})
        self.assertEqual((self.draft.note, self.draft.decision_no, self.draft.department_to),
                         ('sửa', 'QĐ-MỚI', self.dept_b))
        self.draft.with_user(self.admin).write({'note': 'Admin sửa'})
        self.assertEqual(self.draft.note, 'Admin sửa')

    def test_files_can_still_be_added_to_a_decision_that_is_no_longer_a_draft(self):
        for record in (self.applied, self.confirmed):
            with self.subTest(state=record.state):
                record.with_user(self.manager).write({
                    'attachment_ids': [Command.create({'name': 'bs-%s.pdf' % record.state, 'raw': pdf('bs')})]})
                self.assertIn('bs-%s.pdf' % record.state, record.sudo().attachment_ids.mapped('name'))
                self._refused(record, self.manager, lambda rec: rec.write({
                    'note': 'lẫn nội dung', 'attachment_ids': [Command.create({'name': 'x.pdf', 'raw': pdf('x')})]}))

    # ---- 2. state và trường máy chủ ----
    def test_state_cannot_be_written_directly(self):
        for record in (self.draft, self.confirmed, self.applied, self.cancelled):
            for user in self.roles:
                for target in ('draft', 'confirmed', 'applied', 'cancelled', 'superseded'):
                    if target == record.state:
                        continue
                    with self.subTest(state=record.state, to=target, user=user.login):
                        self._refused(record, user, lambda rec: rec.write({'state': target}))

    def test_server_managed_fields_cannot_be_written_by_users(self):
        for record in (self.draft, self.applied):
            for user in self.roles:
                for vals in ({'applied_date': FROZEN_TODAY}, {'version_id': self.emp.version_ids[:1].id},
                             {'apply_error': 'giả lỗi'}, {'apply_warning': 'giả cảnh báo'},
                             {'reverts_id': self.confirmed.id}, {'appointment_id': False, 'applied_date': False}):
                    with self.subTest(state=record.state, user=user.login, vals=sorted(vals)):
                        self._refused(record, user, lambda rec: rec.write(vals))

    def test_a_user_cannot_create_a_decision_in_a_final_state(self):
        for user in (self.manager, self.admin):
            for vals in ({'state': 'applied'}, {'state': 'confirmed'}, {'state': 'superseded'},
                         {'applied_date': FROZEN_TODAY}, {'version_id': self.emp.version_ids[:1].id},
                         {'apply_error': 'x'}):
                with self.subTest(user=user.login, vals=sorted(vals)):
                    before = self._snapshot(self.draft)
                    with self.assertRaises(UserError), self.env.cr.savepoint():
                        self._decision(FROZEN_TODAY + 50 * DAY, self.dept_b, user=user, **vals)
                    self.assertEqual(self._snapshot(self.draft), before)

    def test_creating_a_draft_and_an_adjustment_decision_still_works(self):
        plain = self._decision(FROZEN_TODAY + 51 * DAY, self.dept_b, state='draft')
        self.assertEqual(plain.state, 'draft')
        # biểu mẫu "Quyết định điều chỉnh" (action_revert) mở với default_reverts_id
        adjust = self._decision(FROZEN_TODAY + 52 * DAY, self.dept_b, reverts_id=self.applied.id)
        self.assertEqual((adjust.state, adjust.reverts_id), ('draft', self.applied))

    # ---- 3. xóa ----
    def test_only_draft_and_cancelled_can_be_deleted_by_any_role(self):
        for record in (self.applied, self.confirmed, self.superseded):
            for user in self.roles:
                with self.subTest(state=record.state, user=user.login):
                    self._refused(record, user, lambda rec: rec.unlink())
            for label, scope in (('sudo', record.sudo()), ('superuser', record.with_user(SUPERUSER_ID))):
                with self.subTest(state=record.state, user=label):
                    self._refused(record, self.admin, lambda rec, scope=scope: scope.unlink())

    def test_the_refusal_covers_the_whole_batch(self):
        before = self._snapshot(self.draft)
        with self.assertRaises(UserError), self.env.cr.savepoint():
            (self.draft | self.applied).with_user(self.admin).unlink()
        self.assertEqual(self._snapshot(self.draft), before)
        self.assertTrue(self.draft.exists() and self.applied.exists())

    def test_draft_and_cancelled_can_be_deleted(self):
        self.draft.with_user(self.manager).unlink()
        self.cancelled.with_user(self.admin).unlink()
        self.assertFalse((self.draft | self.cancelled).exists())
        self.assertTrue((self.applied | self.confirmed | self.superseded).exists())

    def test_an_officer_without_the_transfer_acl_is_refused_even_for_a_draft(self):
        self._refused(self.draft, self.officer, lambda rec: rec.unlink())
        self._refused(self.draft, self.officer, lambda rec: rec.write({'note': 'x'}))

    # ---- 4. các đường hệ thống hợp lệ vẫn chạy ----
    def test_confirm_and_cancel_buttons_still_work(self):
        self.draft.with_user(self.manager).action_confirm()
        self.assertEqual(self.draft.state, 'confirmed')
        self.draft.with_user(self.manager).action_cancel()
        self.assertEqual(self.draft.state, 'cancelled')
        self.confirmed.with_user(self.admin).action_cancel()
        self.assertEqual(self.confirmed.state, 'cancelled')

    def test_confirming_still_needs_a_decision_number(self):
        legacy = self._decision(FROZEN_TODAY + 60 * DAY, self.dept_b)
        with system_operation(self.env):
            legacy.sudo().write({'decision_no': False})
        with self.assertRaises(UserError), self.env.cr.savepoint():
            legacy.with_user(self.manager).action_confirm()
        self.assertEqual(legacy.state, 'draft')

    def test_cron_still_applies_a_due_decision(self):
        due = self._decision(FROZEN_TODAY, self.dept_c)
        due.with_user(self.manager).action_confirm()
        self.assertEqual(self.Transfer._cron_apply_due_transfers(), 1)
        self.assertEqual((due.state, due.applied_date), ('applied', FROZEN_TODAY))
        self.assertTrue(due.version_id)
        self.assertEqual(self.emp.sudo().department_id, self.dept_c)

    def test_manual_apply_button_still_works(self):
        due = self._decision(FROZEN_TODAY - DAY, self.dept_c)
        due.with_user(self.manager).action_confirm()
        due.with_user(self.manager).action_apply()
        self.assertEqual(due.state, 'applied')

    def test_an_adjustment_decision_still_turns_the_original_into_superseded(self):
        action = self.applied.with_user(self.manager).action_revert()
        context = action['context']
        adjust = self._decision(
            FROZEN_TODAY, self.dept_a, reverts_id=context['default_reverts_id'],
            note=context['default_note'])
        adjust.with_user(self.manager).action_confirm()
        adjust.with_user(self.manager).action_apply()
        self.assertEqual((adjust.state, self.applied.state), ('applied', 'superseded'))
        self.assertTrue(self.applied.exists())

    def test_the_supersede_button_still_works(self):
        extra = self._decision(FROZEN_TODAY - 2 * DAY, self.dept_c)
        extra.with_user(self.manager).action_confirm()
        self.Transfer._cron_apply_due_transfers()
        extra.with_user(self.manager).action_supersede()
        self.assertEqual(extra.state, 'superseded')

    def test_a_missing_decision_number_of_a_legacy_row_can_be_filled_in_once(self):
        """Ngoại lệ hẹp cho dòng cũ (trước Đợt D) chưa có số quyết định: chỉ bổ sung đúng số còn trống."""
        with system_operation(self.env):
            legacy = self.Transfer.sudo().create({
                'employee_id': self.emp.id, 'department_to': self.dept_b.id, 'effective_date': FROZEN_TODAY - 90 * DAY,
                'state': 'applied'})
        for user in (self.manager, self.admin):
            with self.subTest(user=user.login):
                self._refused(legacy, user, lambda rec: rec.write({'decision_no': 'QĐ-1', 'note': 'kèm sửa nội dung'}))
                self._refused(legacy, user, lambda rec: rec.write({'department_to': self.dept_a.id}))
        self.assertFalse(legacy.decision_no)
        legacy.with_user(self.manager).write({'decision_no': 'QĐ-BỔ SUNG'})
        self.assertEqual(legacy.decision_no, 'QĐ-BỔ SUNG')
        for user in (self.manager, self.admin):
            self._refused(legacy, user, lambda rec: rec.write({'decision_no': 'QĐ-KHÁC'}))
        self.assertEqual(legacy.decision_no, 'QĐ-BỔ SUNG')

    def test_a_failing_decision_keeps_its_error_and_stays_confirmed(self):
        due = self._decision(FROZEN_TODAY, self.dept_c)
        due.with_user(self.manager).action_confirm()
        with patch.object(type(self.Transfer), '_apply_one', side_effect=UserError('giả lập lỗi áp dụng')):
            self.assertEqual(self.Transfer._cron_apply_due_transfers(), 0)
        self.assertEqual(due.state, 'confirmed')
        self.assertIn('giả lập lỗi áp dụng', due.apply_error)

    def test_a_legacy_row_can_still_be_created_by_the_system(self):
        with system_operation(self.env):
            legacy = self.Transfer.sudo().create({
                'employee_id': self.emp.id, 'department_to': self.dept_b.id, 'effective_date': FROZEN_TODAY - 90 * DAY,
                'state': 'applied', 'applied_date': FROZEN_TODAY - 90 * DAY})
        self.assertEqual(legacy.state, 'applied')

    def test_the_excel_import_never_touches_a_transfer(self):
        self.import_units()
        calls = []
        cls = type(self.Transfer)
        original = {name: getattr(cls, name) for name in ('write', 'create', 'unlink')}

        def spy(name):
            def wrapper(this, *args, **kwargs):
                calls.append(name)
                return original[name](this, *args, **kwargs)
            return wrapper
        with patch.object(cls, 'write', spy('write')), patch.object(cls, 'create', spy('create')), \
                patch.object(cls, 'unlink', spy('unlink')):
            self.run_import('staff', self.sample('nghiem_thu_10_lan1.xlsx'))
            self.run_import('staff', self.sample('nghiem_thu_10_lan1.xlsx'))
        self.assertEqual(calls, [])
