"""Thang xếp loại (bảng RD THANG_XEP_LOAI): các khoảng điểm không chồng nhau, chưa có thang thì xếp loại để trống."""
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class EduHrKpiRating(models.Model):
    _name = 'edu.hr.kpi.rating'
    _description = 'Mức xếp loại KPI'
    _order = 'template_id, score_from, id'

    template_id = fields.Many2one('edu.hr.kpi.template', 'Bộ tiêu chí', required=True, index=True, ondelete='cascade')
    name = fields.Char('Mức xếp loại', required=True)
    score_from = fields.Float('Điểm từ', required=True, digits=(16, 2))
    score_to = fields.Float('Điểm đến', required=True, digits=(16, 2))
    company_id = fields.Many2one(related='template_id.company_id', store=True)

    _name_unique = models.Constraint('UNIQUE(template_id, name)', 'Tên mức xếp loại đã dùng trong bộ này.')
    _score_range = models.Constraint(
        'CHECK(score_from >= 0 AND score_to <= 100 AND score_from <= score_to)',
        'Điểm phải trong khoảng 0 đến 100 và "từ" không lớn hơn "đến".')

    @api.constrains('score_from', 'score_to', 'template_id')
    def _check_no_overlap(self):
        for rec in self:
            clash = self.search([
                ('template_id', '=', rec.template_id.id), ('id', '!=', rec.id),
                ('score_from', '<=', rec.score_to), ('score_to', '>=', rec.score_from)], limit=1)
            if clash:
                raise ValidationError(_('Mức "%(this)s" chồng khoảng điểm với mức "%(other)s".',
                                        this=rec.name, other=clash.name))

    @api.model_create_multi
    def create(self, vals_list):
        templates = self.env['edu.hr.kpi.template'].browse({v['template_id'] for v in vals_list if v.get('template_id')})
        templates._check_editable()
        for vals in vals_list:
            if vals.get('name'):
                vals['name'] = ' '.join(vals['name'].split())
        return super().create(vals_list)

    def write(self, vals):
        self.template_id._check_editable()
        if vals.get('template_id'):
            self.env['edu.hr.kpi.template'].browse(vals['template_id'])._check_editable()
        if vals.get('name'):
            vals = dict(vals, name=' '.join(vals['name'].split()))
        return super().write(vals)

    def unlink(self):
        self.template_id._check_editable()
        return super().unlink()
