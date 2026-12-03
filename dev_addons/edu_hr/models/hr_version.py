from odoo import _, api, models
from odoo.exceptions import ValidationError


class HrVersion(models.Model):
    """Ràng buộc dữ liệu nền trên hr.version (CCCD nằm ở đây, không phải trên hr.employee)."""
    _inherit = 'hr.version'

    @staticmethod
    def _edu_norm_identification(value):
        return (value or '').strip().lower()

    @api.constrains('identification_id')
    def _check_edu_identification_unique(self):
        """CCCD duy nhất giữa các hồ sơ do edu_hr quản lý; để trống thì bỏ qua.

        Các version của cùng một hồ sơ được phép mang cùng CCCD (create_version sao chép). Hồ sơ đã
        lưu trữ (nghỉ việc, xóa) vẫn được tính.
        """
        sudo = self.sudo().with_context(active_test=False)
        for version in sudo:
            key = self._edu_norm_identification(version.identification_id)
            employee = version.employee_id
            if not key or not employee.staff_code:
                continue
            # '=ilike' coi '%' và '_' là ký tự đại diện: thoát trước để so khớp đúng từng ký tự.
            pattern = key.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
            others = sudo.search([
                ('employee_id', '!=', employee.id),
                ('employee_id', '!=', False),
                ('identification_id', '=ilike', pattern),
            ], limit=1)
            if others and self._edu_norm_identification(others.identification_id) == key:
                raise ValidationError(_('CCCD đã thuộc hồ sơ nhân sự khác.'))
