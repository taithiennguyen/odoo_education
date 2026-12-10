"""Nối NCKH với KPI: khi tổng hợp NCKH được tính lại (bản ghi được duyệt hoặc mở lại) thì cập nhật giờ trên dòng phiếu."""
from odoo import api, models


class EduHrResearchSummary(models.Model):
    _inherit = 'edu.hr.research.summary'

    @api.model
    def _refresh(self, employees, years):
        rows = super()._refresh(employees, years)
        self.env['edu.hr.kpi.sheet']._sync_research(employees, years)
        return rows
