import unicodedata

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from ..dates import bangkok_today
from .hr_employee import EMPLOYEE_AUDITING, HR_GROUP

# Trường của hr.version được ghi nhật ký khi sửa trực tiếp hoặc tạo bản ghi công tác mới.
VERSION_AUDIT_FIELDS = ('department_id', 'job_id', 'date_version', 'vtvl_id', 'grade_id')

# A2: chỉ VTVL chuyên môn (CM76 - Giảng viên) có căn cứ tự gán bậc theo chức danh nghề nghiệp của giảng viên.
LECTURER_VTVL_CODE = 'CM76'
# (cụm từ đã chuẩn hóa không dấu/chữ thường, bậc); xét theo thứ tự, khớp đầu tiên thắng.
LECTURER_GRADE_RULES = (
    ('giang vien cao cap', 5),
    ('giao su', 5),            # Giáo sư, Phó Giáo sư (học hàm)
    ('giang vien chinh', 4),
    ('giang vien', 3),
)


def _plain(text):
    text = unicodedata.normalize('NFD', (text or '').replace('đ', 'd').replace('Đ', 'D'))
    return ''.join(ch for ch in text if unicodedata.category(ch) != 'Mn').casefold().strip()


class HrVersion(models.Model):
    """Ràng buộc dữ liệu nền và nhật ký thay đổi trên hr.version (CCCD, đơn vị, chức danh nằm ở đây)."""
    _inherit = 'hr.version'

    # Đợt H1: bản gốc mặc định theo ngày UTC; phiên bản công tác mới phải mang ngày Bangkok như mọi ngày hiệu lực khác.
    date_version = fields.Date(default=lambda self: bangkok_today(self.env))

    # ------------------------------------------------------------------
    # A2: vị trí việc làm (VTVL) và bậc nghề nghiệp. Nằm ở hr.version nên có lịch sử theo ngày hiệu lực như đơn vị, chức danh.
    # VTVL quản lý (QL) không có bậc riêng và KHÔNG chọn ở đây: chức vụ quản lý cấp ở Vai trò nhân sự.
    # ------------------------------------------------------------------
    vtvl_id = fields.Many2one(
        'edu.hr.vtvl', 'Vị trí việc làm (VTVL)', index=True, ondelete='restrict', groups=HR_GROUP,
        domain="[('vtvl_group', '!=', 'QL')]",
        help='VTVL chuyên môn, nghiệp vụ (CM) hoặc hỗ trợ (HT). VTVL quản lý (QL) không chọn ở đây.')
    grade_id = fields.Many2one(
        'edu.hr.grade', 'Bậc nghề nghiệp', index=True, ondelete='restrict', groups=HR_GROUP,
        domain="[('id', 'in', vtvl_grade_ids)]",
        help='Bậc nghề nghiệp (không phải bậc lương, học hàm, học vị hay chức vụ quản lý). Chỉ chọn trong các bậc của VTVL.')
    vtvl_grade_ids = fields.Many2many(related='vtvl_id.grade_ids', string='Các bậc của VTVL', readonly=True, groups=HR_GROUP)
    vtvl_group = fields.Selection(related='vtvl_id.vtvl_group', string='Nhóm VTVL', readonly=True, store=True, groups=HR_GROUP)
    grade_hint = fields.Char('Gợi ý về bậc', compute='_compute_grade_hint', groups=HR_GROUP)

    @api.model
    def _edu_grade_basis(self, vtvl, job_name, rank_name, job_title=''):
        """(bậc, căn cứ) theo chức danh nghề nghiệp; (None, '') nếu không có căn cứ rõ ràng. Có nhiều căn cứ (chức danh và
        học hàm) thì lấy bậc cao nhất, vì Giáo sư/Phó Giáo sư luôn là bậc 5 dù chức danh ghi "Giảng viên"."""
        if not vtvl or vtvl.code != LECTURER_VTVL_CODE:
            return None, ''
        best_level, best_basis = 0, ''
        for source, label in ((job_name, _('chức danh')), (job_title, _('chức danh')), (rank_name, _('học hàm'))):
            text = _plain(source)
            for phrase, level in LECTURER_GRADE_RULES:
                if text and phrase in text:
                    if level > best_level:
                        best_level, best_basis = level, '%s "%s"' % (label, source)
                    break
        grade = vtvl.grade_ids.filtered(lambda g: g.level == best_level)[:1] if best_level else None
        return (grade, best_basis) if grade else (None, '')

    def _edu_grade_suggestion(self):
        self.ensure_one()
        version = self.sudo()
        employee = version.employee_id
        return self._edu_grade_basis(
            version.vtvl_id, version.job_id.name, employee.academic_rank_id.name, employee.job_title)

    @api.depends('vtvl_id', 'grade_id', 'job_id', 'employee_id.job_title', 'employee_id.academic_rank_id')
    def _compute_grade_hint(self):
        for rec in self:
            hint = ''
            vtvl = rec.vtvl_id
            if vtvl and vtvl.grade_mode == 'inherit':
                hint = _('VTVL này giữ bậc của vị trí đang giữ, không nhập bậc riêng.')
            elif vtvl and not rec.grade_id and len(vtvl.grade_ids) > 1:
                hint = _('Chưa chọn bậc (VTVL %s có các bậc: %s).', vtvl.code,
                         ', '.join(str(level) for level in sorted(vtvl.grade_ids.mapped('level'))))
            elif vtvl and rec.grade_id:
                suggested, basis = rec._edu_grade_suggestion()
                if suggested and suggested != rec.grade_id:
                    hint = _('Bậc đang chọn (%(chosen)s) lệch với gợi ý theo %(basis)s: bậc %(suggested)s.',
                             chosen=rec.grade_id.level, basis=basis, suggested=suggested.level)
            rec.grade_hint = hint

    @api.constrains('vtvl_id', 'grade_id')
    def _check_vtvl_grade(self):
        for rec in self.sudo():
            vtvl, grade = rec.vtvl_id, rec.grade_id
            if vtvl and vtvl.vtvl_group == 'QL':
                raise ValidationError(_(
                    'VTVL quản lý (%s) không chọn trên hồ sơ: chức vụ quản lý cấp ở Vai trò nhân sự và không có bậc riêng.',
                    vtvl.code))
            if grade and not vtvl:
                raise ValidationError(_('Chọn bậc nghề nghiệp thì phải chọn VTVL trước.'))
            if vtvl and grade:
                if vtvl.grade_mode == 'inherit':
                    raise ValidationError(_('VTVL %s giữ bậc của vị trí đang giữ, không nhập bậc riêng.', vtvl.code))
                if grade not in vtvl.grade_ids:
                    raise ValidationError(_('Bậc %(grade)s không thuộc các bậc hợp lệ của VTVL %(code)s (%(valid)s).',
                                            grade=grade.level, code=vtvl.code,
                                            valid=', '.join(str(g.level) for g in vtvl.grade_ids.sorted('level'))))
                self._edu_check_quota_block(rec)

    @api.model
    def _edu_check_quota_block(self, rec):
        """Chỉ khi tham số `edu_hr.quota_block` bật (mặc định TẮT: vượt chỉ tiêu chỉ báo đỏ ở báo cáo): chặn đặt bậc làm vượt chỉ tiêu.
        Chỉ xét hồ sơ hiện tại của nhân sự đang công tác."""
        Quota = self.env['edu.hr.grade.quota']
        employee = rec.employee_id
        if (not Quota._edu_block_enabled() or not employee.staff_code or rec != employee.current_version_id
                or employee.work_status not in ('active', 'on_leave')):
            return
        message = Quota._edu_over_quota(rec.vtvl_id, rec.grade_id)
        if message:
            raise ValidationError(message)

    def _edu_auto_grade(self):
        """Chọn VTVL mà chưa có bậc: VTVL chỉ có MỘT bậc thì bậc đã xác định; CM76 thì tự gán theo chức danh nghề nghiệp
        (Giảng viên 3, Giảng viên chính 4, Giảng viên cao cấp/GS/PGS 5). Không bao giờ ghi đè bậc đã có; không có căn cứ rõ
        thì để trống (VTVL nhiều bậc không tự đoán). Có nhật ký như mọi thay đổi bậc."""
        for rec in self.sudo():
            if not rec.vtvl_id or rec.grade_id or rec.vtvl_id.grade_mode != 'own':
                continue
            if len(rec.vtvl_id.grade_ids) == 1:
                target = rec.vtvl_id.grade_ids
            else:
                target = rec._edu_grade_suggestion()[0]
            if target:
                basis = rec._edu_grade_suggestion()[1] if len(rec.vtvl_id.grade_ids) > 1 else _('VTVL chỉ có một bậc')
                rec.with_context(edu_hr_skip_audit=True).write({'grade_id': target.id})
                if rec.employee_id.staff_code:
                    self.env['edu.hr.audit.log'].sudo().create(rec._edu_version_audit_rows(
                        field_name='version.grade_id', field_label=_('Bậc nghề nghiệp (tự gán theo %s)', basis),
                        old_value='', new_value=target.display_name))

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
        if any(vals.get('vtvl_id') for vals in vals_list) and not self.env.context.get('edu_hr_defer_grade'):
            versions.filtered('vtvl_id')._edu_auto_grade()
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
        if vals.get('vtvl_id') and not vals.get('grade_id') and not self.env.context.get('edu_hr_defer_grade'):
            result = self._edu_write_tracked(vals)
            self.filtered('vtvl_id')._edu_auto_grade()
            return result
        return self._edu_write_tracked(vals)

    def _edu_write_tracked(self, vals):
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
