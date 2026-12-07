"""Chặn xóa cứng hồ sơ nhân sự đã có mã nhân sự.

Căn cứ (đọc DB thật 07/12/2026): hai hồ sơ mã `0001` bị xóa cứng bằng nút "Xóa" chuẩn của Odoo; lõi Odoo khai báo khóa ngoại
`hr_version.employee_id` là ON DELETE SET NULL và `hr.employee.unlink` không xóa version, nên hai `hr_version` thành mồ côi
và hồ sơ mất. Quy tắc: hồ sơ CÓ mã chỉ xóa mềm (Admin) hoặc nghỉ việc/hưu bằng quyết định; hồ sơ KHÔNG mã (tạo nhầm, nháp)
vẫn xóa được và xóa kèm version của chính nó để không để lại bản ghi mồ côi."""
from datetime import date
from unittest.mock import patch

from odoo import SUPERUSER_ID
from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import EduHrCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestHardDeleteGuard(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.admin = env.ref('base.user_admin')
        cls.officer = cls._make_user('guard_officer', [env.ref('hr.group_hr_user').id])
        cls.hr_manager = cls._make_user('guard_hr_manager', [env.ref('hr.group_hr_manager').id])
        cls.coded = env['hr.employee'].create({'name': 'Hồ sơ có mã', 'staff_code': 'GUARD-1', 'is_lecturer': True})
        cls.coded.create_version({'date_version': date(2026, 2, 1)})
        cls.reward = env['edu.hr.reward'].create({
            'employee_id': cls.coded.id, 'reward_type': 'Giấy khen', 'decision_no': 'QĐ-GUARD'})

    def _orphan_versions(self):
        return self.env['hr.version'].with_context(active_test=False).search_count([('employee_id', '=', False)])

    def _snapshot(self, employee):
        employee = employee.sudo()
        versions = self.env['hr.version'].sudo().with_context(active_test=False).search([('employee_id', '=', employee.id)])
        return {
            'exists': bool(employee.exists()), 'active': employee.active, 'write_date': employee.write_date,
            'versions': sorted(versions.ids), 'current_version': employee.current_version_id.id,
            'rewards': self.env['edu.hr.reward'].sudo().search_count([('employee_id', '=', employee.id)]),
            'audit': self.env['edu.hr.audit.log'].sudo().search_count([('employee_id', '=', employee.id)]),
            'orphans': self._orphan_versions(),
        }

    def _assert_refused(self, records, user):
        before = self._snapshot(self.coded)
        with self.assertRaises(UserError) as caught, self.env.cr.savepoint():
            records.with_user(user).unlink()
        return caught.exception, before

    # ---- hồ sơ có mã: bị từ chối với mọi vai ----
    def test_coded_employee_cannot_be_hard_deleted_by_any_role(self):
        for user in (self.manager, self.officer, self.hr_manager, self.admin):
            with self.subTest(user=user.login):
                self.assertTrue(self.coded.with_user(user).has_access('unlink'), 'vai này phải có quyền xóa của Odoo')
                error, before = self._assert_refused(self.coded, user)
                message = str(error)
                self.assertIn('xóa cứng', message)
                self.assertIn('Xóa mềm', message)
                self.assertIn('nghỉ việc/nghỉ hưu', message)
                self.assertIn('GUARD-1', message)
                self.assertEqual(self._snapshot(self.coded), before)
                self.assertTrue(self.reward.exists())

    def test_sudo_and_superuser_are_refused_too(self):
        for label, records in (('sudo', self.coded.sudo()), ('superuser', self.coded.with_user(SUPERUSER_ID))):
            with self.subTest(label=label):
                before = self._snapshot(self.coded)
                with self.assertRaises(UserError), self.env.cr.savepoint():
                    records.unlink()
                self.assertEqual(self._snapshot(self.coded), before)

    def test_refusal_covers_the_whole_batch(self):
        draft = self.env['hr.employee'].create({'name': 'Hồ sơ nháp không mã'})
        before_coded, before_draft = self._snapshot(self.coded), self._snapshot(draft)
        with self.assertRaises(UserError), self.env.cr.savepoint():
            (draft | self.coded).with_user(self.admin).unlink()
        self.assertEqual(self._snapshot(self.coded), before_coded)
        self.assertEqual(self._snapshot(draft), before_draft)

    def test_archived_and_soft_deleted_coded_employee_is_refused_too(self):
        self.coded.with_user(self.admin).action_soft_delete()
        self.assertFalse(self.coded.active)
        before = self._snapshot(self.coded)
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.coded.with_user(self.admin).unlink()
        self.assertEqual(self._snapshot(self.coded), before)

    # ---- các đường hợp lệ vẫn chạy ----
    def test_soft_delete_and_restore_still_work(self):
        before_versions = self._snapshot(self.coded)['versions']
        self.coded.with_user(self.admin).action_soft_delete()
        self.assertFalse(self.coded.active)
        self.assertTrue(self.coded.deleted_at)
        snapshot = self._snapshot(self.coded)
        self.assertTrue(snapshot['exists'])
        self.assertEqual(snapshot['versions'], before_versions)
        self.coded.with_user(self.admin).action_restore()
        self.assertTrue(self.coded.active)

    def test_import_never_deletes_an_employee(self):
        self.run_import('unit', self.sample('du_lieu_don_vi_mau.xlsx'))
        original = type(self.env['hr.employee']).unlink
        with patch.object(type(self.env['hr.employee']), 'unlink', autospec=True, side_effect=original) as spy:
            wizard = self.run_import('staff', self.sample('nghiem_thu_10_lan1.xlsx'))
            self.run_import('staff', self.sample('nghiem_thu_10_lan1.xlsx'))      # nhập lại: cập nhật, không xóa
        self.assertTrue(wizard.line_ids)
        self.assertFalse(spy.called)
        self.assertTrue(self.employee('0760'))

    # ---- hồ sơ chưa có mã: xóa được, không để lại version mồ côi ----
    def test_employee_without_code_can_be_deleted_without_orphan_versions(self):
        for user in (self.manager, self.officer, self.admin):
            with self.subTest(user=user.login):
                draft = self.env['hr.employee'].create({'name': 'Tạo nhầm ' + user.login})
                draft.create_version({'date_version': date(2026, 3, 1)})
                version_ids = self.env['hr.version'].with_context(active_test=False).search(
                    [('employee_id', '=', draft.id)]).ids
                self.assertEqual(len(version_ids), 2)
                orphans = self._orphan_versions()
                draft.with_user(user).unlink()
                self.assertFalse(draft.exists())
                self.assertFalse(self.env['hr.version'].with_context(active_test=False).browse(version_ids).exists())
                self.assertEqual(self._orphan_versions(), orphans)

    def test_other_employees_are_untouched_by_a_draft_deletion(self):
        before = self._snapshot(self.coded)
        draft = self.env['hr.employee'].create({'name': 'Tạo nhầm khác'})
        draft.with_user(self.manager).unlink()
        self.assertEqual(self._snapshot(self.coded), before)
