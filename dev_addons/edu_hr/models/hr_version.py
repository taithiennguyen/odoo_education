from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from ..dates import bangkok_today
from .hr_employee import EMPLOYEE_AUDITING

# Trường của hr.version được ghi nhật ký khi sửa trực tiếp hoặc tạo bản ghi công tác mới.
VERSION_AUDIT_FIELDS = ('department_id', 'job_id', 'date_version')


class HrVersion(models.Model):
    """Ràng buộc dữ liệu nền và nhật ký thay đổi trên hr.version (CCCD, đơn vị, chức danh nằm ở đây)."""
    _inherit = 'hr.version'

    # Đợt H1: bản gốc mặc định theo ngày UTC; phiên bản công tác mới phải mang ngày Bangkok như mọi ngày hiệu lực khác.
    date_version = fields.Date(default=lambda self: bangkok_today(self.env))

    # ------------------------------------------------------------------
    # Nhật ký thay đổi bản ghi công tác (B3-5)
    # ------------------------------------------------------------------
    def _edu_version_value(self, fname):
        self.ensure_one()
        value = self.sudo()[fname]
        if self._fields[fname].type == 'many2one':
            return value.display_name or ''
        if self._fields[fname].type == 'date':
            return fields.Date.to_string(value) if value else ''
        return str(value or '')

    def _edu_version_audit_enabled(self):
        """Ghi nhật ký riêng cho hr.version khi thay đổi KHÔNG đi qua hr.employee (đã có nhật ký hồ sơ)."""
        return not EMPLOYEE_AUDITING.get() and not self.env.context.get('edu_hr_skip_audit')

    def _edu_version_audit_rows(self, **extra):
        source = self.env.context.get('edu_hr_source', 'hr_version')
        return {
            'employee_id': self.employee_id.id, 'employee_name': self.employee_id.name,
            'staff_code': self.employee_id.staff_code, 'action': 'write', 'source': source,
            'user_id': self.env.user.id, 'effective_date': self.date_version, **extra,
        }

    @api.model_create_multi
    def create(self, vals_list):
        versions = super().create(vals_list)
        if versions._edu_version_audit_enabled():
            rows = []
            for version in versions.sudo().filtered(lambda v: v.employee_id.staff_code):
                rows.append(version._edu_version_audit_rows(
                    field_name='version.create', field_label=_('Tạo bản ghi công tác'),
                    old_value='', new_value=_(
                        'từ %s: %s / %s',
                        version._edu_version_value('date_version'),
                        version._edu_version_value('department_id') or '-',
                        version._edu_version_value('job_id') or '-')))
            if rows:
                self.env['edu.hr.audit.log'].sudo().create(rows)
        return versions

    def write(self, vals):
        tracked = [fname for fname in VERSION_AUDIT_FIELDS if fname in vals]
        if not tracked or not self._edu_version_audit_enabled():
            return super().write(vals)
        managed = self.sudo().filtered(lambda v: v.employee_id.staff_code)
        before = {v.id: {f: v._edu_version_value(f) for f in tracked} for v in managed}
        result = super().write(vals)
        rows = []
        for version in managed:
            for fname in tracked:
                old, new = before[version.id][fname], version._edu_version_value(fname)
                if old != new:
                    rows.append(version._edu_version_audit_rows(
                        field_name='version.' + fname, field_label=_('%s (bản ghi công tác)', self._fields[fname].string),
                        old_value=old, new_value=new))
        if rows:
            self.env['edu.hr.audit.log'].sudo().create(rows)
        return result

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
