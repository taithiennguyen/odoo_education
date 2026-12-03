# -*- coding: utf-8 -*-
"""8 nhóm quá trình công tác của nhân sự (Đợt 3).

Mỗi quá trình là một model riêng với đúng các trường đã thống nhất trong WF02;
mixin chỉ chứa phần thực sự dùng chung (nhân sự, công ty, ghi chú, đính kèm).
Không ép `date_from`/`date_to` cho mọi model: Lịch sử bản thân và Đào tạo dùng NĂM.
"""
from odoo import api, fields, models
from odoo.exceptions import ValidationError

HR_GROUP = 'hr.group_hr_user'


class EduHrProcessMixin(models.AbstractModel):
    """Phần dùng chung của 8 quá trình."""
    _name = 'edu.hr.process.mixin'
    _description = 'Quá trình công tác (phần chung)'

    employee_id = fields.Many2one(
        'hr.employee', 'Nhân sự', required=True, index=True, ondelete='cascade')
    staff_code = fields.Char('Mã nhân sự', related='employee_id.staff_code', store=True)
    company_id = fields.Many2one(
        'res.company', 'Công ty', default=lambda self: self.env.company, required=True)
    note = fields.Text('Ghi chú')

    @api.depends('employee_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s – %s' % (
                rec.employee_id.name or '', rec._description or '')


class EduHrSalaryHistory(models.Model):
    _name = 'edu.hr.salary.history'
    _inherit = ['edu.hr.process.mixin']
    _description = 'Diễn biến lương'
    _order = 'date_from desc, id desc'

    date_from = fields.Date('Từ ngày', required=True)
    salary_grade_code = fields.Char('Mã ngạch')
    coefficient = fields.Float('Hệ số lương', digits=(6, 2))


class EduHrPersonalHistory(models.Model):
    _name = 'edu.hr.personal.history'
    _inherit = ['edu.hr.process.mixin']
    _description = 'Lịch sử bản thân'
    _order = 'year_from desc, id desc'

    year_from = fields.Integer('Từ năm')
    year_to = fields.Integer('Đến năm')
    content = fields.Text('Nội dung')

    @api.constrains('year_from', 'year_to')
    def _check_years(self):
        for rec in self:
            if rec.year_from and rec.year_to and rec.year_to < rec.year_from:
                raise ValidationError(
                    'Năm kết thúc không được nhỏ hơn năm bắt đầu (nhân sự %s).'
                    % (rec.staff_code or ''))


class EduHrWorkHistory(models.Model):
    """Quá trình công tác TRƯỚC KHI vào trường (nhập tay).

    Phần công tác TẠI TRƯỜNG không nhập ở đây: lấy từ hr.version + kiêm nhiệm
    (xem `EduHrPersonalView.get_personal_page` và màn hình tổng hợp Đợt 3).
    """
    _name = 'edu.hr.work.history'
    _inherit = ['edu.hr.process.mixin']
    _description = 'Quá trình công tác (trước khi vào trường)'
    _order = 'date_from desc, id desc'

    date_from = fields.Date('Từ ngày')
    date_to = fields.Date('Đến ngày')
    content = fields.Text('Nội dung công tác')


class EduHrTraining(models.Model):
    _name = 'edu.hr.training'
    _inherit = ['edu.hr.process.mixin']
    _description = 'Đào tạo'
    _order = 'year_start desc, id desc'

    year_start = fields.Integer('Năm nhập học')
    year_end = fields.Integer('Năm tốt nghiệp')
    training_level = fields.Char('Trình độ')


class EduHrRefresher(models.Model):
    _name = 'edu.hr.refresher'
    _inherit = ['edu.hr.process.mixin']
    _description = 'Bồi dưỡng'
    _order = 'date_from desc, id desc'

    date_from = fields.Date('Từ ngày')
    date_to = fields.Date('Đến ngày')
    content = fields.Char('Nội dung')
    place = fields.Char('Nơi bồi dưỡng')
    certificate = fields.Char('Chứng chỉ được cấp')


class EduHrAppointment(models.Model):
    _name = 'edu.hr.appointment'
    _inherit = ['edu.hr.process.mixin']
    _description = 'Bổ nhiệm'
    _order = 'date desc, id desc'

    decision_no = fields.Char('Số quyết định')
    date = fields.Date('Ngày quyết định')
    position_id = fields.Many2one('edu.hr.position', 'Chức vụ', index=True)
    position_title = fields.Char('Chức vụ (chữ, cũ)', help='Trường chữ cũ; đồng bộ theo danh mục Chức vụ.')
    allowance_coefficient = fields.Float('Hệ số phụ cấp chức vụ', digits=(6, 2))
    date_enjoyed = fields.Date('Ngày hưởng')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self.env['edu.hr.position']._edu_sync_title(vals)
        return super().create(vals_list)

    def write(self, vals):
        return super().write(self.env['edu.hr.position']._edu_sync_title(dict(vals)))


class EduHrReward(models.Model):
    _name = 'edu.hr.reward'
    _inherit = ['edu.hr.process.mixin']
    _description = 'Khen thưởng'
    _order = 'date desc, id desc'

    decision_no = fields.Char('Số quyết định')
    date = fields.Date('Ngày quyết định')
    reward_type = fields.Char('Hình thức')
    reason = fields.Text('Lý do')


class EduHrDiscipline(models.Model):
    _name = 'edu.hr.discipline'
    _inherit = ['edu.hr.process.mixin']
    _description = 'Kỷ luật'
    _order = 'date desc, id desc'

    decision_no = fields.Char('Số quyết định')
    date = fields.Date('Ngày quyết định')
    discipline_type = fields.Char('Hình thức')
    reason = fields.Text('Lý do')
