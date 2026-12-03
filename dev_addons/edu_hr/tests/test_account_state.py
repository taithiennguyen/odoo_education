from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessDenied, UserError
from odoo.tests import tagged

from .common import EduHrCase

MANAGER_GROUP = 'edu_hr.group_edu_hr_manager'


@tagged('post_install', '-at_install', 'edu_hr')
class TestAccountState(EduHrCase):
    """Trạng thái tài khoản Active / Inactive / Disable đồng bộ với res.users.active."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.user = cls._make_user('acct_user', [cls.env.ref('base.group_user').id])

    def _spy_apply(self):
        """Đếm số lần ghi đồng bộ để chứng minh không có vòng lặp ghi."""
        users = type(self.env['res.users'])
        original = users._edu_apply_account_state
        calls = []

        def spy(records, *args, **kwargs):
            calls.append(records.ids)
            return original(records, *args, **kwargs)

        return patch.object(users, '_edu_apply_account_state', spy), calls

    # ---- khởi tạo và đồng bộ hai chiều ----
    def test_new_internal_user_starts_active(self):
        self.assertTrue(self.user.active)
        self.assertEqual(self.user.edu_hr_account_state, 'active')

    def test_portal_user_is_outside_the_state_machine(self):
        portal = self._make_user('acct_portal', [self.env.ref('base.group_portal').id])
        self.assertTrue(portal.share)
        self.assertFalse(portal.edu_hr_account_state)
        portal.write({'active': False})
        self.assertFalse(portal.active)
        self.assertFalse(portal.edu_hr_account_state)

    def test_active_flag_drives_state(self):
        self.user.write({'active': False})
        self.assertEqual(self.user.edu_hr_account_state, 'inactive')
        self.assertFalse(self.user.active)
        self.user.write({'active': True})
        self.assertEqual(self.user.edu_hr_account_state, 'active')
        self.assertTrue(self.user.active)

    def test_state_field_drives_active_flag(self):
        self.user.write({'edu_hr_account_state': 'inactive'})
        self.assertFalse(self.user.active)
        self.user.write({'edu_hr_account_state': 'disable'})
        self.assertFalse(self.user.active)
        self.assertEqual(self.user.edu_hr_account_state, 'disable')
        self.user.write({'edu_hr_account_state': 'active'})
        self.assertTrue(self.user.active)

    def test_archiving_a_disabled_user_keeps_disable(self):
        self.user.write({'edu_hr_account_state': 'disable'})
        self.user.write({'active': False})
        self.assertEqual(self.user.edu_hr_account_state, 'disable')

    def test_contradicting_values_are_rejected(self):
        with self.assertRaises(UserError):
            self.user.write({'active': True, 'edu_hr_account_state': 'inactive'})
        self.assertTrue(self.user.active)

    def test_disable_reversible_with_active_true_by_admin(self):
        """Hoàn tác bằng active=True (cách migration báo cho người vận hành)."""
        self.user.write({'edu_hr_account_state': 'disable'})
        self.user.write({'active': True})
        self.assertEqual(self.user.edu_hr_account_state, 'active')
        self.assertTrue(self.user.active)

    def test_only_admin_reopens_locked_accounts(self):
        for state in ('inactive', 'disable'):
            self.user.write({'edu_hr_account_state': state})
            as_manager = self.user.with_user(self.manager).sudo()
            with self.assertRaises(UserError):
                as_manager.write({'active': True})
            with self.assertRaises(UserError):
                as_manager.write({'edu_hr_account_state': 'active'})
            self.assertFalse(self.user.active)
            self.assertEqual(self.user.edu_hr_account_state, state)
            self.user.with_user(self.admin).sudo().write({'edu_hr_account_state': 'active'})
            self.assertTrue(self.user.active)

    def test_only_admin_can_write_state_field(self):
        with self.assertRaises(UserError):
            self.user.with_user(self.manager).sudo().write({'edu_hr_account_state': 'inactive'})
        self.assertTrue(self.user.active)

    # ---- không vòng lặp ghi ----
    def test_no_write_loop_between_state_and_active(self):
        patcher, calls = self._spy_apply()
        with patcher:
            self.user.write({'active': False})
            self.assertEqual(len(calls), 1)
            self.user.write({'active': False})          # không đổi gì
            self.user.write({'edu_hr_account_state': 'inactive'})   # không đổi gì
            self.assertEqual(len(calls), 1)
            self.user.write({'edu_hr_account_state': 'active'})
            self.assertEqual(len(calls), 2)
            self.user.write({'edu_hr_account_state': 'disable'})
            self.assertEqual(len(calls), 3)
            self.user.write({'edu_hr_account_state': 'disable', 'active': False})
            self.assertEqual(len(calls), 3)
        self.assertEqual(self.user.edu_hr_account_state, 'disable')

    def test_write_of_other_fields_does_not_touch_state(self):
        patcher, calls = self._spy_apply()
        with patcher:
            self.user.write({'name': 'Tên mới'})
        self.assertEqual(calls, [])

    # ---- an toàn tài khoản ----
    def test_cannot_lock_the_user_performing_the_action(self):
        actor = self.user.with_user(self.user).sudo()
        for vals in ({'active': False}, {'edu_hr_account_state': 'inactive'},
                     {'edu_hr_account_state': 'disable'}):
            with self.assertRaises(UserError):
                actor.write(vals)
        with self.assertRaises(UserError):
            actor._edu_set_account_state('inactive', 'thử')
        self.assertTrue(self.user.active)
        self.assertEqual(self.user.edu_hr_account_state, 'active')

    def test_cannot_lock_administrator_accounts(self):
        system_user = self._make_user('acct_system', [self.env.ref('base.group_system').id])
        for protected in (self.admin, system_user):
            for vals in ({'active': False}, {'edu_hr_account_state': 'inactive'},
                         {'edu_hr_account_state': 'disable'}):
                with self.assertRaises(UserError), self.env.cr.savepoint():
                    protected.write(vals)
            with self.assertRaises(UserError):
                protected._edu_set_account_state('disable', 'thử')
            self.assertTrue(protected.active)
            self.assertEqual(protected.edu_hr_account_state, 'active')

    def _only_manager(self, *users):
        """Chỉ giữ các tài khoản đã cho trong nhóm Phụ trách nhân sự."""
        group = self.env.ref(MANAGER_GROUP)
        others = self.env['res.users'].with_context(active_test=False).search([
            ('group_ids', 'in', group.id), ('id', 'not in', [user.id for user in users]),
        ])
        others.write({'group_ids': [Command.unlink(group.id)]})

    def test_cannot_lock_last_active_hr_manager(self):
        self._only_manager(self.manager)
        for vals in ({'active': False}, {'edu_hr_account_state': 'inactive'},
                     {'edu_hr_account_state': 'disable'}):
            with self.assertRaises(UserError), self.env.cr.savepoint():
                self.manager.write(vals)
        self.assertTrue(self.manager.active)
        # Có người Phụ trách thứ hai đang hoạt động thì khóa người thứ nhất được.
        second = self._make_user('acct_second_manager', [self.env.ref(MANAGER_GROUP).id])
        self.manager.write({'active': False})
        self.assertEqual(self.manager.edu_hr_account_state, 'inactive')
        # Người cuối cùng còn lại lại được bảo vệ.
        with self.assertRaises(UserError):
            second.write({'active': False})
        self.assertTrue(second.active)

    def test_batch_cannot_lock_every_hr_manager_at_once(self):
        second = self._make_user('acct_batch_manager', [self.env.ref(MANAGER_GROUP).id])
        self._only_manager(self.manager, second)
        with self.assertRaises(UserError):
            (self.manager | second).write({'active': False})
        self.assertTrue(self.manager.active and second.active)
        self.assertEqual({self.manager.edu_hr_account_state, second.edu_hr_account_state}, {'active'})

    def test_refused_lock_changes_nothing_for_other_users_in_batch(self):
        self._only_manager(self.manager)
        with self.assertRaises(UserError):
            (self.user | self.manager).write({'active': False})
        self.assertTrue(self.user.active and self.manager.active)

    def test_inactive_manager_does_not_count_as_remaining_manager(self):
        second = self._make_user('acct_inactive_manager', [self.env.ref(MANAGER_GROUP).id])
        self._only_manager(self.manager, second)
        second.write({'active': False})
        with self.assertRaises(UserError):
            self.manager.write({'active': False})

    # ---- đăng nhập Google ----
    def test_inactive_and_disabled_accounts_cannot_use_google_login(self):
        email = 'acct.google@student.hcmute.edu.vn'
        self.user.write({'login': email, 'email': email})
        self.env['hr.employee'].create({
            'name': 'Nhân sự khóa Google', 'staff_code': 'ACCT-G1', 'is_staff': True,
            'work_email': email, 'user_id': self.user.id,
        })
        self.user.write({'group_ids': [Command.link(self.env.ref('edu_hr.group_edu_hr_staff').id)]})
        users = self.env['res.users']
        self.assertEqual(users._edu_hr_google_user(email), self.user)
        for state in ('inactive', 'disable'):
            self.user.write({'edu_hr_account_state': state})
            with self.assertRaises(AccessDenied):
                users._edu_hr_google_user(email)
            self.user.write({'edu_hr_account_state': 'active'})
        self.assertEqual(users._edu_hr_google_user(email), self.user)
