from odoo import fields, models

DEPARTURE_STATUS = [
    ('resigned', 'Đã nghỉ việc'),
    ('retired', 'Đã nghỉ hưu'),
]

WORK_STATUS = [
    ('active', 'Đang công tác'),
    ('on_leave', 'Tạm nghỉ'),
    *DEPARTURE_STATUS,
]


class EduHrStatusLog(models.Model):
    """Lịch sử trạng thái công tác. Phân biệt ngày hiệu lực (nghiệp vụ) với ngày ghi nhận (hệ thống)."""
    _name = 'edu.hr.status.log'
    _description = 'Lịch sử trạng thái công tác'
    _order = 'id desc'

    employee_id = fields.Many2one(
        'hr.employee', 'Nhân sự', required=True, index=True, ondelete='cascade')
    staff_code = fields.Char('Mã nhân sự')
    status_from = fields.Selection(WORK_STATUS, 'Từ trạng thái')
    status_to = fields.Selection(WORK_STATUS, 'Sang trạng thái', required=True)
    effective_date = fields.Date('Ngày hiệu lực')
    reason = fields.Char('Lý do')
    decision_no = fields.Char('Số quyết định')
    decision_date = fields.Date('Ngày quyết định')
    user_id = fields.Many2one(
        'res.users', 'Người ghi nhận', default=lambda self: self.env.user, readonly=True)
    create_date = fields.Datetime('Ngày ghi nhận', readonly=True)
