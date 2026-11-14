
from odoo import models, fields


class ClaudeDeveloperMessage(models.Model):
    _name = "claude.developer.message"
    _description = "Claude AI Developer Message"
    _order = "create_date asc, id asc"

    dashboard_id = fields.Many2one(
        "claude.developer.dashboard",
        string="Yêu cầu AI",
        required=True,
        ondelete="cascade",
        index=True,
    )

    role = fields.Selection(
        [
            ("user", "Người dùng"),
            ("assistant", "Claude AI"),
            ("system", "Hệ thống"),
        ],
        string="Người gửi",
        required=True,
        default="user",
    )

    content = fields.Text(
        string="Nội dung tin nhắn",
        required=True,
    )

    # Lưu content blocks của Anthropic Messages API.
    # Ví dụ: text, tool_use hoặc tool_result.
    # Để trống đối với tin nhắn cũ.
    api_content = fields.Json(
        string="Nội dung API có cấu trúc",
        copy=False,
    )

    user_id = fields.Many2one(
        "res.users",
        string="Người tạo",
        default=lambda self: self.env.user,
        readonly=True,
    )
