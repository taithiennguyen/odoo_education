from odoo import SUPERUSER_ID, api

from odoo.addons.edu_hr.models.process_migration import migrate_process_dates


def migrate(cr, version):
    """Đợt D: năm -> ngày (kèm cờ ước lượng), Bổ nhiệm có từ ngày/đơn vị. Idempotent; không xóa dòng/cột."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    migrate_process_dates(env)
