from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """A1b: điền chức danh Trưởng/Phó theo Phụ lục B cho loại đơn vị đã có và ngoại lệ Văn phòng Đảng ủy cho đơn vị đã nhập.

    Dữ liệu nền `noupdate` không cập nhật bản ghi đã có, nên phải điền ở đây. Chỉ điền ô còn TRỐNG (không ghi đè
    chỉnh tay), chạy lặp an toàn, không đổi quyền hay hồ sơ nhân sự. Đơn vị không có ánh xạ (Trường, Thư viện) để trống.
    """
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['edu.hr.unit.type']._edu_apply_manager_position_defaults()
    env['hr.department']._edu_apply_manager_position_defaults()
