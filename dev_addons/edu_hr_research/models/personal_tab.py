"""Tab "Nghiên cứu khoa học" trên Trang cá nhân (điểm mở rộng `_edu_extra_tabs` của edu_hr)."""
from odoo import api, models


class PersonalView(models.TransientModel):
    _inherit = 'edu.hr.personal.view'

    @api.model
    def _edu_extra_tabs(self, emp, mode):
        tabs = super()._edu_extra_tabs(emp, mode)
        # Dữ liệu NCKH lấy qua `edu.hr.research.service` (kiểm quyền theo người dùng); tab chỉ cần khai báo hiển thị.
        tabs.append({
            'key': 'research', 'label': 'Nghiên cứu khoa học', 'icon': 'fa fa-flask', 'sequence': 50, 'data': {},
        })
        return tabs
