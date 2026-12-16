# -*- coding: utf-8 -*-
"""Điều chuyển công tác: Nháp -> Đã xác nhận (chờ hiệu lực) -> Đã áp dụng (+ Đã hủy, Đã bị thay thế).

Hai loại (Đợt E): điều chuyển đơn vị và lên chức vụ (đơn vị đến có thể để trống = cùng đơn vị).
Áp dụng bằng `hr.employee.create_version(...)` khi đổi đơn vị/chức danh: công tác hiện hành do
`current_version_id` của Odoo quyết định, nên KHÔNG thay đổi trước ngày hiệu lực. Lên chức vụ ghi
thêm một dòng Bổ nhiệm, cập nhật chức vụ của hồ sơ và đóng bổ nhiệm mở cũ (nếu chỉ có một).
"""
import logging
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from ..dates import bangkok_today
from .process import in_system_operation, system_operation

_logger = logging.getLogger(__name__)

# Đợt I1: người dùng không ghi trực tiếp trạng thái và các trường do máy chủ quản lý; chỉ đổi qua các nút (`action_*`)
# hoặc thao tác hệ thống (`system_operation`, đã dùng cho cron áp dụng, quyết định điều chỉnh, hủy bỏ qua).
# Cổng riêng cho riêng việc đổi trạng thái của hai nút Xác nhận/Hủy: KHÔNG dùng `system_operation` vì nó còn bỏ
# yêu cầu số quyết định, mà Xác nhận vẫn phải đòi số quyết định như trước. ContextVar gắn với cursor (giống
# `system_operation`), không dùng context ORM vì context do máy khách gửi lên được.
_TRANSFER_STATE_WRITE = ContextVar('edu_hr_transfer_state_write', default=None)
SERVER_FIELDS = frozenset({
    'state', 'applied_date', 'version_id', 'appointment_id', 'closed_appointment_id', 'apply_error', 'apply_warning',
})
EDITABLE_AFTER_DRAFT = frozenset({'attachment_ids'})


@contextmanager
def _state_write(env):
    token = _TRANSFER_STATE_WRITE.set(env.cr)
    try:
        yield
    finally:
        _TRANSFER_STATE_WRITE.reset(token)

TRANSFER_TYPES = [
    ('unit', 'Điều chuyển đơn vị'),
    ('position', 'Lên chức vụ'),
]


class EduHrTransfer(models.Model):
    _name = 'edu.hr.transfer'
    _inherit = ['edu.hr.decision.mixin', 'edu.hr.attachment.mixin']
    _description = 'Quyết định điều chuyển công tác'
    _order = 'effective_date desc, id desc'

    employee_id = fields.Many2one(
        'hr.employee', 'Nhân sự', required=True, index=True, ondelete='cascade')
    staff_code = fields.Char('Mã nhân sự', related='employee_id.staff_code', store=True)
    transfer_type = fields.Selection(
        TRANSFER_TYPES, 'Loại điều chuyển', default='unit', index=True,
        help='Điều chuyển đơn vị: bắt buộc đơn vị đến. Lên chức vụ: bắt buộc chức vụ mới; đơn vị đến để trống '
             'nếu giữ nguyên đơn vị.')
    department_from = fields.Many2one('hr.department', 'Từ đơn vị', readonly=True)
    job_from = fields.Many2one('hr.job', 'Từ chức danh', readonly=True)
    position_from_id = fields.Many2one('edu.hr.position', 'Từ chức vụ', readonly=True)
    department_to = fields.Many2one('hr.department', 'Đến đơn vị')
    job_to = fields.Many2one('hr.job', 'Đến chức danh')
    position_to_id = fields.Many2one('edu.hr.position', 'Chức vụ mới')
    permission_notice = fields.Char('Lưu ý quyền', compute='_compute_permission_notice')
    scope_warning = fields.Char('Cảnh báo quyền theo phạm vi', compute='_compute_scope_warning')
    effective_date = fields.Date('Ngày hiệu lực', required=True, default=lambda self: bangkok_today(self.env))
    decision_date = fields.Date('Ngày quyết định')
    note = fields.Text('Ghi chú')
    state = fields.Selection([
        ('draft', 'Nháp'),
        ('confirmed', 'Đã xác nhận (chờ hiệu lực)'),
        ('applied', 'Đã áp dụng'),
        ('cancelled', 'Đã hủy'),
        ('superseded', 'Đã bị thay thế'),
    ], 'Trạng thái', default='draft', required=True, copy=False, index=True)
    applied_date = fields.Date('Ngày áp dụng thực tế', readonly=True)
    version_id = fields.Many2one('hr.version', 'Phiên bản công tác đã tạo', readonly=True)
    appointment_id = fields.Many2one('edu.hr.appointment', 'Bổ nhiệm đã ghi', readonly=True, copy=False)
    closed_appointment_id = fields.Many2one(
        'edu.hr.appointment', 'Bổ nhiệm cũ đã đóng', readonly=True, copy=False)
    apply_error = fields.Char(
        'Lỗi áp dụng gần nhất', readonly=True, copy=False,
        help='Cron áp dụng từng quyết định riêng: một quyết định lỗi không chặn các quyết định khác. '
             'Quyết định lỗi vẫn ở trạng thái Đã xác nhận và được thử lại ở lần chạy sau.')
    apply_warning = fields.Char('Cảnh báo khi áp dụng', readonly=True, copy=False)
    reverts_id = fields.Many2one(
        'edu.hr.transfer', 'Quyết định bị điều chỉnh', readonly=True)
    company_id = fields.Many2one(
        'res.company', 'Công ty', default=lambda self: self.env.company, required=True)

    # Bỏ qua quyết định đã hủy/bị thay thế để có thể lập lại quyết định cùng ngày.
    _transfer_unique_active_date = models.UniqueIndex(
        "(employee_id, effective_date) WHERE state NOT IN ('cancelled', 'superseded')",
        'Mỗi nhân sự chỉ có một quyết định điều chuyển còn hiệu lực cho mỗi ngày hiệu lực.',
    )

    # ------------------------------------------------------------------
    # Khóa theo trạng thái (Đợt I1)
    # ------------------------------------------------------------------
    def _edu_set_state(self, state):
        """Đổi trạng thái qua nút bấm: đường duy nhất cho người dùng, vẫn qua kiểm tra của `write`."""
        with _state_write(self.env):
            return self.write({'state': state})

    def _edu_check_user_write(self, vals):
        keys = set(vals)
        if _TRANSFER_STATE_WRITE.get() is self.env.cr:
            if keys - {'state'}:
                raise UserError(_('Đường đổi trạng thái chỉ được ghi trạng thái.'))
            return
        changed_state = 'state' in vals and any(rec.state != vals['state'] for rec in self)
        if keys & (SERVER_FIELDS - {'state'}) or changed_state or keys & {'reverts_id'}:
            raise UserError(_(
                'Trạng thái và các trường do hệ thống quản lý của quyết định điều chuyển không ghi trực tiếp. '
                'Hãy dùng các nút Xác nhận, Hủy, Áp dụng hoặc Điều chỉnh.'))
        locked = self.filtered(lambda rec: rec.state != 'draft')
        if keys - EDITABLE_AFTER_DRAFT and locked:
            # Ngoại lệ hẹp: dòng cũ (trước Đợt D) chưa có số quyết định chỉ được bổ sung đúng số quyết định còn trống.
            if keys <= {'decision_no'} and not any((rec.decision_no or '').strip() for rec in locked):
                return
            raise UserError(_(
                'Chỉ sửa nội dung quyết định điều chuyển khi còn ở trạng thái Nháp (chỉ bổ sung được tệp đính kèm). '
                'Quyết định đã xác nhận, đã áp dụng hoặc đã hủy phải điều chỉnh bằng quyết định mới.'))

    @api.model_create_multi
    def create(self, vals_list):
        if not in_system_operation(self.env):
            for vals in vals_list:
                if vals.get('state', 'draft') != 'draft' or any(vals.get(key) for key in SERVER_FIELDS - {'state'}):
                    raise UserError(_(
                        'Quyết định điều chuyển mới phải ở trạng thái Nháp; trạng thái và các trường do hệ thống '
                        'quản lý không nhập trực tiếp.'))
        return super().create(vals_list)

    def write(self, vals):
        if not in_system_operation(self.env):
            self._edu_check_user_write(vals)
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _edu_unlink_only_draft_or_cancelled(self):
        """Chỉ Nháp hoặc Đã hủy được xóa, với mọi vai (kể cả quản trị, sudo, superuser); gỡ module không bị chặn."""
        kept = self.filtered(lambda rec: rec.state not in ('draft', 'cancelled'))
        if kept:
            raise UserError(_(
                'Chỉ xóa được quyết định điều chuyển ở trạng thái Nháp hoặc Đã hủy. Quyết định đã xác nhận, đã áp '
                'dụng hoặc đã bị thay thế là lịch sử công tác: hãy hủy (nếu chưa áp dụng) hoặc lập quyết định điều '
                'chỉnh.'))

    @api.depends('transfer_type', 'position_to_id', 'position_to_id.permission_hint', 'position_to_id.name',
                 'department_to', 'employee_id', 'effective_date')
    def _compute_permission_notice(self):
        """Nói đúng việc sắp xảy ra khi quyết định được áp dụng (Đợt I4: quyền theo phạm vi tự động theo "Lên chức vụ")."""
        auto = self.env['edu.hr.scope.auto']
        hints = dict(self.env['edu.hr.position']._fields['permission_hint']._description_selection(self.env))
        roles = auto._role_labels()
        for rec in self:
            position = rec.position_to_id
            hint = position.permission_hint
            rec.permission_notice = False
            if (rec.transfer_type or 'unit') != 'position' or not hint or hint == 'khac':
                continue
            unit = rec.department_to or rec.employee_id.sudo().department_id
            role, problem = auto._role_for(position, unit)
            if role:
                school = role in ('rector', 'vice_rector')
                rec.permission_notice = _(
                    'Khi quyết định được áp dụng (từ %(date)s), hệ thống sẽ tự cấp vai "%(role)s" %(where)s cho tài khoản '
                    'của nhân sự (nếu tài khoản đủ điều kiện; nếu không, Phụ trách nhân sự nhận một việc cần làm).%(extra)s '
                    'Thu hồi nhanh ở Quyền truy cập hồ sơ.',
                    date=rec.effective_date.strftime('%d/%m/%Y') if rec.effective_date else '',
                    role=roles.get(role, role),
                    where=_('(toàn trường)') if school else _('tại %s', unit.name),
                    extra=_(' Mỗi lần tự cấp quyền Ban Giám hiệu còn tạo thêm một việc cần làm cho Phụ trách nhân sự để rà lại.')
                    if school else '')
            else:
                rec.permission_notice = _(
                    'Chức vụ này gợi ý vai trò "%(hint)s" nhưng hệ thống không tự cấp được quyền (%(reason)s) '
                    'Phụ trách nhân sự sẽ nhận một việc cần làm; điều chuyển vẫn được áp dụng.',
                    hint=hints.get(hint, hint), reason=problem or '')

    @api.depends('employee_id', 'employee_id.user_id', 'department_to', 'effective_date')
    def _compute_scope_warning(self):
        """Báo trước (Đợt I4): khi áp dụng, hệ thống TỰ KẾT THÚC dòng quyền theo đơn vị mà đơn vị đến khác đơn vị được cấp
        (so đúng đơn vị, kể cả bộ môn con của chính khoa); quyền toàn trường không bị ảnh hưởng."""
        grants_model = self.env['edu.hr.scope.grant'].sudo().with_context({})
        today = grants_model._scope_today()
        roles = dict(grants_model._fields['role']._description_selection(self.env))
        for rec in self:
            rec.scope_warning = False
            user = rec.employee_id.sudo().user_id
            dest = rec.department_to
            if not user or not dest or dest == (rec.department_from or rec.employee_id.sudo().department_id):
                continue
            grants = grants_model.search([
                ('user_id', '=', user.id), ('active', '=', True), ('department_id', '!=', False),
                ('department_id', '!=', dest.id),
                ('date_from', '<=', today), '|', ('date_to', '=', False), ('date_to', '>=', today)])
            lines = [
                _('%(role)s tại %(unit)s', role=roles.get(grant.role, grant.role), unit=grant.department_id.name)
                for grant in grants]
            if lines:
                last_day = (rec.effective_date - timedelta(days=1)) if rec.effective_date else None
                rec.scope_warning = _(
                    'CẢNH BÁO QUYỀN: người này đang giữ vai %(roles)s. Khi áp dụng, hệ thống sẽ tự kết thúc quyền đó '
                    '(đến hết ngày %(day)s) vì đơn vị đến (%(dest)s) khác đơn vị được cấp quyền. Quyền toàn trường không '
                    'bị ảnh hưởng. Nếu cần giữ, cấp lại ở Quyền truy cập hồ sơ sau khi điều chuyển.',
                    roles='; '.join(lines), day=last_day.strftime('%d/%m/%Y') if last_day else '', dest=dest.name)

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        emp = self.employee_id.sudo()
        if emp:
            self.department_from = emp.department_id
            self.job_from = emp.job_id
            self.position_from_id = emp.position_id

    @api.constrains('transfer_type', 'department_from', 'department_to', 'position_to_id')
    def _check_type_rules(self):
        for rec in self:
            who = rec.staff_code or rec.employee_id.name
            if (rec.transfer_type or 'unit') == 'unit':
                if not rec.department_to:
                    raise ValidationError(_('Điều chuyển đơn vị của %s: bắt buộc chọn đơn vị đến.', who))
                if rec.department_from and rec.department_from == rec.department_to:
                    raise ValidationError(_('Điều chuyển của %s: đơn vị đến trùng đơn vị hiện tại.', who))
            elif not rec.position_to_id:
                raise ValidationError(_('Lên chức vụ của %s: bắt buộc chọn chức vụ mới.', who))
            elif rec.position_to_id == self.env.ref('edu_hr.position_chuyen_vien', raise_if_not_found=False):
                # Đợt 2.21 (P4b): "Chuyên viên" chỉ dùng cho kiêm nhiệm; đặt làm chức vụ chính sẽ để hồ sơ mang chức vụ không có vai.
                raise ValidationError(_(
                    'Lên chức vụ của %s: "Chuyên viên" chỉ dùng cho kiêm nhiệm, không dùng làm chức vụ mới. '
                    'Hãy chọn chức vụ khác hoặc tạo kiêm nhiệm.', who))

    # ------------------------------------------------------------------
    # Xung đột với kiêm nhiệm
    # ------------------------------------------------------------------
    def _check_post_conflict(self):
        """Không điều chuyển tới đơn vị mà nhân sự đang (hoặc sắp) kiêm nhiệm vào thời điểm hiệu lực."""
        for rec in self:
            emp = rec.employee_id.sudo()
            target = rec.department_to
            if not target or target == (rec.department_from or emp.department_id):
                continue
            posts = self.env['edu.hr.concurrent.post'].sudo().with_context(active_test=False).search([
                ('employee_id', '=', emp.id), ('department_id', '=', target.id),
                ('state', '!=', 'ended'),
                '|', ('date_to', '=', False), ('date_to', '>=', rec.effective_date),
            ], limit=1)
            if posts:
                raise UserError(_(
                    'Nhân sự %(code)s đang có kiêm nhiệm tại "%(unit)s" (từ %(start)s). Hãy kết thúc kiêm '
                    'nhiệm đó trước khi điều chuyển tới đơn vị này.',
                    code=rec.staff_code or emp.name, unit=target.display_name, start=posts.date_from))

    # ------------------------------------------------------------------
    # Chuyển trạng thái
    # ------------------------------------------------------------------
    def _snapshot_source(self):
        """Chụp lại công tác hiện tại tại thời điểm xác nhận."""
        for rec in self:
            emp = rec.employee_id.sudo()
            rec.department_from = emp.department_id
            rec.job_from = emp.job_id
            rec.position_from_id = emp.position_id

    def action_confirm(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_('Chỉ xác nhận được quyết định ở trạng thái Nháp.'))
            rec._snapshot_source()
            rec._check_type_rules()
            rec._check_post_conflict()
            rec._edu_set_state('confirmed')
        return True

    def action_cancel(self):
        for rec in self:
            if rec.state not in ('draft', 'confirmed'):
                raise UserError(_(
                    'Chỉ hủy được quyết định chưa áp dụng. Quyết định đã áp dụng phải '
                    'điều chỉnh bằng quyết định mới.'))
            rec._edu_set_state('cancelled')
        return True

    def action_apply(self):
        """Áp dụng ngay nếu đã tới ngày hiệu lực (thủ công); lỗi được báo thẳng cho người bấm."""
        today = bangkok_today(self.env)
        for rec in self:
            if rec.state != 'confirmed':
                raise UserError(_('Chỉ áp dụng được quyết định đã xác nhận.'))
            if rec.effective_date > today:
                raise UserError(_(
                    'Quyết định của %(code)s có hiệu lực %(date)s (chưa tới ngày). '
                    'Hệ thống sẽ tự áp dụng vào ngày hiệu lực.',
                    code=rec.staff_code, date=rec.effective_date))
        self._apply_transfers(strict=True)
        return True

    def _apply_transfers(self, strict=False):
        """Áp dụng các quyết định đã tới hạn; chạy lặp không tạo trùng.

        strict=False (cron): từng quyết định chạy trong savepoint riêng; lỗi ghi vào `apply_error` và
        quyết định giữ nguyên "Đã xác nhận" để thử lại, không chặn các quyết định khác.
        """
        today = bangkok_today(self.env)
        due = self.filtered(lambda r: r.state == 'confirmed' and r.effective_date <= today)
        applied = 0
        for rec in due.sorted(key=lambda r: (r.effective_date, r.id)):
            if strict:
                with system_operation(self.env):
                    rec._apply_one(today)
                applied += 1
                continue
            try:
                with self.env.cr.savepoint(), system_operation(self.env):
                    rec._apply_one(today)
            except Exception as exc:  # noqa: BLE001 - mọi lỗi của một quyết định không được chặn cả lô
                message = (exc.args[0] if exc.args and isinstance(exc.args[0], str) else str(exc))[:480]
                _logger.warning('Điều chuyển id=%s (%s): không áp dụng được: %s', rec.id, rec.staff_code, message)
                with system_operation(self.env):
                    rec.sudo().write({'apply_error': message})
            else:
                applied += 1
        return applied

    def _apply_one(self, today):
        """Áp dụng đúng một quyết định (gọi trong system_operation)."""
        self.ensure_one()
        emp = self.employee_id.sudo()
        self._check_post_conflict()
        is_position = (self.transfer_type or 'unit') == 'position'
        before = (emp.department_id, emp.job_id)         # trước khi mở version mới (dùng khi dòng cũ thiếu "từ")
        version = self.env['hr.version']
        vals = {'date_version': self.effective_date}
        if self.department_to:
            vals['department_id'] = self.department_to.id
        if self.job_to:
            vals['job_id'] = self.job_to.id
        needs_version = (not is_position) or (
            (self.department_to and self.department_to != emp.department_id)
            or (self.job_to and self.job_to != emp.job_id))
        if needs_version:
            # create_version trả lại version đã có nếu trùng ngày (chạy lặp an toàn),
            # nhưng khi đó version đó chưa chắc mang đơn vị mới -> ghi bổ sung.
            version = emp.create_version(vals)
            if (self.department_to and version.department_id != self.department_to) or (
                    self.job_to and version.job_id != self.job_to):
                version.write(vals)
        department_from = self.department_from or before[0]
        write_vals = {
            'state': 'applied', 'applied_date': today, 'version_id': version.id or False,
            # Không ghi "từ đơn vị" trùng "đến đơn vị" (dòng cũ thiếu chụp nguồn và hồ sơ đã ở đơn vị đích).
            'department_from': department_from.id if department_from != self.department_to
            or is_position else False,
            'job_from': (self.job_from or before[1]).id or False,
            'apply_error': False, 'apply_warning': False,
        }
        if is_position:
            write_vals.update(self._apply_position(emp))
        self.write(write_vals)
        original = self.reverts_id.sudo()
        if original and original.state == 'applied':
            original.write({'state': 'superseded'})
        self._edu_update_scope_rights()
        _logger.info('Điều chuyển %s (%s): áp dụng từ %s', self.staff_code, self.transfer_type or 'unit',
                     self.effective_date)

    def _edu_update_scope_rights(self):
        """Đợt I4: tự cấp/kết thúc quyền theo phạm vi theo quyết định vừa áp dụng (`edu.hr.scope.auto`). Bước này nằm trong
        savepoint riêng và KHÔNG BAO GIỜ chặn việc áp dụng: lỗi chỉ để lại nhật ký, ghi chú và việc cần làm cho Admin."""
        self.ensure_one()
        auto = self.env['edu.hr.scope.auto']
        try:
            with self.env.cr.savepoint():
                auto._on_transfer_applied(self)
        except Exception as exc:  # noqa: BLE001 - mọi lỗi của bước quyền không được làm hỏng điều chuyển
            auto._report_failure(self, exc)

    def _apply_position(self, emp):
        """Lên chức vụ: ghi Bổ nhiệm (không trùng), cập nhật chức vụ hồ sơ, đóng bổ nhiệm mở cũ nếu duy nhất."""
        self.ensure_one()
        Appointment = self.env['edu.hr.appointment'].sudo().with_context(active_test=False)
        unit = self.department_to or self.department_from or emp.department_id
        appointment = self.appointment_id or Appointment.search([
            ('employee_id', '=', emp.id), ('department_id', '=', unit.id),
            ('position_id', '=', self.position_to_id.id), ('date_from', '=', self.effective_date),
        ], limit=1)
        if not appointment:
            appointment = Appointment.create({
                'employee_id': emp.id, 'department_id': unit.id, 'position_id': self.position_to_id.id,
                'date_from': self.effective_date, 'decision_no': self.decision_no,
                'date': self.decision_date, 'company_id': self.company_id.id,
                'note': _('Ghi từ quyết định điều chuyển lên chức vụ ngày %s.', self.effective_date),
            })
        result = {'appointment_id': appointment.id}
        # Không ghi đè chức vụ của hồ sơ nếu đã có quyết định lên chức vụ hiệu lực muộn hơn được áp dụng.
        newer = self.sudo().search_count([
            ('employee_id', '=', emp.id), ('state', '=', 'applied'), ('transfer_type', '=', 'position'),
            ('effective_date', '>', self.effective_date), ('id', '!=', self.id)])
        if not newer and emp.position_id != self.position_to_id:
            emp.with_context(edu_hr_source='transfer').write({'position_id': self.position_to_id.id})
        warning = self._close_old_appointment(emp, appointment, result)
        if warning:
            result['apply_warning'] = warning
            self._log_warning(emp, warning)
        return result

    def _close_old_appointment(self, emp, appointment, result):
        """Đóng bổ nhiệm mở cũ của đúng nhân sự và đơn vị nguồn, chỉ khi có duy nhất một; ngược lại cảnh báo."""
        self.ensure_one()
        if self.closed_appointment_id:
            return False
        old_unit = self.department_from or appointment.department_id
        opens = self.env['edu.hr.appointment'].sudo().with_context(active_test=False).search([
            ('employee_id', '=', emp.id), ('department_id', '=', old_unit.id),
            ('date_to', '=', False), ('id', '!=', appointment.id),
        ])
        if not opens:
            return False
        if len(opens) > 1:
            return _('Có %s bổ nhiệm mở cũ tại "%s": để nguyên, cần kiểm tra thủ công.',
                     len(opens), old_unit.display_name)
        if opens.date_from and opens.date_from >= self.effective_date:
            return _('Bổ nhiệm mở cũ bắt đầu %s, không sớm hơn ngày hiệu lực: để nguyên.', opens.date_from)
        opens.write({'date_to': self.effective_date - timedelta(days=1)})
        result['closed_appointment_id'] = opens.id
        return False

    def _log_warning(self, emp, warning):
        self.ensure_one()
        _logger.warning('Điều chuyển id=%s (%s): %s', self.id, self.staff_code, warning)
        self.env['edu.hr.audit.log'].sudo().create({
            'employee_id': emp.id, 'employee_name': emp.name, 'staff_code': emp.staff_code,
            'action': 'write', 'source': 'transfer', 'user_id': self.env.user.id,
            'field_name': 'appointment.date_to', 'field_label': _('Đóng bổ nhiệm cũ khi lên chức vụ'),
            'old_value': '', 'new_value': warning, 'effective_date': self.effective_date,
        })

    def action_revert(self):
        """Tạo quyết định điều chỉnh (không xóa lịch sử); áp dụng xong thì bản gốc thành "Đã bị thay thế"."""
        self.ensure_one()
        if self.state != 'applied':
            raise UserError(_('Chỉ điều chỉnh được quyết định đã áp dụng.'))
        context = {
            'default_employee_id': self.employee_id.id,
            'default_transfer_type': self.transfer_type or 'unit',
            'default_department_to': self.department_from.id,
            'default_job_to': self.job_from.id,
            'default_reverts_id': self.id,
            'default_note': 'Điều chỉnh quyết định điều chuyển ngày %s'
                            % fields.Date.to_string(self.effective_date),
        }
        if (self.transfer_type or 'unit') == 'position':
            context['default_position_to_id'] = self.position_from_id.id
            if not self.version_id:
                context['default_department_to'] = False
        return {
            'type': 'ir.actions.act_window',
            'name': 'Quyết định điều chỉnh',
            'res_model': 'edu.hr.transfer',
            'view_mode': 'form',
            'target': 'current',
            'context': context,
        }

    def action_supersede(self):
        """Đánh dấu bản gốc bị thay thế bởi quyết định điều chỉnh (hệ thống cũng tự làm khi áp dụng)."""
        for rec in self:
            if rec.state == 'applied':
                with system_operation(self.env):
                    rec.write({'state': 'superseded'})
                    rec._edu_end_scope_rights_superseded()
        return True

    def _edu_end_scope_rights_superseded(self):
        """Nút thủ công: kết thúc quyền do quyết định này tự cấp, đến hết hôm qua (cùng hàm khi áp dụng quyết định điều chỉnh)."""
        self.ensure_one()
        auto = self.env['edu.hr.scope.auto']
        try:
            with self.env.cr.savepoint():
                auto._on_transfer_superseded(self, bangkok_today(self.env) - timedelta(days=1))
        except Exception as exc:  # noqa: BLE001
            auto._report_failure(self, exc)

    # ------------------------------------------------------------------
    # Cron
    # ------------------------------------------------------------------
    @api.model
    def _cron_apply_due_transfers(self):
        """Áp dụng mọi quyết định đã tới hạn, kể cả quá hạn nhiều ngày (idempotent, ngày theo Bangkok)."""
        # Qua nửa đêm Bangkok, phiên bản công tác tới ngày phải thành hiện hành dù không có thao tác nào
        # kích hoạt tính lại (xem HrEmployee._edu_refresh_current_versions).
        self.env['hr.employee']._edu_refresh_current_versions()
        due = self.sudo().search([('state', '=', 'confirmed'),
                                  ('effective_date', '<=', bangkok_today(self.env))])
        applied = due._apply_transfers(strict=False)
        if applied:
            _logger.info('Cron điều chuyển: áp dụng %s quyết định.', applied)
        return applied
