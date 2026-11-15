from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class EduHrCatalogMixin(models.AbstractModel):
    """Danh mục đơn giản dùng chung: tên duy nhất (không phân biệt hoa/thường)."""
    _name = 'edu.hr.catalog.mixin'
    _description = 'Danh mục dùng chung (mixin)'
    _order = 'sequence, name'

    name = fields.Char('Tên', required=True, index=True)
    sequence = fields.Integer('Thứ tự', default=10)
    active = fields.Boolean('Đang dùng', default=True)

    @staticmethod
    def _clean_name(value):
        return ' '.join((value or '').split())

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name'):
                vals['name'] = self._clean_name(vals['name'])
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('name'):
            vals = dict(vals, name=self._clean_name(vals['name']))
        return super().write(vals)

    @api.constrains('name')
    def _check_name_unique(self):
        for rec in self:
            others = self.with_context(active_test=False).search([('id', '!=', rec.id)])
            if any(o.name.casefold() == rec.name.casefold() for o in others):
                raise ValidationError(_('"%s" đã tồn tại trong danh mục.', rec.name))

    @api.model
    def _edu_find(self, name):
        """Tìm theo tên, không phân biệt hoa/thường, kể cả bản ghi đã lưu trữ."""
        key = self._clean_name(name).casefold()
        if not key:
            return self.browse()
        for rec in self.with_context(active_test=False).search([]):
            if rec.name.casefold() == key:
                return rec
        return self.browse()


class EduHrUnitType(models.Model):
    _name = 'edu.hr.unit.type'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Loại đơn vị'

    is_faculty = fields.Boolean(
        'Cấp khoa/viện',
        help='Đơn vị thuộc loại này được coi là Khoa/Viện khi suy ra khoa của bộ môn hoặc nhân sự.')


class EduHrDisplayGroup(models.Model):
    _name = 'edu.hr.display.group'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Nhóm hiển thị đơn vị'


class EduHrEthnicity(models.Model):
    _name = 'edu.hr.ethnicity'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Dân tộc'


class EduHrReligion(models.Model):
    _name = 'edu.hr.religion'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Tôn giáo'


class EduHrDegree(models.Model):
    _name = 'edu.hr.degree'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Học vị'


class EduHrAcademicRank(models.Model):
    _name = 'edu.hr.academic.rank'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Học hàm'


class EduHrLecturerType(models.Model):
    _name = 'edu.hr.lecturer.type'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Loại giảng viên'
