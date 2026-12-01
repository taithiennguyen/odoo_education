# -*- coding: utf-8 -*-
"""Module cầu nối edu_hr ↔ OpenEduCat.

Chỉ làm 2 việc, **không đồng bộ tự động hai chiều**:
1. Bảng ánh xạ `op.department` ↔ `hr.department` (tạo/gỡ bằng tay, theo mã).
2. Liên kết giảng viên OpenEduCat ↔ hồ sơ nhân sự: chỉ dùng `op.faculty.emp_id`
   (trường có sẵn của OpenEduCat), thêm ràng buộc 1–1 và ghi lại người thao tác.

Không khai báo trường tham chiếu OpenEduCat trong `edu_hr`; mọi liên kết nằm ở đây.
Không dùng `op.faculty.user_id`/`login` (đó là *salesperson* của partner, không phải
tài khoản đăng nhập — xem tài liệu phân quyền).
"""
from odoo import api, fields, models
from odoo.exceptions import UserError

MANAGER_GROUP = 'edu_hr.group_edu_hr_manager'


class EduHrDeptMap(models.Model):
    _name = 'edu.hr.dept.map'
    _description = 'Ánh xạ đơn vị edu_hr ↔ OpenEduCat'
    _order = 'hr_department_id, op_department_id'

    hr_department_id = fields.Many2one(
        'hr.department', 'Đơn vị (edu_hr)', required=True, index=True,
        ondelete='cascade')
    op_department_id = fields.Many2one(
        'op.department', 'Khoa/Bộ môn (OpenEduCat)', required=True, index=True,
        ondelete='cascade')
    note = fields.Char('Ghi chú')
    create_uid = fields.Many2one('res.users', 'Người tạo', readonly=True)
    write_uid = fields.Many2one('res.users', 'Người sửa', readonly=True)

    _map_hr_uniq = models.Constraint(
        'unique (hr_department_id)',
        'Mỗi đơn vị edu_hr chỉ được ánh xạ tới một khoa/bộ môn OpenEduCat.',
    )
    _map_op_uniq = models.Constraint(
        'unique (op_department_id)',
        'Mỗi khoa/bộ môn OpenEduCat chỉ được ánh xạ tới một đơn vị edu_hr.',
    )

    @api.onchange('hr_department_id')
    def _onchange_hr_department(self):
        if self.hr_department_id and not self.note:
            self.note = 'Theo mã đơn vị %s' % (self.hr_department_id.unit_code or '')

    def action_suggest_by_code(self):
        """Đề xuất ánh xạ theo mã: `op.department.code` khớp `hr.department.unit_code`."""
        if not self.env.user.has_group(MANAGER_GROUP):
            raise UserError('Chỉ Phụ trách nhân sự được tạo ánh xạ.')
        existing = {m.op_department_id.id for m in self.search([])}
        hr_units = self.env['hr.department'].with_context(active_test=False).search(
            [('unit_code', '!=', False)])
        op_depts = self.env['op.department'].search([])
        op_by_code = {d.code.strip().upper(): d for d in op_depts}
        vals_list = []
        for unit in hr_units:
            op = op_by_code.get(unit.unit_code.strip().upper())
            if op and op.id not in existing:
                vals_list.append({'hr_department_id': unit.id, 'op_department_id': op.id,
                                  'note': 'Đề xuất theo mã'})
        return vals_list


class EduHrDeptMapWizard(models.TransientModel):
    _name = 'edu.hr.dept.map.wizard'
    _description = 'Tạo ánh xạ đơn vị theo mã (xem trước rồi lưu)'

    line_ids = fields.One2many('edu.hr.dept.map.wizard.line', 'wizard_id')
    line_count = fields.Integer('Số dòng', compute='_compute_line_count')

    @api.depends('line_ids')
    def _compute_line_count(self):
        for rec in self:
            rec.line_count = len(rec.line_ids)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if not self.env.user.has_group(MANAGER_GROUP):
            raise UserError('Chỉ Phụ trách nhân sự được tạo ánh xạ.')
        suggestions = self.env['edu.hr.dept.map'].action_suggest_by_code()
        res['line_ids'] = [(0, 0, line) for line in suggestions]
        return res

    def action_apply(self):
        if not self.env.user.has_group(MANAGER_GROUP):
            raise UserError('Chỉ Phụ trách nhân sự được tạo ánh xạ.')
        created = 0
        for line in self.line_ids.filtered(lambda l: l.apply):
            self.env['edu.hr.dept.map'].create({
                'hr_department_id': line.hr_department_id.id,
                'op_department_id': line.op_department_id.id,
                'note': line.note,
            })
            created += 1
        return {
            'type': 'ir.actions.act_window',
            'name': 'Ánh xạ đơn vị',
            'res_model': 'edu.hr.dept.map',
            'view_mode': 'list,form',
            'domain': [],
        }


class EduHrDeptMapWizardLine(models.TransientModel):
    _name = 'edu.hr.dept.map.wizard.line'
    _description = 'Dòng đề xuất ánh xạ'
    wizard_id = fields.Many2one('edu.hr.dept.map.wizard', required=True, ondelete='cascade')
    hr_department_id = fields.Many2one('hr.department', 'Đơn vị edu_hr', readonly=True)
    op_department_id = fields.Many2one('op.department', 'OpenEduCat', readonly=True)
    note = fields.Char('Ghi chú', readonly=True)
    apply = fields.Boolean('Tạo', default=True)


class OpFaculty(models.Model):
    _inherit = 'op.faculty'

    edu_hr_staff_code = fields.Char(
        related='emp_id.staff_code', string='Mã nhân sự (edu_hr)')

    @api.constrains('emp_id')
    def _check_emp_unique(self):
        """Mỗi hồ sơ nhân sự chỉ liên kết một giảng viên OpenEduCat (và ngược lại)."""
        for rec in self:
            if not rec.emp_id:
                continue
            others = self.env['op.faculty'].search_count(
                [('emp_id', '=', rec.emp_id.id), ('id', '!=', rec.id)])
            if others:
                raise UserError(
                    'Hồ sơ nhân sự %s đã liên kết với giảng viên OpenEduCat khác.'
                    % rec.emp_id.staff_code)
