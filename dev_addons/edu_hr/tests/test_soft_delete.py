from datetime import date

from freezegun import freeze_time
from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import EduHrCase, sd, st


@tagged('post_install', '-at_install', 'edu_hr')
class TestSoftDelete(EduHrCase):
    """Xóa mềm tách khỏi nghỉ việc: có dấu vết riêng (deleted_*), chỉ Admin xóa/khôi phục."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.account = cls._make_user('soft_account', [cls.env.ref('base.group_user').id])
        cls.employee = cls.env['hr.employee'].create({
            'name': 'Nhân sự xóa mềm', 'staff_code': 'SOFT-1', 'is_lecturer': True,
            'user_id': cls.account.id,
        })

    def _audit(self, employee, field_name):
        return self.env['edu.hr.audit.log'].search([
            ('employee_id', '=', employee.id), ('field_name', '=', field_name),
        ])

    # ---- xóa ----
    def test_admin_soft_delete_stamps_and_locks_account_temporarily(self):
        self.employee.with_user(self.admin).action_soft_delete()
        emp = self.employee
        self.assertFalse(emp.active)
        self.assertTrue(emp.deleted_at)
        self.assertEqual(emp.deleted_by_id, self.admin)
        self.assertEqual(emp.work_status, 'active')        # không phải nghỉ việc
        self.assertFalse(emp.departure_date)
        self.assertEqual(self.account.edu_hr_account_state, 'inactive')   # tạm khóa, không phải Disable
        self.assertFalse(self.account.active)
        self.assertTrue(self._audit(emp, 'active'))
        lock = self._audit(emp, 'user.edu_hr_account_state')
        self.assertEqual((lock.old_value, lock.new_value), ('Đang hoạt động', 'Tạm khóa'))
        self.assertEqual(lock.user_id, self.admin)

    def test_departure_is_not_a_soft_delete(self):
        with freeze_time(st('2026-12-01 09:00:00')):
            self.employee.with_user(self.admin).write({
                'work_status': 'resigned', 'work_status_date': sd(2026, 12, 1),
                'work_status_reason': 'Kết thúc công tác',
            })
        self.assertFalse(self.employee.active)
        self.assertFalse(self.employee.deleted_at)
        self.assertFalse(self.employee.deleted_by_id)
        self.assertEqual(self.account.edu_hr_account_state, 'disable')

    def test_non_admin_cannot_soft_delete_by_any_route(self):
        manager_emp = self.employee.with_user(self.manager)
        with self.assertRaises(AccessError):
            manager_emp.action_soft_delete()
        with self.assertRaises(AccessError):
            manager_emp.write({'active': False})
        with self.assertRaises(AccessError):
            manager_emp.with_context(no_wizard=True).action_archive()
        with self.assertRaises(AccessError):
            manager_emp.sudo().write({'active': False})     # sudo không đổi người thao tác
        with self.assertRaises(AccessError):
            self.employee.with_user(self.plain).write({'active': False})
        self.assertTrue(self.employee.active)
        self.assertFalse(self.employee.deleted_at)
        self.assertTrue(self.account.active)

    def test_client_context_cannot_unlock_deletion(self):
        manager_emp = self.employee.with_user(self.manager).with_context(
            edu_hr_soft_delete=True, edu_hr_soft_delete_approved=True, edu_hr_skip_audit=True,
        )
        with self.assertRaises(AccessError):
            manager_emp.sudo().write({'active': False})
        self.assertTrue(self.employee.active)

    def test_deleted_fields_are_not_forgeable_through_write(self):
        with self.assertRaises(AccessError):
            self.employee.with_user(self.manager).write({'deleted_at': '2026-12-01 00:00:00'})
        with self.assertRaises(AccessError):
            self.employee.with_user(self.manager).sudo().write({'deleted_by_id': self.admin.id})
        self.assertFalse(self.employee.deleted_at)

    def test_cannot_delete_already_departed_or_archived_profile(self):
        with freeze_time(st('2026-12-01 09:00:00')):
            self.employee.with_user(self.admin).write({
                'work_status': 'retired', 'work_status_date': sd(2026, 12, 1),
                'work_status_reason': 'Đủ tuổi',
            })
        with self.assertRaises(UserError):
            self.employee.with_user(self.admin).action_soft_delete()
        self.assertFalse(self.employee.deleted_at)

    def test_protected_account_blocks_soft_delete_and_changes_nothing(self):
        for user in (self.admin, self._make_user('soft_system', [self.env.ref('base.group_system').id])):
            employee = user.employee_id or self.env['hr.employee'].create({
                'name': 'Hồ sơ quản trị %s' % user.id, 'user_id': user.id,
            })
            employee.write({'staff_code': 'SOFT-P%s' % user.id, 'is_staff': True})
            with self.assertRaises(UserError), self.env.cr.savepoint():
                employee.with_user(self.admin).action_soft_delete()
            self.assertTrue(employee.active)
            self.assertFalse(employee.deleted_at)
            self.assertTrue(user.active)

    def test_soft_deleted_profile_still_reserves_staff_code(self):
        self.employee.with_user(self.admin).action_soft_delete()
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self.env['hr.employee'].create({
                'name': 'Trùng mã', 'staff_code': 'SOFT-1', 'is_staff': True,
            })

    # ---- khôi phục ----
    def test_only_admin_restores_and_account_is_not_reopened_automatically(self):
        self.employee.with_user(self.admin).action_soft_delete()
        with self.assertRaises(AccessError):
            self.employee.with_user(self.manager).action_restore()
        with self.assertRaises(AccessError):
            self.employee.with_user(self.manager).write({'active': True})
        with self.assertRaises(AccessError):
            self.employee.with_user(self.manager).sudo().action_unarchive()
        self.assertFalse(self.employee.active)
        self.employee.with_user(self.admin).action_restore()
        self.assertTrue(self.employee.active)
        self.assertFalse(self.employee.deleted_at)
        self.assertFalse(self.employee.deleted_by_id)
        self.assertEqual(self.account.edu_hr_account_state, 'inactive')   # Admin mở lại riêng
        self.assertTrue(self._audit(self.employee, 'active'))

    def test_restore_requires_a_soft_deleted_profile(self):
        with self.assertRaises(UserError):
            self.employee.with_user(self.admin).action_restore()
        with freeze_time(st('2026-12-01 09:00:00')):
            self.employee.with_user(self.admin).write({
                'work_status': 'resigned', 'work_status_date': sd(2026, 12, 1),
                'work_status_reason': 'Kết thúc công tác',
            })
        with self.assertRaises(UserError):
            self.employee.with_user(self.admin).action_restore()    # nghỉ việc không phải xóa mềm

    # ---- đọc ----
    def test_deleted_fields_are_hr_only(self):
        self.employee.with_user(self.admin).action_soft_delete()
        with self.assertRaises(AccessError):
            self.employee.with_user(self.plain).with_context(active_test=False).read(['deleted_at'])
