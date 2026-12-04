# -*- coding: utf-8 -*-
"""Điều chuyển công tác: Nháp -> Đã xác nhận (chờ hiệu lực) -> Đã áp dụng.

Áp dụng bằng `hr.employee.create_version(...)`: công tác hiện hành do
`current_version_id` của Odoo quyết định, nên KHÔNG thay đổi trước ngày hiệu lực.
"""
import logging

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)


class EduHrTransfer(models.Model):
    _name = 'edu.hr.transfer'
    _inherit = ['edu.hr.attachment.mixin']
    _description = 'Quyết định điều chuyển công tác'
    _order = 'effective_date desc, id desc'

    employee_id = fields.Many2one(
        'hr.employee', 'Nhân sự', required=True, index=True, ondelete='cascade')
    staff_code = fields.Char('Mã nhân sự', related='employee_id.staff_code', store=True)
    department_from = fields.Many2one('hr.department', 'Từ đơn vị', readonly=True)
    job_from = fields.Many2one('hr.job', 'Từ chức danh', readonly=True)
    department_to = fields.Many2one('hr.department', 'Đến đơn vị', required=True)
    job_to = fields.Many2one('hr.job', 'Đến chức danh')
    effective_date = fields.Date('Ngày hiệu lực', required=True, default=fields.Date.today)
    decision_no = fields.Char('Số quyết định')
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
    reverts_id = fields.Many2one(
        'edu.hr.transfer', 'Quyết định bị điều chỉnh', readonly=True)
    company_id = fields.Many2one(
        'res.company', 'Công ty', default=lambda self: self.env.company, required=True)

    _transfer_unique_effective = models.Constraint(
        'unique (employee_id, effective_date)',
        'Mỗi nhân sự chỉ có một quyết định điều chuyển cho mỗi ngày hiệu lực.',
    )

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        emp = self.employee_id.sudo()
        if emp:
            self.department_from = emp.department_id
            self.job_from = emp.job_id

    @api.constrains('department_from', 'department_to')
    def _check_departments(self):
        for rec in self:
            if rec.department_from and rec.department_from == rec.department_to:
                raise ValidationError(
                    'Điều chuyển của %s: đơn vị đến trùng đơn vị hiện tại.'
                    % (rec.staff_code or rec.employee_id.name))

    # ------------------------------------------------------------------
    # Chuyển trạng thái
    # ------------------------------------------------------------------
    def _snapshot_source(self):
        """Chụp lại công tác hiện tại tại thời điểm xác nhận."""
        for rec in self:
            emp = rec.employee_id.sudo()
            rec.department_from = emp.department_id
            rec.job_from = emp.job_id

    def action_confirm(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError('Chỉ xác nhận được quyết định ở trạng thái Nháp.')
            rec._snapshot_source()
            if rec.department_from == rec.department_to:
                raise ValidationError(
                    'Điều chuyển của %s: đơn vị đến trùng đơn vị hiện tại.'
                    % (rec.staff_code))
            rec.state = 'confirmed'
        return True

    def action_cancel(self):
        for rec in self:
            if rec.state not in ('draft', 'confirmed'):
                raise UserError(
                    'Chỉ hủy được quyết định chưa áp dụng. Quyết định đã áp dụng phải '
                    'điều chỉnh bằng quyết định mới.')
            rec.state = 'cancelled'
        return True

    def action_apply(self):
        """Áp dụng ngay nếu đã tới ngày hiệu lực (thủ công)."""
        today = fields.Date.context_today(self)
        for rec in self:
            if rec.state != 'confirmed':
                raise UserError('Chỉ áp dụng được quyết định đã xác nhận.')
            if rec.effective_date > today:
                raise UserError(
                    'Quyết định của %s có hiệu lực %s (chưa tới ngày). '
                    'Hệ thống sẽ tự áp dụng vào ngày hiệu lực.'
                    % (rec.staff_code, rec.effective_date))
        self._apply_transfers()
        return True

    def _apply_transfers(self):
        """Áp dụng các quyết định đã tới hạn; chạy lặp không tạo trùng."""
        today = fields.Date.context_today(self)
        due = self.filtered(
            lambda r: r.state == 'confirmed' and r.effective_date <= today)
        for rec in due.sorted(key=lambda r: (r.effective_date, r.id)):
            emp = rec.employee_id.sudo()
            vals = {'date_version': rec.effective_date,
                    'department_id': rec.department_to.id}
            if rec.job_to:
                vals['job_id'] = rec.job_to.id
            # create_version trả lại version đã có nếu trùng ngày (chạy lặp an toàn),
            # nhưng khi đó version đó chưa chắc mang đơn vị mới -> ghi bổ sung.
            version = emp.create_version(vals)
            if version.department_id != rec.department_to or (
                    rec.job_to and version.job_id != rec.job_to):
                version.write(vals)
            rec.write({
                'state': 'applied',
                'applied_date': today,
                'version_id': version.id,
                'department_from': rec.department_from or version.department_id,
                'job_from': rec.job_from or version.job_id,
            })
            _logger.info('Điều chuyển %s: áp dụng %s từ %s', rec.staff_code,
                         rec.department_to.display_name, rec.effective_date)
        return len(due)

    def action_revert(self):
        """Tạo quyết định điều chỉnh (không xóa lịch sử)."""
        self.ensure_one()
        if self.state != 'applied':
            raise UserError('Chỉ điều chỉnh được quyết định đã áp dụng.')
        return {
            'type': 'ir.actions.act_window',
            'name': 'Quyết định điều chỉnh',
            'res_model': 'edu.hr.transfer',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_employee_id': self.employee_id.id,
                'default_department_to': self.department_from.id,
                'default_job_to': self.job_from.id,
                'default_reverts_id': self.id,
                'default_note': 'Điều chỉnh quyết định điều chuyển ngày %s'
                                % fields.Date.to_string(self.effective_date),
            },
        }

    def action_supersede(self):
        """Đánh dấu bản gốc bị thay thế bởi quyết định điều chỉnh."""
        for rec in self:
            if rec.state == 'applied':
                rec.state = 'superseded'
        return True

    # ------------------------------------------------------------------
    # Cron
    # ------------------------------------------------------------------
    @api.model
    def _cron_apply_due_transfers(self):
        """Áp dụng mọi quyết định đã tới hạn, kể cả quá hạn nhiều ngày (idempotent)."""
        due = self.search([('state', '=', 'confirmed'),
                           ('effective_date', '<=', fields.Date.context_today(self))])
        applied = due._apply_transfers()
        if applied:
            _logger.info('Cron điều chuyển: áp dụng %s quyết định.', applied)
        return applied
