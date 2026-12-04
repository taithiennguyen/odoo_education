from odoo import SUPERUSER_ID, api

from odoo.addons.edu_hr.models.dot_e_migration import migrate_dot_e


def migrate(cr, version):
    """Đợt E: chuẩn hóa cột mới của điều chuyển/kiêm nhiệm. Idempotent; không xóa dòng/cột, không kích hoạt."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    migrate_dot_e(env)
