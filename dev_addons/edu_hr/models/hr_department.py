from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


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

    @api.constrains('parent_id', 'unit_type_id')
    def _check_subject_tree(self):
        """Chỉ bộ môn bắt buộc có cha và cha phải là khoa/viện (thiết kế mục 3, ERD DON_VI).

        Khoa, phòng, trung tâm... vẫn có thể nằm dưới gốc "Trường" như dữ liệu và sơ đồ tổ chức hiện có;
        ràng buộc này chỉ chặn bộ môn đặt sai chỗ và việc đổi loại làm bộ môn con mất khoa.
        """
        subject = self.env.ref('edu_hr.unit_type_bo_mon', raise_if_not_found=False)
        if not subject:
            return
        children = self.with_context(active_test=False).search([('parent_id', 'in', self.ids)])
        for dep in (self | children).filtered(lambda d: d.unit_type_id == subject):
            if not dep.parent_id:
                raise ValidationError(_('Bộ môn "%s" phải thuộc một khoa/viện.', dep.name))
            if not dep.parent_id.unit_type_id.is_faculty:
                raise ValidationError(_(
                    'Bộ môn "%(name)s" chỉ được đặt dưới khoa/viện; "%(parent)s" không phải khoa/viện.',
                    name=dep.name, parent=dep.parent_id.display_name))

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
