from odoo import fields, models


class EduHrAuditLog(models.Model):
    """Nhật ký thay đổi hồ sơ: người sửa, thời điểm, nội dung trước/sau.

    Bản ghi chỉ được tạo bằng mã (sudo) từ hr.employee; không ai sửa/xóa được qua giao diện.
    """
    _name = 'edu.hr.audit.log'
    _description = 'Nhật ký thay đổi hồ sơ nhân sự'
    _order = 'id desc'

    employee_id = fields.Many2one(
        'hr.employee', 'Nhân sự', index=True, ondelete='set null')
    employee_name = fields.Char('Tên nhân sự')
    staff_code = fields.Char('Mã nhân sự', index=True)
    action = fields.Selection(
        [('create', 'Tạo hồ sơ'), ('write', 'Sửa')], 'Thao tác', required=True)
    source = fields.Char('Nguồn', help='form / import / ...')
    field_name = fields.Char('Trường (kỹ thuật)')
    field_label = fields.Char('Trường')
    old_value = fields.Text('Giá trị cũ')
    new_value = fields.Text('Giá trị mới')
    effective_date = fields.Date('Ngày hiệu lực')
    user_id = fields.Many2one('res.users', 'Người sửa', readonly=True)
    create_date = fields.Datetime('Ngày ghi nhận', readonly=True)
