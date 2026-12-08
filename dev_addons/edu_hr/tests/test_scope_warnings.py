"""Đợt F1: cảnh báo nổi bật (chỉ cảnh báo, không chặn) ở màn Quyền truy cập và màn Điều chuyển
(K1 đăng nhập Google, K3 quyền "treo", L6 người đã chuyển đơn vị vẫn giữ quyền cũ)."""
from datetime import timedelta

from odoo.tests import tagged

from .scope_common import ScopeCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestScopeWarnings(ScopeCase):

    def link(self, user, unit, **extra):
        return self.env['hr.employee'].create({
            'name': 'NS ' + user.login, 'staff_code': 'W-%d' % user.id, 'is_lecturer': True,
            'department_id': unit.id, 'user_id': user.id, 'work_email': user.login, **extra})

    # ---------------------------------------------------------------- Quyền truy cập: tài khoản (K1)
    def test_account_without_matching_employee_is_flagged(self):
        self.assertTrue(self.grant_head_a.account_warning)        # chưa liên kết hồ sơ nào
        self.assertIn('Google', self.grant_head_a.account_warning)

    def test_linked_employee_with_matching_email_has_no_account_warning(self):
        self.link(self.head_a, self.subject_a)
        self.grant_head_a.invalidate_recordset()
        self.assertFalse(self.grant_head_a.account_warning)

    def test_email_mismatch_inactive_or_unfit_employee_is_flagged(self):
        employee = self.link(self.head_a, self.subject_a, work_email='khac@example.invalid')
        self.assertTrue(self.grant_head_a.account_warning)        # email công việc khác tên đăng nhập
        employee.work_email = self.head_a.login
        self.grant_head_a.invalidate_recordset()
        self.assertFalse(self.grant_head_a.account_warning)
        employee.write({'work_status': 'on_leave', 'work_status_date': self.today,
                        'work_status_reason': 'Thử'})
        self.grant_head_a.invalidate_recordset()
        self.assertFalse(self.grant_head_a.account_warning)       # Tạm nghỉ vẫn đăng nhập được
        employee.active = False
        self.grant_head_a.invalidate_recordset()
        self.assertTrue(self.grant_head_a.account_warning)

    # ---------------------------------------------------------------- Quyền "treo" (K3)
    def test_grant_is_suspended_when_user_gains_wide_hr_rights(self):
        self.link(self.head_a, self.subject_a)
        self.assertEqual(self.grant_head_a.effective_state, 'effective')
        self.head_a.group_ids = [(4, self.env.ref('hr.group_hr_user').id)]
        self.grant_head_a.invalidate_recordset()
        self.assertEqual(self.grant_head_a.effective_state, 'suspended')
        self.assertTrue(self.grant_head_a.account_warning)
        self.deny(self.profiles(self.head_a).list_profiles)        # quyền phạm vi không dùng được nữa
        self.head_a.group_ids = [(3, self.env.ref('hr.group_hr_user').id)]
        self.grant_head_a.invalidate_recordset()
        self.assertEqual(self.grant_head_a.effective_state, 'effective')

    def test_archived_grant_stays_archived_not_suspended(self):
        self.head_a.group_ids = [(4, self.env.ref('hr.group_hr_user').id)]
        self.grant_head_a.active = False
        self.assertEqual(self.grant_head_a.effective_state, 'archived')

    # ---------------------------------------------------------------- Quyền truy cập: đơn vị (L6)
    def test_unit_warning_when_main_unit_is_outside_granted_unit(self):
        employee = self.link(self.head_a, self.subject_a)
        self.assertFalse(self.grant_head_a.unit_warning)           # bộ môn thuộc khoa được cấp
        employee.create_version({'date_version': self.today, 'department_id': self.center.id}).write({
            'department_id': self.center.id})
        self.grant_head_a.invalidate_recordset()
        warning = self.grant_head_a.unit_warning
        self.assertTrue(warning)
        self.assertIn(self.faculty_a.name, warning)
        self.assertIn(self.center.name, warning)
        self.assertTrue(self.grant_head_a.active)                  # chỉ cảnh báo, không tự kết thúc quyền

    def test_no_unit_warning_for_school_roles_or_unlinked_accounts(self):
        self.assertFalse(self.grant_rector.unit_warning)
        self.assertFalse(self.grant_head_b.unit_warning)           # chưa liên kết hồ sơ: đã có account_warning

    def test_grant_views_show_the_warnings_prominently(self):
        for view_type in ('form', 'list'):
            arch = self.env['edu.hr.scope.grant'].get_view(view_type=view_type)['arch']
            with self.subTest(view=view_type):
                self.assertIn('account_warning', arch)
                self.assertIn('unit_warning', arch)
        form = self.env['edu.hr.scope.grant'].get_view(view_type='form')['arch']
        self.assertIn('alert-danger', form)
        self.assertIn('alert-warning', form)

    # ---------------------------------------------------------------- Điều chuyển (L6)
    def transfer(self, employee, department=None, **extra):
        vals = {'employee_id': employee.id, 'effective_date': self.today + timedelta(days=2),
                'decision_no': 'QĐ-W1', **extra}
        if department:
            vals['department_to'] = department.id
        return self.env['edu.hr.transfer'].create(vals)

    def test_transfer_warns_when_destination_is_outside_the_granted_unit(self):
        employee = self.link(self.head_a, self.subject_a)
        outside = self.transfer(employee, self.center)
        self.assertTrue(outside.scope_warning)
        self.assertIn(self.faculty_a.name, outside.scope_warning)
        self.assertIn('Trưởng khoa', outside.scope_warning)
        # Đợt I4 (quyết định a): so đúng đơn vị, không so theo phạm vi gồm bộ môn con -> chuyển xuống bộ môn con
        # của chính khoa cũng bị cảnh báo (hệ thống sẽ tự kết thúc quyền Trưởng khoa).
        child = self.transfer(employee, self.subject_a2, effective_date=self.today + timedelta(days=3))
        self.assertTrue(child.scope_warning)
        self.assertIn('tự kết thúc', child.scope_warning)
        into_granted = self.transfer(employee, self.faculty_a, effective_date=self.today + timedelta(days=4))
        self.assertFalse(into_granted.scope_warning)                # vào đúng đơn vị được cấp: không bị kết thúc

    def test_transfer_without_scope_role_or_destination_has_no_warning(self):
        plain_employee = self.link(self.plain, self.subject_a)
        self.assertFalse(self.transfer(plain_employee, self.center).scope_warning)
        no_account = self.env['hr.employee'].create({
            'name': 'Không tài khoản', 'staff_code': 'W-NA', 'is_lecturer': True,
            'department_id': self.subject_a.id})
        self.assertFalse(self.transfer(no_account, self.center).scope_warning)
        position = self.env['edu.hr.position'].create({'name': 'Chức vụ cảnh báo'})
        employee = self.link(self.deputy_sa, self.subject_a)
        promotion = self.transfer(employee, transfer_type='position', position_to_id=position.id)
        self.assertFalse(promotion.scope_warning)

    def test_transfer_ends_the_scope_grant_the_day_before(self):
        # Đợt I4: trước đây điều chuyển KHÔNG kết thúc quyền (chỉ cảnh báo); nay tự kết thúc đến hết ngày hôm trước.
        employee = self.link(self.head_a, self.subject_a)
        self.grant_head_a.date_from = self.today - timedelta(days=30)   # quyền mẫu bắt đầu hôm nay sẽ bị lưu trữ thay vì đặt ngày
        record = self.transfer(employee, self.center, effective_date=self.today)
        self.assertTrue(record.scope_warning)                       # trước khi áp dụng: báo sẽ tự kết thúc
        record.action_confirm()
        record.action_apply()
        self.assertEqual(record.state, 'applied')
        self.assertEqual(employee.department_id, self.center)
        self.assertEqual(self.grant_head_a.date_to, self.today - timedelta(days=1))
        self.assertTrue(self.grant_head_a.active)                   # không xóa, không lưu trữ
        self.assertEqual(self.grant_head_a.effective_state, 'expired')
        record.invalidate_recordset()
        self.assertFalse(record.scope_warning)                      # đã kết thúc: không còn gì để cảnh báo

    def test_transfer_form_shows_a_prominent_alert(self):
        arch = self.env['edu.hr.transfer'].get_view(view_type='form')['arch']
        self.assertIn('scope_warning', arch)
        self.assertIn('alert-danger', arch)
