from odoo import models, fields, api


class ClaudeDeveloperDashboard(models.Model):
    _name = "claude.developer.dashboard"
    _description = "Claude AI Developer Dashboard"
    _order = "last_message_date desc, id desc"

    name = fields.Char(
        string="Tên yêu cầu",
        required=True,
        default="Cuộc trò chuyện mới"
    )

    description = fields.Text(
        string="Mô tả"
    )

    state = fields.Selection(
        [
            ("draft", "Bản nháp"),
            ("pending", "Chờ phê duyệt"),
            ("approved", "Đã phê duyệt"),
            ("done", "Hoàn thành"),
        ],
        string="Trạng thái",
        default="draft",
        required=True
    )

    message_ids = fields.One2many(
        "claude.developer.message",
        "dashboard_id",
        string="Lịch sử trò chuyện"
    )

    user_id = fields.Many2one(
        "res.users",
        string="Chủ sở hữu",
        default=lambda self: self.env.user,
        index=True
    )

    active = fields.Boolean(
        string="Đang hoạt động",
        default=True
    )

    last_message_date = fields.Datetime(
        string="Tin nhắn cuối",
        default=fields.Datetime.now,
        index=True
    )
