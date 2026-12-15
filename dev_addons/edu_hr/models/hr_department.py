from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .catalog import UNIT_CODE_MANAGER_POSITIONS, check_manager_positions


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

    head_position_id = fields.Many2one(
        'edu.hr.position', 'Chức danh Trưởng (ghi đè)', ondelete='restrict', domain="[('vtvl_id', '!=', False)]",
        help='Chỉ điền khi đơn vị dùng chức danh KHÁC loại đơn vị của nó (ví dụ Văn phòng Đảng ủy: loại Phòng nhưng '
             'chức danh Chánh văn phòng, QL38). Trống = theo loại đơn vị. Chỉ là nhãn và mã hiển thị, không cấp quyền.')
    deputy_position_id = fields.Many2one(
        'edu.hr.position', 'Chức danh Phó (ghi đè)', ondelete='restrict', domain="[('vtvl_id', '!=', False)]",
        help='Như trên, cho cấp phó (ví dụ Văn phòng Đảng ủy: Phó Chánh văn phòng, QL48).')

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

    @api.constrains('head_position_id', 'deputy_position_id')
    def _check_manager_positions(self):
        check_manager_positions(self)

    def _edu_manager_positions(self):
        """(chức vụ Trưởng, chức vụ Phó) của đơn vị: ghi đè mức đơn vị thắng, không có thì lấy theo loại đơn vị.

        Trả bản ghi rỗng cho phần không có ánh xạ (Trường, Thư viện, đơn vị chưa có loại). Chỉ là nhãn/mã QL hiển thị.
        """
        self.ensure_one()
        unit_type = self.unit_type_id.sudo()
        head = self.head_position_id or unit_type.head_position_id
        deputy = self.deputy_position_id or unit_type.deputy_position_id
        return head.sudo(), deputy.sudo()

    @api.model
    def _edu_exception_position_ids(self, code):
        """Chức danh ngoại lệ (id Trưởng, id Phó) của một mã đơn vị đã chuẩn hóa; (False, False) nếu không có."""
        pair = UNIT_CODE_MANAGER_POSITIONS.get(code or '')
        if not pair:
            return False, False
        head, deputy = (self.env.ref('edu_hr.%s' % xmlid, raise_if_not_found=False) for xmlid in pair)
        return head.id if head else False, deputy.id if deputy else False

    @api.model
    def _edu_apply_manager_position_defaults(self):
        """Điền chức danh ngoại lệ (Văn phòng Đảng ủy) cho đơn vị đã có mà còn trống; không ghi đè chỉnh tay.

        Chạy khi cài mới và khi nâng cấp (`migrations/19.0.2.15.0`); chạy lặp không đổi gì thêm.
        """
        self.sudo().with_context(active_test=False).search(
            [('unit_code', 'in', list(UNIT_CODE_MANAGER_POSITIONS))])._edu_apply_exception_positions()
        return True

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'unit_code' in vals:
                vals['unit_code'] = self._edu_norm_code(vals['unit_code'])
                head_id, deputy_id = self._edu_exception_position_ids(vals['unit_code'])
                if head_id and not vals.get('head_position_id'):
                    vals['head_position_id'] = head_id
                if deputy_id and not vals.get('deputy_position_id'):
                    vals['deputy_position_id'] = deputy_id
        return super().create(vals_list)

    def write(self, vals):
        if 'unit_code' in vals:
            vals = dict(vals, unit_code=self._edu_norm_code(vals['unit_code']))
        result = super().write(vals)
        if 'unit_code' in vals:
            self._edu_apply_exception_positions()
        return result

    def _edu_apply_exception_positions(self):
        """Sau khi đổi mã đơn vị: đơn vị mang mã ngoại lệ mà còn trống thì điền chức danh ngoại lệ."""
        for dept in self.filtered(lambda d: d.unit_code in UNIT_CODE_MANAGER_POSITIONS):
            head_id, deputy_id = self._edu_exception_position_ids(dept.unit_code)
            vals = {}
            if head_id and not dept.head_position_id:
                vals['head_position_id'] = head_id
            if deputy_id and not dept.deputy_position_id:
                vals['deputy_position_id'] = deputy_id
            if vals:
                dept.write(vals)
