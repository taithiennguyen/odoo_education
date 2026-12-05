from odoo import SUPERUSER_ID, api

from odoo.addons.edu_hr.models.dot_f_migration import shorten_transfer_cron_nextcall


def migrate(cr, version):
    """Đợt F1: chỉ rút ngắn nextcall của cron áp dụng điều chuyển. Idempotent; không đổi dữ liệu nghiệp vụ."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    shorten_transfer_cron_nextcall(env)
