from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import EduHrCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestTransfer(EduHrCase):
    """Điều chuyển: ngày hiệu lực, áp dụng idempotent, không đổi hiện tại sớm."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.dept_a = env['hr.department'].create({'name': 'ĐV A', 'unit_code': 'TRF_A'})
        cls.dept_b = env['hr.department'].create({'name': 'ĐV B', 'unit_code': 'TRF_B'})
        cls.emp = env['hr.employee'].create({
            'name': 'Người Điều Chuyển', 'staff_code': '9700', 'work_email': 'dc@t.vn',
            'is_staff': True, 'department_id': cls.dept_a.id,
        })

    def _transfer(self, date, dept=None):
        rec = self.env['edu.hr.transfer'].with_user(self.manager).create({
            'employee_id': self.emp.id,
            'department_to': (dept or self.dept_b).id,
            'effective_date': date,
            'decision_no': 'QĐ-T',
        })
        rec.with_user(self.manager).action_confirm()
        return rec

    def test_future_transfer_does_not_change_current_department(self):
        self._transfer('2099-01-01')
        self.env['edu.hr.transfer']._cron_apply_due_transfers()
        self.assertEqual(self.emp.sudo().department_id, self.dept_a)
        self.assertEqual(
            self.env['edu.hr.transfer'].search([('employee_id', '=', self.emp.id)]).state,
            'confirmed')

    def test_due_transfer_creates_version_and_applies(self):
        self._transfer(fields.Date.today())
        count = self.env['edu.hr.transfer']._cron_apply_due_transfers()
        self.assertEqual(count, 1)
        rec = self.env['edu.hr.transfer'].search([('employee_id', '=', self.emp.id)])
        self.assertEqual(rec.state, 'applied')
        self.assertTrue(rec.version_id)
        self.assertEqual(self.emp.sudo().department_id, self.dept_b)
        self.assertEqual(rec.department_from, self.dept_a)

    def test_cron_is_idempotent(self):
        self._transfer(fields.Date.today())
        self.env['edu.hr.transfer']._cron_apply_due_transfers()
        versions = self.emp.sudo().version_ids
        count_before = len(versions)
        self.env['edu.hr.transfer']._cron_apply_due_transfers()
        self.assertEqual(len(self.emp.sudo().version_ids), count_before)
        self.assertEqual(count_before, 1)  # một version duy nhất cho hôm nay

    def test_overdue_transfer_is_applied(self):
        past = '2000-01-02'
        self._transfer(past)
        applied = self.env['edu.hr.transfer']._cron_apply_due_transfers()
        self.assertEqual(applied, 1)

    def test_cannot_apply_before_effective_date(self):
        rec = self._transfer('2099-06-01')
        with self.assertRaises(UserError):
            rec.with_user(self.manager).action_apply()

    def test_cannot_cancel_applied_transfer(self):
        self._transfer(fields.Date.today())
        self.env['edu.hr.transfer']._cron_apply_due_transfers()
        rec = self.env['edu.hr.transfer'].search([('employee_id', '=', self.emp.id)])
        with self.assertRaises(UserError):
            rec.with_user(self.manager).action_cancel()

    def test_revert_creates_new_decision_not_delete(self):
        self._transfer(fields.Date.today())
        self.env['edu.hr.transfer']._cron_apply_due_transfers()
        rec = self.env['edu.hr.transfer'].search([('employee_id', '=', self.emp.id)])
        action = rec.with_user(self.manager).action_revert()
        ctx = action['context']
        self.assertEqual(ctx['default_reverts_id'], rec.id)
        self.assertEqual(ctx['default_department_to'], self.dept_a.id)
        # Bản gốc vẫn còn, chỉ đánh dấu bị thay thế
        rec.with_user(self.manager).action_supersede()
        self.assertEqual(rec.state, 'superseded')
        self.assertTrue(rec.exists())

    def test_same_department_rejected(self):
        with self.assertRaises(ValidationError):
            self._transfer(fields.Date.today(), self.dept_a)

    def test_plain_user_cannot_create_transfer(self):
        self.assertDenied(lambda: self.env['edu.hr.transfer'].with_user(self.plain).create({
            'employee_id': self.emp.id, 'department_to': self.dept_b.id,
            'effective_date': fields.Date.today()}))
