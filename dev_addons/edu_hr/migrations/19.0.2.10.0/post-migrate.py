from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Đợt C: phân loại xóa mềm và khởi tạo trạng thái tài khoản.

    Idempotent. Không đổi dữ liệu nghiệp vụ nào khác; mỗi tài khoản bị khóa được ghi log kèm lý do
    và nhật ký hồ sơ (nguồn 'migration'). Hoàn tác từng tài khoản: ghi active=True trên res.users (Admin).
    """
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['hr.employee']._edu_migrate_soft_delete()      # trước: tài khoản của hồ sơ xóa mềm cần deleted_at
    env['res.users']._edu_migrate_account_states()
