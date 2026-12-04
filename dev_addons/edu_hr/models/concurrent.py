# -*- coding: utf-8 -*-
"""Kiêm nhiệm: công tác chính nằm ở hr.version, kiêm nhiệm lưu riêng ở đây."""
from odoo import api, fields, models
from odoo.exceptions import ValidationError


class EduHrConcurrentPost(models.Model):
    _name = 'edu.hr.concurrent.post'
    _inherit = ['edu.hr.attachment.mixin']
    _description = 'Kiêm nhiệm'
    _order = 'date_from desc, id desc'

    employee_id = fields.Many2one(
        'hr.employee', 'Nhân sự', required=True, index=True, ondelete='cascade')
    staff_code = fields.Char('Mã nhân sự', related='employee_id.staff_code', store=True)
    department_id = fields.Many2one('hr.department', 'Đơn vị kiêm nhiệm', required=True)
    job_id = fields.Many2one('hr.job', 'Chức danh kiêm nhiệm')
    position_id = fields.Many2one('edu.hr.position', 'Chức vụ kiêm nhiệm', index=True)
    position_title = fields.Char(
        'Chức vụ kiêm nhiệm (chữ, cũ)', help='Trường chữ cũ; đồng bộ theo danh mục Chức vụ.')
    date_from = fields.Date('Từ ngày', required=True, default=fields.Date.today)
    date_to = fields.Date('Đến ngày')
    ended_by_scope = fields.Boolean('Đã kết thúc tại đơn vị', readonly=True, copy=False)
    decision_no = fields.Char('Số quyết định')
    decision_date = fields.Date('Ngày quyết định')
    note = fields.Text('Ghi chú')
    state = fields.Selection(
        [('running', 'Đang hiệu lực'), ('done', 'Đã kết thúc')],
        'Trạng thái', compute='_compute_state')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self.env['edu.hr.position']._edu_sync_title(vals)
        return super().create(vals_list)

    def write(self, vals):
        return super().write(self.env['edu.hr.position']._edu_sync_title(dict(vals)))

    @api.depends('date_to', 'ended_by_scope')
    def _compute_state(self):
        today = fields.Date.context_today(self)
        for rec in self:
            rec.state = 'done' if rec.ended_by_scope or (rec.date_to and rec.date_to < today) else 'running'

    @api.constrains('date_from', 'date_to', 'ended_by_scope')
    def _check_dates(self):
        for rec in self:
            if rec.ended_by_scope and not rec.date_to:
                raise ValidationError('Kiêm nhiệm đã kết thúc phải có ngày kết thúc.')
            if rec.date_to and rec.date_from and rec.date_to < rec.date_from:
                raise ValidationError(
                    'Kiêm nhiệm: ngày kết thúc phải sau ngày bắt đầu (nhân sự %s).'
                    % (rec.staff_code or ''))

    @api.constrains('employee_id', 'department_id', 'date_from', 'date_to')
    def _check_no_overlap(self):
        """Không được trùng đơn vị chính và không chồng lấn cùng đơn vị."""
        for rec in self:
            emp = rec.employee_id.sudo()
            if rec.department_id == emp.department_id:
                # Cho phép bộ môn trùng khoa, nhưng không trùng đúng đơn vị công tác chính.
                raise ValidationError(
                    'Nhân sự %s: đơn vị kiêm nhiệm trùng đơn vị công tác chính (%s).'
                    % (rec.staff_code, rec.department_id.display_name))
            others = self.search([
                ('id', '!=', rec.id),
                ('employee_id', '=', rec.employee_id.id),
                ('department_id', '=', rec.department_id.id),
                ('date_to', '=', False),
            ]) | self.search([
                ('id', '!=', rec.id),
                ('employee_id', '=', rec.employee_id.id),
                ('department_id', '=', rec.department_id.id),
                ('date_from', '<=', rec.date_to or '9999-12-31'),
                ('date_to', '>=', rec.date_from),
            ])
            if others:
                raise ValidationError(
                    'Nhân sự %s: đã có kiêm nhiệm ở đơn vị "%s" trong khoảng thời gian này.'
                    % (rec.staff_code, rec.department_id.display_name))
