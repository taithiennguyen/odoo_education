"""Nhóm hoạt động NCKH (bảng RD NHOM_HOAT_DONG_NCKH): tên duy nhất, có thứ tự."""
from odoo import fields, models


class EduHrResearchGroup(models.Model):
    _name = 'edu.hr.research.group'
    _inherit = ['edu.hr.catalog.mixin']
    _description = 'Nhóm hoạt động NCKH'

    company_id = fields.Many2one('res.company', 'Công ty', default=lambda self: self.env.company)
    activity_ids = fields.One2many('edu.hr.research.activity', 'group_id', 'Loại hoạt động')
    activity_count = fields.Integer('Số loại hoạt động', compute='_compute_activity_count')

    _name_unique = models.Constraint('UNIQUE(name)', 'Tên nhóm hoạt động đã tồn tại.')

    def _compute_activity_count(self):
        data = dict(self.env['edu.hr.research.activity']._read_group(
            [('group_id', 'in', self.ids)], ['group_id'], ['__count']))
        for rec in self:
            rec.activity_count = data.get(rec, 0)
