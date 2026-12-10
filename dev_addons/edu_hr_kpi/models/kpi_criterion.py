"""Tiêu chí KPI (bảng RD TIEU_CHI): trọng số, kiểu đo, chỉ tiêu, nguồn dữ liệu."""
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

MEASURES = [('count', 'Số lượng'), ('percent', 'Phần trăm'), ('hours', 'Giờ'), ('pass_fail', 'Đạt / Không đạt')]
SOURCES = [('manual', 'Nhân sự tự khai'), ('research_hours', 'Giờ NCKH đã duyệt (tự lấy)')]


class EduHrKpiCriterion(models.Model):
    _name = 'edu.hr.kpi.criterion'
    _description = 'Tiêu chí KPI'
    _order = 'template_id, sequence, id'

    template_id = fields.Many2one('edu.hr.kpi.template', 'Bộ tiêu chí', required=True, index=True, ondelete='cascade')
    sequence = fields.Integer('Thứ tự', default=10)
    code = fields.Char('Mã', required=True)
    name = fields.Char('Tên tiêu chí', required=True)
    weight = fields.Float('Trọng số', required=True, digits=(16, 2))
    measure = fields.Selection(MEASURES, 'Kiểu đo', required=True, default='count')
    uom = fields.Char('Đơn vị đo')
    target = fields.Float('Chỉ tiêu', digits=(16, 2), help='Phải lớn hơn 0, trừ tiêu chí Đạt / Không đạt.')
    source = fields.Selection(SOURCES, 'Nguồn kết quả', required=True, default='manual')
    company_id = fields.Many2one(related='template_id.company_id', store=True)

    _code_unique = models.Constraint('UNIQUE(template_id, code)', 'Mã tiêu chí đã dùng trong bộ này.')
    _weight_range = models.Constraint('CHECK(weight > 0 AND weight <= 100)', 'Trọng số phải lớn hơn 0 và không quá 100.')
    _target_non_negative = models.Constraint('CHECK(target >= 0)', 'Chỉ tiêu không được âm.')

    @api.constrains('measure', 'target', 'source')
    def _check_measure_target_source(self):
        for rec in self:
            if rec.measure != 'pass_fail' and rec.target <= 0:
                raise ValidationError(_('Tiêu chí "%s": chỉ tiêu phải lớn hơn 0.', rec.name))
            if rec.source == 'research_hours' and rec.measure != 'hours':
                raise ValidationError(_('Tiêu chí "%s": nguồn giờ NCKH phải có kiểu đo là Giờ.', rec.name))

    @api.model_create_multi
    def create(self, vals_list):
        templates = self.env['edu.hr.kpi.template'].browse({v['template_id'] for v in vals_list if v.get('template_id')})
        templates._check_editable()
        for vals in vals_list:
            for key in ('code', 'name'):
                if vals.get(key):
                    vals[key] = ' '.join(vals[key].split())
        return super().create(vals_list)

    def write(self, vals):
        self.template_id._check_editable()
        if vals.get('template_id'):
            self.env['edu.hr.kpi.template'].browse(vals['template_id'])._check_editable()
        for key in ('code', 'name'):
            if vals.get(key):
                vals = dict(vals, **{key: ' '.join(vals[key].split())})
        return super().write(vals)

    def unlink(self):
        self.template_id._check_editable()
        return super().unlink()
