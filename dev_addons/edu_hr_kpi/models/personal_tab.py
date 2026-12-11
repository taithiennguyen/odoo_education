"""Tab "KPIs" trên Trang cá nhân (điểm mở rộng `_edu_extra_tabs` của edu_hr)."""
from odoo import api, models


class PersonalView(models.TransientModel):
    _inherit = 'edu.hr.personal.view'

    @api.model
    def _edu_extra_tabs(self, emp, mode):
        tabs = super()._edu_extra_tabs(emp, mode)
        # Dữ liệu KPI lấy qua `edu.hr.kpi.service` và `edu.hr.kpi.report` (kiểm quyền theo người dùng); tab chỉ khai báo.
        tabs.append({'key': 'kpi', 'label': 'KPIs', 'icon': 'fa fa-bullseye', 'sequence': 60, 'data': {}})
        return tabs
