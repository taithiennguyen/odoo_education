from odoo import api, fields, models


class HrDepartment(models.Model):
    """Danh mục đơn vị của trường dùng hr.department (không sửa core, chỉ mở rộng)."""
    _inherit = 'hr.department'

    unit_code = fields.Char('Mã đơn vị', copy=False, index=True)
    unit_type_id = fields.Many2one('edu.hr.unit.type', 'Loại đơn vị', index=True)
    display_group_id = fields.Many2one('edu.hr.display.group', 'Nhóm hiển thị')
    faculty_id = fields.Many2one(
        'hr.department', 'Khoa/Viện', compute='_compute_faculty_id',
        store=True, recursive=True, index=True,
        help='Suy ra từ cây đơn vị: chính đơn vị nếu là khoa/viện, ngược lại là khoa/viện gần nhất phía trên.')

    _unit_code_uniq = models.Constraint(
        'unique (unit_code)',
        'Mã đơn vị phải duy nhất.',
    )

    @staticmethod
    def _edu_norm_code(value):
        value = (value or '').strip().upper()
        return value or False

    @api.depends('parent_id', 'parent_id.faculty_id', 'unit_type_id', 'unit_type_id.is_faculty')
    def _compute_faculty_id(self):
        for dep in self:
            if dep.unit_type_id.is_faculty:
                dep.faculty_id = dep
            else:
                dep.faculty_id = dep.parent_id.faculty_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'unit_code' in vals:
                vals['unit_code'] = self._edu_norm_code(vals['unit_code'])
        return super().create(vals_list)

    def write(self, vals):
        if 'unit_code' in vals:
            vals = dict(vals, unit_code=self._edu_norm_code(vals['unit_code']))
        return super().write(vals)
