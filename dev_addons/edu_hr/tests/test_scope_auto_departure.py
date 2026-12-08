"""Đợt I4 – nghỉ việc/hưu được áp dụng thì lưu trữ mọi dòng quyền theo phạm vi của tài khoản (có nhật ký, ghi chú);
lỗi bước này chỉ để lại log (không ghi nội dung ngoại lệ) và không làm hỏng việc khóa tài khoản hay quyết định."""
from unittest.mock import patch

from freezegun import freeze_time

from odoo.tests import tagged

from .common import sd, st
from .test_scope_auto_transfer import ScopeAutoCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestScopeAutoDeparture(ScopeAutoCase):
    """Nghỉ việc/hưu được áp dụng: lưu trữ mọi dòng quyền của tài khoản; lỗi bước này không phá việc khóa."""

    def _setup_departure(self, grants=2):
        employee = self._person(self.faculty)
        made = self.Grant
        for role, unit in (('head_faculty', self.faculty), ('deputy_center', self.center))[:grants]:
            made |= self.Grant.create({'user_id': employee.user_id.id, 'role': role,
                                       'department_id': unit.id, 'date_from': sd(2026, 11, 1)})
        decision = self.env['edu.hr.departure'].with_user(self.admin).create({
            'employee_id': employee.id, 'departure_type': 'resigned', 'effective_date': sd(2026, 12, 11),
            'reason': 'Lý do riêng tư của nhân sự'})
        decision.action_confirm()
        return employee, made, decision

    def _apply(self):
        with freeze_time(st('2026-12-11 03:00:00')):
            self.env['edu.hr.departure'].with_user(self.admin)._cron_apply_due_departures()

    def test_departure_archives_every_grant_of_the_account_and_still_locks_it(self):
        employee, grants, decision = self._setup_departure()
        user = employee.user_id
        self._apply()
        self.assertEqual(decision.state, 'applied')
        self.assertFalse(user.active)                                        # tài khoản vẫn bị khóa
        self.assertEqual(grants.mapped('active'), [False, False])
        self.assertFalse(user.has_group('edu_hr.group_edu_hr_scoped_user'))
        rows = self.env['edu.hr.audit.log'].sudo().search([
            ('employee_id', '=', employee.id), ('field_name', '=like', 'scope.grant.archive:%')])
        self.assertEqual(len(rows), 2)
        self.assertTrue(self._notes(employee, 'lưu trữ'))

    def test_departure_of_an_account_with_no_grants_changes_nothing_extra(self):
        employee, grants, decision = self._setup_departure(grants=0)
        self._apply()
        self.assertEqual(decision.state, 'applied')
        self.assertFalse(employee.user_id.active)
        self.assertFalse(self.env['edu.hr.audit.log'].sudo().search([
            ('employee_id', '=', employee.id), ('field_name', '=like', 'scope.grant.archive:%')]))

    def test_an_error_while_archiving_does_not_spoil_the_account_lock(self):
        employee, grants, decision = self._setup_departure()
        auto = type(self.env['edu.hr.scope.auto'])
        with patch.object(auto, '_archive_for_departure', side_effect=ValueError('Bí mật 0760')), \
                self.assertLogs('odoo.addons.edu_hr.models.departure', level='ERROR') as logs:
            self._apply()
        self.assertEqual(decision.state, 'applied')
        self.assertFalse(employee.user_id.active)                            # khóa đúng
        self.assertEqual(employee.sudo().work_status, 'resigned')
        self.assertNotIn('Bí mật 0760', '\n'.join(logs.output))
        self.assertEqual(grants.mapped('active'), [True, True])              # chưa lưu trữ; Admin xử lý thủ công
