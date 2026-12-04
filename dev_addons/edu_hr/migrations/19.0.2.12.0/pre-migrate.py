from odoo.addons.edu_hr.models.dot_e_migration import drop_legacy_transfer_unique


def migrate(cr, version):
    """Đợt E: bỏ ràng buộc unique cũ của điều chuyển trước khi Odoo tạo chỉ mục unique một phần."""
    drop_legacy_transfer_unique(cr)
