from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Đợt B: tạo danh mục Chức vụ từ chữ cũ. Idempotent; không tự suy nhóm quyền; không sửa dữ liệu sai."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['edu.hr.position']._migrate_from_titles()
