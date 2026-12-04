# -*- coding: utf-8 -*-
"""Ngày hiệu lực của nhân sự luôn tính theo giờ Bangkok (một hàm dùng chung cho cron và thao tác tay)."""
from odoo import fields

BANGKOK = 'Asia/Bangkok'


def bangkok_today(env):
    """Ngày hôm nay theo giờ Bangkok, bất kể múi giờ của người dùng hay của tiến trình cron."""
    return fields.Date.context_today(env['res.users'].with_context(tz=BANGKOK))
