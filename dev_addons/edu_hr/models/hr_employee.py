import re

from odoo import _, api, fields, models, tools
from odoo.exceptions import ValidationError

from .status_log import WORK_STATUS

HR_GROUP = 'hr.group_hr_user'

# Các trường được ghi vào nhật ký thay đổi (người sửa, thời điểm, trước/sau).
AUDIT_FIELDS = [
    'name', 'work_email', 'staff_code', 'civil_servant_no', 'is_lecturer', 'is_staff',
    'department_id', 'job_id', 'job_title', 'position_title', 'degree_id', 'academic_rank_id',
    'lecturer_type_id', 'alias_name', 'sex', 'birthday', 'place_of_birth', 'native_place',
    'identification_id', 'ethnicity_id', 'religion_id', 'private_phone', 'private_street',
    'contact_address', 'tax_code', 'height', 'weight', 'health_status', 'blood_group',
    'work_status', 'work_status_date', 'work_status_reason', 'active',
]

EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


class HrEmployee(models.Model):
    """Hồ sơ nhân sự trường: mở rộng hr.employee, không tạo model hồ sơ riêng."""
    _inherit = 'hr.employee'

    # QUY TẮC (xem docstring hr.employee): mọi trường chỉ có trên hr.employee, không có trên
    # hr.employee.public, phải có groups="hr.group_hr_user"; nếu không, người dùng thường đọc
    # tên nhân viên cũng bị AccessError vì Odoo prefetch cả các trường này.

    # --- Định danh ---
    staff_code = fields.Char('Mã nhân sự', copy=False, index=True, groups=HR_GROUP)
    civil_servant_no = fields.Char('Số hiệu công chức', copy=False, groups=HR_GROUP)
    # Loại nhân sự: lưu trên hồ sơ, độc lập với nhóm quyền của tài khoản.
    is_lecturer = fields.Boolean('Giảng viên', groups=HR_GROUP)
    is_staff = fields.Boolean('Chuyên viên', groups=HR_GROUP)
    staff_role = fields.Selection(
        [('lecturer', 'Giảng viên'), ('staff', 'Chuyên viên'), ('both', 'Cả hai')],
        'Loại nhân sự', compute='_compute_staff_role', store=True, index=True, groups=HR_GROUP)

    # --- Công tác và chuyên môn ---
    faculty_id = fields.Many2one(
        related='department_id.faculty_id', string='Khoa/Viện', groups=HR_GROUP)
    position_title = fields.Char('Chức vụ', groups=HR_GROUP)
    degree_id = fields.Many2one('edu.hr.degree', 'Học vị', groups=HR_GROUP)
    academic_rank_id = fields.Many2one('edu.hr.academic.rank', 'Học hàm', groups=HR_GROUP)
    lecturer_type_id = fields.Many2one('edu.hr.lecturer.type', 'Loại giảng viên', groups=HR_GROUP)

    # --- Thông tin cá nhân ---
    alias_name = fields.Char('Tên gọi khác', groups=HR_GROUP)
    native_place = fields.Char('Quê quán', groups=HR_GROUP)
    ethnicity_id = fields.Many2one('edu.hr.ethnicity', 'Dân tộc', groups=HR_GROUP)
    religion_id = fields.Many2one('edu.hr.religion', 'Tôn giáo', groups=HR_GROUP)
    contact_address = fields.Char('Địa chỉ liên lạc', groups=HR_GROUP)
    tax_code = fields.Char('Mã số thuế', groups=HR_GROUP)
    height = fields.Float('Chiều cao (cm)', groups=HR_GROUP)
    weight = fields.Float('Cân nặng (kg)', groups=HR_GROUP)
    health_status = fields.Char('Tình trạng sức khỏe', groups=HR_GROUP)
    blood_group = fields.Selection(
        [('A+', 'A+'), ('A-', 'A-'), ('B+', 'B+'), ('B-', 'B-'),
         ('AB+', 'AB+'), ('AB-', 'AB-'), ('O+', 'O+'), ('O-', 'O-')],
        'Nhóm máu', groups=HR_GROUP)

    # --- Trạng thái công tác (tách khỏi hợp đồng, thử việc, đăng nhập) ---
    work_status = fields.Selection(
        WORK_STATUS, 'Trạng thái công tác', default='active', required=True, index=True,
        groups=HR_GROUP)
    work_status_date = fields.Date('Ngày hiệu lực trạng thái', groups=HR_GROUP)
    work_status_reason = fields.Char('Lý do trạng thái', groups=HR_GROUP)

    _staff_code_uniq = models.Constraint(
        'unique (staff_code)',
        'Mã nhân sự phải duy nhất.',
    )
    _civil_servant_no_uniq = models.Constraint(
        'unique (civil_servant_no)',
        'Số hiệu công chức phải duy nhất.',
    )

    # ------------------------------------------------------------------
    # Compute / constraints
    # ------------------------------------------------------------------
    @api.depends('is_lecturer', 'is_staff')
    def _compute_staff_role(self):
        for rec in self.sudo():
            if rec.is_lecturer and rec.is_staff:
                rec.staff_role = 'both'
            elif rec.is_lecturer:
                rec.staff_role = 'lecturer'
            elif rec.is_staff:
                rec.staff_role = 'staff'
            else:
                rec.staff_role = False

    # Chỉ áp dụng cho hồ sơ do edu_hr quản lý (có mã nhân sự) để không phá các luồng chuẩn
    # của Odoo/OpenEduCat tạo hr.employee không có các trường này.
    @api.constrains('staff_code', 'is_lecturer', 'is_staff')
    def _check_staff_flags(self):
        for rec in self.sudo():
            if rec.staff_code and not (rec.is_lecturer or rec.is_staff):
                raise ValidationError(_(
                    'Nhân sự %s phải thuộc ít nhất một loại: Giảng viên hoặc Chuyên viên.',
                    rec.staff_code))

    @api.constrains('work_email', 'staff_code')
    def _check_edu_work_email(self):
        sudo = self.sudo()
        for rec in sudo.filtered('staff_code'):
            email = (rec.work_email or '').strip().lower()
            if not email:
                continue
            if not EMAIL_RE.match(email):
                raise ValidationError(_('Email "%s" không hợp lệ.', rec.work_email))
            others = sudo.with_context(active_test=False).search(
                [('id', '!=', rec.id), ('work_email', '!=', False)])
            if any((o.work_email or '').strip().lower() == email for o in others):
                raise ValidationError(_('Email "%s" đã thuộc hồ sơ nhân sự khác.', email))

    @api.constrains('work_status', 'work_status_date', 'work_status_reason', 'staff_code')
    def _check_work_status(self):
        today = fields.Date.context_today(self)
        for rec in self.sudo().filtered('staff_code'):
            if rec.work_status in ('resigned', 'retired'):
                if not rec.work_status_date:
                    raise ValidationError(_(
                        'Nhân sự %s: trạng thái "%s" bắt buộc có ngày hiệu lực.',
                        rec.staff_code, dict(WORK_STATUS)[rec.work_status]))
                if not rec.work_status_reason:
                    raise ValidationError(_(
                        'Nhân sự %s: trạng thái "%s" bắt buộc có lý do.',
                        rec.staff_code, dict(WORK_STATUS)[rec.work_status]))
            if rec.work_status != 'active' and rec.work_status_date and rec.work_status_date > today:
                raise ValidationError(_(
                    'Nhân sự %s: ngày hiệu lực trạng thái nằm trong tương lai, '
                    'chưa được hỗ trợ ở phiên bản này.', rec.staff_code))

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @api.model
    def _edu_clean_vals(self, vals):
        for key in ('staff_code', 'civil_servant_no'):
            if key in vals:
                vals[key] = (vals[key] or '').strip() or False
        if vals.get('work_email'):
            vals['work_email'] = vals['work_email'].strip().lower()
        return vals

    @api.model
    def _edu_next_staff_code(self):
        """Mã tiếp theo: số lớn nhất hiện có + 1, giữ độ rộng tối thiểu 4 chữ số."""
        rows = self.sudo().with_context(active_test=False).search_read(
            [('staff_code', '!=', False)], ['staff_code'])
        best, width = 0, 4
        for row in rows:
            code = row['staff_code']
            if code.isdigit():
                best = max(best, int(code))
                width = max(width, len(code))
        return str(best + 1).zfill(width)

    def _edu_audit_value(self, fname):
        self.ensure_one()
        field = self._fields[fname]
        try:
            val = self.sudo()[fname]
        except Exception:  # noqa: BLE001 - trường không đọc được thì coi như trống
            return ''
        if field.type == 'many2one':
            return val.display_name or ''
        if field.type in ('many2many', 'one2many'):
            return ', '.join(val.mapped('display_name'))
        if field.type == 'selection':
            return dict(field._description_selection(self.env)).get(val, val or '') or ''
        if field.type == 'boolean':
            return 'Có' if val else 'Không'
        if field.type == 'date':
            return fields.Date.to_string(val) if val else ''
        if val in (False, None):
            return ''
        return str(val)

    def _edu_audit_log(self, action, changes=None):
        """changes: {employee_id: [(fname, old, new)]}; action create ghi 1 dòng."""
        if self.env.context.get('edu_hr_skip_audit'):
            return
        source = self.env.context.get('edu_hr_source', 'form')
        vals_list = []
        for rec in self.sudo():
            base = {
                'employee_id': rec.id,
                'employee_name': rec.name,
                'staff_code': rec.staff_code,
                'action': action,
                'source': source,
                'user_id': self.env.user.id,
            }
            if action == 'create':
                vals_list.append(dict(base, field_label=_('Tạo hồ sơ')))
                continue
            for fname, old, new in (changes or {}).get(rec.id, []):
                vals_list.append(dict(
                    base,
                    field_name=fname,
                    field_label=self._fields[fname].string,
                    old_value=old,
                    new_value=new,
                    effective_date=rec.work_status_date if fname == 'work_status' else False,
                ))
        if vals_list:
            self.env['edu.hr.audit.log'].sudo().create(vals_list)

    # ------------------------------------------------------------------
    # ORM overrides
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._edu_clean_vals(vals)
        records = super().create(vals_list)
        # Đọc trường edu_hr bằng sudo (không phụ thuộc quyền người gọi); ghi vẫn dùng quyền thật.
        managed = records.sudo().filtered('staff_code')
        if managed:
            managed._edu_audit_log('create')
            pending = managed.filtered(lambda r: r.work_status != 'active')
            if pending:
                records.browse(pending.ids)._edu_apply_work_status({i: 'active' for i in pending.ids})
        return records

    def write(self, vals):
        vals = self._edu_clean_vals(dict(vals))
        audited = [f for f in vals if f in AUDIT_FIELDS]
        old_values = {}
        if audited and not self.env.context.get('edu_hr_skip_audit'):
            old_values = {
                rec.id: {f: rec._edu_audit_value(f) for f in audited}
                for rec in self.sudo() if rec.staff_code or 'staff_code' in vals
            }
        status_before = {}
        if 'work_status' in vals:
            status_before = {rec.id: rec.work_status for rec in self.sudo()}
        res = super().write(vals)
        if old_values:
            changes = {}
            for rec in self.sudo():
                if rec.id not in old_values:
                    continue
                for fname in audited:
                    new = rec._edu_audit_value(fname)
                    old = old_values[rec.id][fname]
                    if new != old:
                        changes.setdefault(rec.id, []).append((fname, old, new))
            self.filtered(lambda r: r.id in changes)._edu_audit_log('write', changes)
        if status_before:
            self._edu_apply_work_status(status_before)
        return res

    # ------------------------------------------------------------------
    # Trạng thái công tác
    # ------------------------------------------------------------------
    def _edu_apply_work_status(self, previous):
        """Ghi lịch sử trạng thái; nghỉ việc/hưu thì lưu trữ hồ sơ (giữ để tra cứu)."""
        for rec in self:
            data = rec.sudo()          # đọc trường edu_hr bằng sudo; ghi/lưu trữ dùng quyền người gọi
            old = previous.get(rec.id, 'active')
            new = data.work_status
            if old == new:
                continue
            self.env['edu.hr.status.log'].sudo().create({
                'employee_id': rec.id,
                'staff_code': data.staff_code,
                'status_from': old,
                'status_to': new,
                'effective_date': data.work_status_date,
                'reason': data.work_status_reason,
                'user_id': self.env.user.id,
            })
            if new in ('resigned', 'retired'):
                xmlid = 'hr.departure_resigned' if new == 'resigned' else 'hr.departure_retired'
                reason = self.env.ref(xmlid, raise_if_not_found=False)
                dep_vals = {
                    'departure_date': data.work_status_date,
                    'departure_description': tools.plaintext2html(data.work_status_reason or ''),
                }
                if reason:
                    dep_vals['departure_reason_id'] = reason.id
                rec.with_context(edu_hr_skip_audit=True).write(dep_vals)
                if rec.active:
                    rec.with_context(no_wizard=True).action_archive()
            elif old in ('resigned', 'retired') and not rec.active:
                rec.action_unarchive()
