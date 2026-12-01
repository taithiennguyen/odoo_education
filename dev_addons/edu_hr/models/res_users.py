# -*- coding: utf-8 -*-
"""Chặn res.users tự ghi các trường hồ sơ nhân sự edu_hr."""
from odoo import _, api, fields, models, tools
from odoo.exceptions import AccessDenied, AccessError

from ..google_login import GOOGLE_CREDENTIAL, GOOGLE_IDENTITY, google_required
from .hr_employee import EDU_HR_MANAGER

# Các trường edu_hr thêm vào hr.employee mà Odoo cho user tự ghi qua HR_WRITABLE_FIELDS
# (hr/models/res_users.py). Ta loại chúng ra để nhân sự không tự sửa qua Odoo Account.
_EDU_BLOCKED = frozenset([
    'work_email',           # đổi login phải đi qua quy trình riêng
    'private_street',
    'private_street2',
    'private_city',
    'private_state_id',
    'private_zip',
    'private_country_id',
    'private_phone',
    'private_email',
    'km_home_work',
    'employee_bank_account_ids',
    'barcode',
    'pin',
])


class ResUserEduHr(models.Model):
    _inherit = 'res.users'

    edu_hr_google_sub = fields.Char('Định danh Google', copy=False, readonly=True, groups=fields.NO_ACCESS)
    _unique_edu_hr_google_sub = models.Constraint(
        'unique(edu_hr_google_sub)', 'Tài khoản Google đã được liên kết với một người dùng khác.',
    )

    def _self_accessible_fields(self):
        """Ghi đè: loại bỏ trường edu_hr blocked khỏi SELF_WRITEABLE_FIELDS."""
        readable, writeable = super()._self_accessible_fields()
        writeable = frozenset(f for f in writeable if f not in _EDU_BLOCKED)
        return readable, writeable

    def _edu_hr_home_action(self):
        self.ensure_one()
        if not self.active or not self._is_internal():
            return False
        if self.has_group('base.group_system') and self.has_group(EDU_HR_MANAGER):
            return 'edu_hr.action_edu_hr_org_chart'
        try:
            self.env['edu.hr.scoped.profile'].with_user(self)._scope_context()
        except AccessError:
            pass
        else:
            return 'edu_hr.action_scoped_profiles'
        if (self.has_groups('edu_hr.group_edu_hr_lecturer,edu_hr.group_edu_hr_staff')
                and self.employee_id.active):
            return 'edu_hr.action_personal_page'
        return False

    @api.model
    def _edu_hr_google_user(self, email):
        exact_email = tools.escape_psql(email)
        employees = self.env['hr.employee'].sudo().with_context({}).search([
            ('work_email', '=ilike', exact_email), ('staff_code', '!=', False),
            ('active', '=', True), ('work_status', 'in', ['active', 'on_leave']),
            ('user_id.active', '=', True), ('user_id.login', '=ilike', exact_email),
        ], limit=2)
        users = employees.user_id
        if len(employees) != 1 or len(users) != 1:
            raise AccessDenied()
        if not users._is_internal() or users._is_system() or not users.with_user(users)._edu_hr_home_action():
            raise AccessDenied()
        return users

    def _edu_hr_requires_google(self):
        if self._is_system() or not google_required(self.env):
            return False
        return self.has_groups(','.join((
            EDU_HR_MANAGER, 'edu_hr.group_edu_hr_lecturer', 'edu_hr.group_edu_hr_staff',
            'edu_hr.group_edu_hr_scoped_user',
        ))) or bool(self.env['hr.employee'].sudo().with_context({}, active_test=False).search_count([
            ('user_id', '=', self.id), ('staff_code', '!=', False),
        ], limit=1))

    def _check_credentials(self, credential, env):
        if credential['type'] == GOOGLE_CREDENTIAL:
            identity = GOOGLE_IDENTITY.get()
            if not identity or identity[:2] != (self.env.cr.dbname, self.id) or not env.get('interactive'):
                raise AccessDenied()
            self.lock_for_update()
            email, subject, authoritative_email = identity[2:]
            if self._edu_hr_google_user(email).id != self.id:
                raise AccessDenied()
            user = self.sudo()
            if user.edu_hr_google_sub and user.edu_hr_google_sub != subject:
                raise AccessDenied()
            if not user.edu_hr_google_sub:
                if not authoritative_email or user.with_context(active_test=False).search_count([
                    ('id', '!=', user.id), ('edu_hr_google_sub', '=', subject),
                ], limit=1):
                    raise AccessDenied()
                user.edu_hr_google_sub = subject
            return {'uid': self.id, 'auth_method': GOOGLE_CREDENTIAL, 'mfa': 'default'}
        if credential['type'] != 'totp' and self._edu_hr_requires_google():
            raise AccessDenied(_('Tài khoản nhân sự đăng nhập bằng Google đã liên kết.'))
        return super()._check_credentials(credential, env)

    def authenticate(self, credential, user_agent_env):
        auth = super().authenticate(credential, user_agent_env)
        if auth['auth_method'] != GOOGLE_CREDENTIAL and self.sudo().browse(auth['uid'])._edu_hr_requires_google():
            raise AccessDenied(_('Tài khoản nhân sự đăng nhập bằng Google đã liên kết.'))
        return auth

    def _get_session_token_fields(self):
        return super()._get_session_token_fields() | {'edu_hr_google_sub'}
