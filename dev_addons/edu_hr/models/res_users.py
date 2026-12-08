# -*- coding: utf-8 -*-
"""Chặn res.users tự ghi các trường hồ sơ nhân sự edu_hr; trạng thái tài khoản Active/Inactive/Disable."""
import logging
from collections import defaultdict
from contextvars import ContextVar

from odoo import SUPERUSER_ID, _, api, fields, models, tools
from odoo.exceptions import AccessDenied, AccessError, UserError

from ..google_login import GOOGLE_CREDENTIAL, GOOGLE_IDENTITY, google_required
from .hr_employee import DEPARTURE_STATES, EDU_HR_MANAGER

_logger = logging.getLogger(__name__)

# Active: đăng nhập được. Inactive: tạm khóa, Admin mở lại. Disable: vô hiệu vĩnh viễn (nghỉ việc/hưu
# hoặc Admin cố ý). Ba mức này lưu riêng; res.users.active chỉ là hệ quả (active <=> state == 'active').
ACCOUNT_STATES = [
    ('active', 'Đang hoạt động'),
    ('inactive', 'Tạm khóa'),
    ('disable', 'Vô hiệu hóa'),
]
ACCOUNT_STATE_LABELS = dict(ACCOUNT_STATES)

# Cổng chống vòng lặp: đặt trong lúc mã đồng bộ tự ghi cặp (state, active) xuống res.users.
# Dùng ContextVar gắn với cursor (giống _CONFIRMED_DEPARTURE) thay vì context ORM: context do máy khách
# gửi lên được nên không đáng tin.
_ACCOUNT_SYNC = ContextVar('edu_hr_account_sync', default=None)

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
    edu_hr_account_state = fields.Selection(
        ACCOUNT_STATES, 'Trạng thái tài khoản', copy=False, index=True, readonly=True,
        help='Đang hoạt động: đăng nhập được. Tạm khóa (Inactive): Admin mở lại được. '
             'Vô hiệu hóa (Disable): đặt khi nghỉ việc/nghỉ hưu hoặc Admin cố ý. '
             'Chỉ áp dụng cho tài khoản nội bộ; "Lưu trữ" của Odoo luôn đi theo trường này.',
    )

    # ------------------------------------------------------------------
    # Trạng thái tài khoản: đồng bộ hai chiều với active, không vòng lặp
    # ------------------------------------------------------------------
    def _edu_current_state(self):
        self.ensure_one()
        return self.edu_hr_account_state or ('active' if self.active else 'inactive')

    @api.model
    def _edu_can_manage_account(self):
        """Chỉ Admin (nhóm hệ thống) được mở lại tài khoản đã khóa hoặc đặt trạng thái trực tiếp."""
        return self.env.user._is_system()

    def _edu_lock_blockers(self):
        """{user_id: lý do} cho những tài khoản đang hoạt động mà KHÔNG được khóa.

        Bảo vệ: (1) người đang thao tác, (2) tài khoản quản trị, (3) người Phụ trách nhân sự đang
        hoạt động cuối cùng (tính theo cả lô: khóa cùng lúc mọi Phụ trách cũng bị chặn).
        """
        users = self.sudo()
        manager_group = users.env.ref(EDU_HR_MANAGER)
        remaining = users.search_count([
            ('all_group_ids', 'in', manager_group.id), ('id', 'not in', users.ids),
            ('active', '=', True), ('share', '=', False),
        ])
        blockers = {}
        for user in users:
            if not user.active:
                continue
            if user.id == self.env.uid:
                blockers[user.id] = _('Đây là tài khoản đang đăng nhập (người đang thao tác).')
            elif user._is_superuser() or user._is_admin() or user._is_system():
                blockers[user.id] = _('Tài khoản quản trị được bảo vệ.')
            elif remaining == 0 and user.has_group(EDU_HR_MANAGER):
                blockers[user.id] = _('Đây là người Phụ trách nhân sự đang hoạt động cuối cùng.')
        return blockers

    def _edu_check_transitions(self, targets):
        """Kiểm tra cả lô trước khi ghi bất cứ thứ gì. targets: {user: trạng thái mới}."""
        reopening = [user for user, state in targets.items()
                     if state == 'active' and (user._edu_current_state() != 'active' or not user.active)]
        if reopening and not self._edu_can_manage_account():
            raise AccessError(_('Chỉ Admin được mở lại tài khoản đã bị khóa hoặc vô hiệu hóa.'))
        locking = self.browse([user.id for user, state in targets.items()
                               if state != 'active' and user.active])
        blockers = locking._edu_lock_blockers()
        if blockers:
            raise UserError(_('Không thể khóa tài khoản: %s', '; '.join(
                '%s (%s)' % (self.browse(uid).sudo().login, reason) for uid, reason in blockers.items())))

    def _edu_apply_account_state(self, state, reason=None):
        """Ghi cặp (state, active) đúng MỘT lần rồi ghi nhật ký. Không kiểm tra: gọi sau _edu_check_transitions."""
        old = {user.id: user._edu_current_state() for user in self}
        token = _ACCOUNT_SYNC.set(self.env.cr)
        try:
            self.write({'edu_hr_account_state': state, 'active': state == 'active'})
        finally:
            _ACCOUNT_SYNC.reset(token)
        self._edu_log_account_transition(old, state, reason)

    def _edu_log_account_transition(self, old, state, reason=None):
        employees = self.env['hr.employee'].sudo().with_context(active_test=False).search([
            ('user_id', 'in', self.ids),
        ])
        label = _('Trạng thái tài khoản (%s)', reason) if reason else _('Trạng thái tài khoản')
        source = self.env.context.get('edu_hr_source', 'account')
        rows = [{
            'employee_id': employee.id, 'employee_name': employee.name, 'staff_code': employee.staff_code,
            'action': 'write', 'source': source, 'user_id': self.env.user.id,
            'field_name': 'user.edu_hr_account_state', 'field_label': label,
            'old_value': ACCOUNT_STATE_LABELS[old[employee.user_id.id]],
            'new_value': ACCOUNT_STATE_LABELS[state],
        } for employee in employees if old.get(employee.user_id.id) not in (None, state)]
        if rows:
            self.env['edu.hr.audit.log'].sudo().create(rows)

    def _edu_set_account_state(self, state, reason=None, strict=True):
        """Đặt trạng thái cho các tài khoản nội bộ. Trả {user_id: lý do} của tài khoản bị chặn.

        strict=True: gặp tài khoản được bảo vệ thì báo lỗi và không đổi gì (khóa thủ công).
        strict=False: bỏ qua tài khoản được bảo vệ, vẫn xử lý các tài khoản còn lại (quyết định nghỉ việc,
        migration); người gọi phải ghi log/thông báo cho ca bị bỏ qua.
        """
        if state not in ACCOUNT_STATE_LABELS:
            raise UserError(_('Trạng thái tài khoản không hợp lệ.'))
        users = self.filtered(lambda user: not user.share)
        changing = users.filtered(lambda user: user._edu_current_state() != state or user.active != (state == 'active'))
        blocked = {}
        if state != 'active':
            blocked = changing.filtered('active')._edu_lock_blockers()
            if blocked and strict:
                changing._edu_check_transitions({user: state for user in changing})   # nêu lỗi chi tiết
            changing = changing.filtered(lambda user: user.id not in blocked)
        if changing:
            changing._edu_check_transitions({user: state for user in changing})
            changing._edu_apply_account_state(state, reason)
        return blocked

    @api.model_create_multi
    def create(self, vals_list):
        # Trạng thái tài khoản không do máy khách đặt lúc tạo: luôn suy ra từ active.
        vals_list = [{k: v for k, v in vals.items() if k != 'edu_hr_account_state'} for vals in vals_list]
        users = super().create(vals_list)
        pending = users.filtered(lambda user: not user.share and not user.edu_hr_account_state)
        for state in ('active', 'inactive'):
            group = pending.filtered(lambda user: user.active == (state == 'active'))
            if group:
                token = _ACCOUNT_SYNC.set(self.env.cr)
                try:
                    group.sudo().write({'edu_hr_account_state': state})
                finally:
                    _ACCOUNT_SYNC.reset(token)
        return users

    def write(self, vals):
        if _ACCOUNT_SYNC.get() is self.env.cr or not (vals.keys() & {'active', 'edu_hr_account_state'}):
            return super().write(vals)
        vals = dict(vals)
        has_state = 'edu_hr_account_state' in vals
        explicit = vals.pop('edu_hr_account_state', None)
        wants_active = vals.pop('active', None)
        if has_state:
            if explicit not in ACCOUNT_STATE_LABELS:
                raise UserError(_('Trạng thái tài khoản không hợp lệ.'))
            if wants_active is not None and bool(wants_active) != (explicit == 'active'):
                raise UserError(_('Trạng thái tài khoản và cờ Lưu trữ mâu thuẫn nhau.'))
            if not self._edu_can_manage_account():
                raise AccessError(_('Chỉ Admin được đặt trạng thái tài khoản.'))
        managed = self.filtered(lambda user: not user.share or user.edu_hr_account_state)
        targets = {}
        for user in managed:
            current = user._edu_current_state()
            if has_state:
                target = explicit
            elif wants_active:
                target = 'active'
            else:
                target = current if current != 'active' else 'inactive'
            if target != current or user.active != (target == 'active'):
                targets[user] = target
        self._edu_check_transitions(targets)     # tất cả hoặc không gì cả
        result = super().write(vals) if vals else True
        by_state = defaultdict(lambda: self.browse())
        for user, target in targets.items():
            by_state[target] |= user
        for target, users in by_state.items():
            users._edu_apply_account_state(target)
        unmanaged = self - managed
        if unmanaged and wants_active is not None:
            super(ResUserEduHr, unmanaged).write({'active': wants_active})
        return result

    def _self_accessible_fields(self):
        """Ghi đè: loại bỏ trường edu_hr blocked khỏi SELF_WRITEABLE_FIELDS."""
        readable, writeable = super()._self_accessible_fields()
        writeable = frozenset(f for f in writeable if f not in _EDU_BLOCKED)
        return readable, writeable

    def _edu_is_hr_admin(self):
        """Định nghĩa duy nhất của "Phụ trách nhân sự" (Đợt I3, chủ dự án chốt 08/12/2026): quản trị hệ thống kiêm
        nhóm Phụ trách nhân sự, tài khoản còn hoạt động. Không có Phụ trách "thường": nhóm Phụ trách đứng riêng
        (không phải quản trị) không đủ cho dashboard toàn trường, sơ đồ tổ chức, quyết định nghỉ việc, xóa mềm.
        Các màn chỉ cần nhóm (nhập Excel, cấp tài khoản, tải tệp, báo cáo) vẫn kiểm `has_group(EDU_HR_MANAGER)`."""
        self.ensure_one()
        return bool(self.active and self._is_system() and self.has_group(EDU_HR_MANAGER))

    def _edu_hr_home_action(self):
        self.ensure_one()
        if not self.active or not self._is_internal():
            return False
        if self._edu_is_hr_admin():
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

    # ------------------------------------------------------------------
    # Migration 2.10.0: phân loại trạng thái tài khoản (idempotent, có log, hoàn tác bằng active=True)
    # ------------------------------------------------------------------
    @api.model
    def _edu_migrate_account_states(self):
        """Khởi tạo trạng thái cho tài khoản nội bộ và khóa tài khoản của hồ sơ đã nghỉ/đã xóa mềm.

        Quy tắc: hồ sơ nghỉ việc/nghỉ hưu -> Disable; hồ sơ đã xóa mềm (không phải nghỉ việc) -> Inactive;
        còn lại suy ra từ active. Tài khoản được bảo vệ (người thao tác, quản trị, Phụ trách cuối) và tài
        khoản còn gắn với hồ sơ đang dùng khác KHÔNG bị khóa: ghi WARNING kèm lý do. Hoàn tác từng tài
        khoản: ghi active=True (Admin) trên res.users.
        """
        cr = self.env.cr
        stats = {'initialized': 0, 'locked': [], 'skipped': []}
        cr.execute(
            "UPDATE res_users SET edu_hr_account_state = CASE WHEN active THEN 'active' ELSE 'inactive' END "
            "WHERE edu_hr_account_state IS NULL AND share IS NOT TRUE")
        stats['initialized'] = cr.rowcount
        self.invalidate_model(['edu_hr_account_state'])
        employees = self.env['hr.employee'].sudo().with_context(active_test=False).search([
            ('user_id', '!=', False), ('staff_code', '!=', False),
        ], order='id')
        by_user = defaultdict(list)
        for employee in employees:
            by_user[employee.user_id.id].append(employee)
        users = self.sudo().with_context(active_test=False, edu_hr_source='migration')
        for user_id, owned in sorted(by_user.items()):
            user = users.browse(user_id)
            departed = [e for e in owned if e.work_status in DEPARTURE_STATES]
            deleted = [e for e in owned if e.deleted_at and not e.active]
            if user.share or not (departed or deleted):
                continue
            target, reason = (
                ('disable', _('hồ sơ đã nghỉ việc/nghỉ hưu')) if departed
                else ('inactive', _('hồ sơ đã bị xóa mềm')))
            employee = (departed or deleted)[0]
            if user.edu_hr_account_state == target or (
                    target == 'inactive' and user.edu_hr_account_state == 'disable'):
                continue
            problem = None
            before = user._edu_current_state()
            if any(e.active for e in owned):
                problem = _('còn gắn với hồ sơ nhân sự đang sử dụng khác')
            else:
                blocked = user._edu_set_account_state(target, reason, strict=False)
                problem = blocked.get(user.id)
            if problem:
                stats['skipped'].append({'user_id': user_id, 'employee_id': employee.id, 'reason': problem})
                _logger.warning(
                    'edu_hr 2.10.0: KHÔNG khóa tài khoản uid=%s employee_id=%s (muốn: %s): %s',
                    user_id, employee.id, target, problem)
                continue
            stats['locked'].append({
                'user_id': user_id, 'employee_id': employee.id, 'state': target, 'reason': reason})
            _logger.info(
                'edu_hr 2.10.0: khóa tài khoản uid=%s employee_id=%s: %s -> %s (lý do: %s). '
                'Hoàn tác: ghi active=True cho res.users này (Admin).',
                user_id, employee.id, before, target, reason)
        _logger.info(
            'edu_hr 2.10.0: khởi tạo %s tài khoản, khóa %s, bỏ qua %s.',
            stats['initialized'], len(stats['locked']), len(stats['skipped']))
        return stats
