import logging
import re
from contextlib import contextmanager
from contextvars import ContextVar

from odoo import SUPERUSER_ID, _, api, fields, models, tools
from odoo.exceptions import AccessError, UserError, ValidationError

from ..dates import bangkok_today
from .process import in_system_operation
from .status_log import DEPARTURE_STATUS, WORK_STATUS

HR_GROUP = 'hr.group_hr_user'
EDU_HR_MANAGER = 'edu_hr.group_edu_hr_manager'
DEPARTURE_STATES = frozenset(status for status, _label in DEPARTURE_STATUS)
_CONFIRMED_DEPARTURE = ContextVar('edu_hr_confirmed_departure', default=None)
# Cổng xóa mềm cho mã máy chủ đã TỰ kiểm tra quyền (Trưởng/phó trong đơn vị). Không dùng context ORM vì
# context do máy khách gửi lên được.
_SOFT_DELETE_APPROVED = ContextVar('edu_hr_soft_delete_approved', default=None)
# Đang ghi qua hr.employee: hr.version bỏ qua nhật ký riêng vì hồ sơ đã ghi nhật ký các trường này.
EMPLOYEE_AUDITING = ContextVar('edu_hr_employee_auditing', default=False)
_DELETE_STAMP = frozenset({'deleted_at', 'deleted_by_id'})

_logger = logging.getLogger(__name__)


@contextmanager
def soft_delete_approved(env):
    """Chỉ gọi sau khi máy chủ đã kiểm tra người thao tác có quyền xóa hồ sơ này (ví dụ Trưởng/phó đơn vị)."""
    token = _SOFT_DELETE_APPROVED.set(env.cr)
    try:
        yield
    finally:
        _SOFT_DELETE_APPROVED.reset(token)

# Các trường được ghi vào nhật ký thay đổi (người sửa, thời điểm, trước/sau).
AUDIT_FIELDS = [
    'name', 'work_email', 'work_phone', 'staff_code', 'civil_servant_no', 'is_lecturer', 'is_staff',
    'department_id', 'job_id', 'job_title', 'position_title', 'position_id', 'degree_id', 'academic_rank_id',
    'lecturer_type_id', 'alias_name', 'sex', 'birthday', 'place_of_birth', 'native_place',
    'identification_id', 'ethnicity_id', 'religion_id', 'private_phone', 'private_street',
    'contact_address', 'tax_code', 'height', 'weight', 'health_status', 'blood_group',
    'work_status', 'work_status_date', 'work_status_reason', 'active', 'vtvl_id', 'grade_id',
]

EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')

# Giá trị định danh/thuế không ghi nguyên văn vào nhật ký: chỉ giữ 3 ký tự cuối để biết có đổi.
MASKED_AUDIT_FIELDS = frozenset({'identification_id', 'tax_code'})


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
    position_id = fields.Many2one('edu.hr.position', 'Chức vụ', index=True, groups=HR_GROUP)
    position_title = fields.Char(
        'Chức vụ (chữ, cũ)', groups=HR_GROUP,
        help='Trường chữ cũ, giữ để tương thích. Dùng "Chức vụ" (danh mục); hai trường được đồng bộ.')
    position_vtvl_code = fields.Char('Mã QL của chức vụ', related='position_id.vtvl_id.code', groups=HR_GROUP)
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
    work_status_date = fields.Date(
        'Ngày hiệu lực trạng thái', groups=HR_GROUP,
        help='Khi Admin lưu trạng thái nghỉ việc hoặc nghỉ hưu, quyết định xuất hiện trong danh sách. '
             'Ngày hiệu lực trong tương lai tạo quyết định Chờ hiệu lực.',
    )
    work_status_reason = fields.Char('Lý do trạng thái', groups=HR_GROUP)

    # --- Xóa mềm: tách khỏi nghỉ việc/hưu (hồ sơ nghỉ việc/hưu cũng bị lưu trữ nhưng KHÔNG có deleted_*) ---
    deleted_at = fields.Datetime(
        'Thời điểm xóa mềm', readonly=True, copy=False, index=True, groups=HR_GROUP,
        help='Có giá trị khi hồ sơ bị xóa mềm. Chỉ Admin khôi phục. Hồ sơ nghỉ việc/nghỉ hưu không có giá trị này.')
    deleted_by_id = fields.Many2one(
        'res.users', 'Người xóa mềm', readonly=True, copy=False, ondelete='set null', groups=HR_GROUP)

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
            # '=ilike' coi '%' và '_' là ký tự đại diện: thoát trước để so khớp đúng từng ký tự.
            pattern = email.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
            others = sudo.with_context(active_test=False).search(
                [('id', '!=', rec.id), ('work_email', '=ilike', pattern)])
            if any((o.work_email or '').strip().lower() == email for o in others):
                raise ValidationError(_('Email "%s" đã thuộc hồ sơ nhân sự khác.', email))

    # ------------------------------------------------------------------
    # Đợt H1: một cách tính "hôm nay" (giờ Bangkok) cho phiên bản công tác hiện hành
    # ------------------------------------------------------------------
    # Module `hr` của Odoo dùng ngày UTC (`fields.Date.today()`), còn edu_hr dùng ngày Bangkok. Từ 00:00 đến
    # 07:00 giờ Bangkok hai ngày lệch nhau, nên điều chuyển "hiệu lực hôm nay" ghi Đã áp dụng mà đơn vị hiện
    # hành chưa đổi. Ba hàm dưới đây đưa phần của `hr` về cùng ngày Bangkok (chỉ mở rộng bằng _inherit).
    @api.depends('version_ids.date_version', 'version_ids.active', 'active')
    def _compute_current_version_id(self):
        today = bangkok_today(self.env)
        for employee in self:
            version = self.env['hr.version'].search(
                [('employee_id', 'in', employee.ids), ('date_version', '<=', today)],
                order='date_version desc', limit=1)
            new_current_version = False
            if version:
                new_current_version = version
            elif employee.version_ids:
                new_current_version = employee.version_ids[0]
            # Như bản gốc: không gán lại nếu không đổi, để khỏi kích hoạt tính lại các trường phụ thuộc.
            if employee.current_version_id != new_current_version:
                employee.current_version_id = new_current_version

    def _get_version(self, date=None):
        """Bản gốc đặt mặc định `date=fields.Date.today()` ngay lúc nạp mã: ngày đó đứng yên đến khi khởi động lại."""
        return super()._get_version(date or bangkok_today(self.env))

    @api.model
    def _edu_refresh_current_versions(self):
        """Tính lại phiên bản hiện hành chỉ cho hồ sơ đang lệch: có phiên bản đã tới ngày (giờ Bangkok) mới hơn
        phiên bản đang là hiện hành. Rẻ (một câu SQL), chạy lặp an toàn; gọi từ cron 5 phút của điều chuyển để
        đúng 00:00 giờ Bangkok phiên bản mới thành hiện hành, không chờ cron hằng ngày của `hr`."""
        today = bangkok_today(self.env)
        self.env.flush_all()
        self.env.cr.execute("""
            SELECT e.id
              FROM hr_employee e
              LEFT JOIN hr_version cur ON cur.id = e.current_version_id
             WHERE e.active
               AND EXISTS (SELECT 1 FROM hr_version v
                            WHERE v.employee_id = e.id AND v.active AND v.date_version <= %(today)s
                              AND (cur.id IS NULL OR cur.date_version > %(today)s
                                   OR v.date_version > cur.date_version))
        """, {'today': today})
        ids = [row[0] for row in self.env.cr.fetchall()]
        if ids:
            self.sudo().browse(ids)._compute_current_version_id()
        return len(ids)

    @api.constrains('work_status', 'work_status_date', 'work_status_reason', 'staff_code')
    def _check_work_status(self):
        today = bangkok_today(self.env)
        for rec in self.sudo().filtered('staff_code'):
            if rec.work_status in DEPARTURE_STATES:
                if not rec.work_status_date:
                    raise ValidationError(_(
                        'Nhân sự %s: trạng thái "%s" bắt buộc có ngày hiệu lực.',
                        rec.staff_code, dict(WORK_STATUS)[rec.work_status]))
                if not rec.work_status_reason:
                    raise ValidationError(_(
                        'Nhân sự %s: trạng thái "%s" bắt buộc có lý do.',
                        rec.staff_code, dict(WORK_STATUS)[rec.work_status]))
            if rec.work_status in DEPARTURE_STATES and rec.work_status_date > today:
                raise ValidationError(_('Dùng Quyết định nghỉ việc và nghỉ hưu để đặt ngày hiệu lực trong tương lai.'))
            if rec.work_status == 'on_leave' and rec.work_status_date and rec.work_status_date > today:
                raise ValidationError(_(
                    'Nhân sự %s: ngày hiệu lực trạng thái nằm trong tương lai, '
                    'chưa được hỗ trợ ở phiên bản này.', rec.staff_code))

    @api.onchange('work_status')
    def _onchange_edu_departure_status(self):
        if self.work_status in DEPARTURE_STATES and self.work_status != self._origin.work_status:
            self.work_status_date = self.env['edu.hr.departure']._today()
            self.work_status_reason = False

    @api.onchange('vtvl_id')
    def _onchange_edu_vtvl_id(self):
        """Chọn VTVL: bỏ bậc không hợp lệ; VTVL một bậc thì bậc đã xác định; CM76 gợi ý theo chức danh nghề nghiệp.
        Máy chủ vẫn kiểm lại khi lưu (`hr.version._check_vtvl_grade`)."""
        vtvl = self.vtvl_id
        if self.grade_id and (not vtvl or self.grade_id not in vtvl.grade_ids):
            self.grade_id = False
        if vtvl and not self.grade_id and vtvl.grade_mode == 'own':
            if len(vtvl.grade_ids) == 1:
                self.grade_id = vtvl.grade_ids
            else:
                suggested, _basis = self.env['hr.version']._edu_grade_basis(
                    vtvl, self.job_id.name, self.academic_rank_id.name, self.job_title)
                if suggested:
                    self.grade_id = suggested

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
        # Chức vụ: danh mục là nguồn chính, chữ cũ được đồng bộ theo.
        return self.env['edu.hr.position']._edu_sync_title(vals)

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

    @staticmethod
    def _edu_mask(value):
        value = (value or '').strip()
        return ('***' + value[-3:]) if value else ''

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
                if fname in MASKED_AUDIT_FIELDS:
                    old, new = self._edu_mask(old), self._edu_mask(new)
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

    @api.model
    def _edu_own_profile(self):
        """Hồ sơ cá nhân theo người đăng nhập và công ty hiện tại."""
        user = self.env.user
        if not user.has_groups(','.join((
            EDU_HR_MANAGER, 'edu_hr.group_edu_hr_lecturer', 'edu_hr.group_edu_hr_staff',
        ))):
            raise AccessError(_('Bạn không có quyền truy cập Trang cá nhân.'))
        employee = user.employee_id
        if not employee or not employee.sudo().active:
            raise AccessError(_('Tài khoản của bạn chưa được liên kết với hồ sơ nhân sự.'))
        return employee

    def _edu_check_private_profile_access(self):
        if not self.env.user.has_group(EDU_HR_MANAGER):
            raise AccessError(_('Chỉ người phụ trách nhân sự được xem dữ liệu này.'))
        self.check_access('read')

    def edu_hr_work_timeline(self):
        """Timeline công tác của hồ sơ này (dùng trong báo cáo QWeb)."""
        self.ensure_one()
        self._edu_check_private_profile_access()
        return self.env['edu.hr.work.timeline']._edu_timeline_for(self)

    # ------------------------------------------------------------------
    # ORM overrides
    # ------------------------------------------------------------------
    def _edu_guard_position_write(self, vals):
        """P3 (chủ dự án chốt 15/12/2026): `position_id`/`position_title` chỉ được ghi từ Vai trò nhân sự hoặc quyết định
        điều chuyển (mã máy chủ trong `system_operation`). Giá trị không đổi hoặc để trống vẫn hợp lệ."""
        if self.env.su or in_system_operation(self.env):
            return
        if not ({'position_id', 'position_title'} & set(vals)):
            return
        for rec in (self.sudo() if self else [None]):
            old_id = rec.position_id.id if rec else False
            old_title = (rec.position_title or '').strip() if rec else ''
            if 'position_id' in vals and (vals['position_id'] or False) != (old_id or False):
                raise UserError(_('Chức vụ quản lý cấp ở Ma trận phân quyền (Vai trò nhân sự); không ghi trực tiếp vào hồ sơ.'))
            if 'position_title' in vals and ((vals['position_title'] or '').strip() != old_title):
                raise UserError(_('Chức vụ quản lý cấp ở Ma trận phân quyền (Vai trò nhân sự); không ghi trực tiếp vào hồ sơ.'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._edu_guard_position_write(vals)
            self._edu_clean_vals(vals)
        if any(vals.keys() & _DELETE_STAMP for vals in vals_list) and not self._edu_soft_delete_allowed():
            raise AccessError(_('Không được ghi trực tiếp dấu vết xóa mềm.'))
        auditing = EMPLOYEE_AUDITING.set(True)
        try:
            records = super(HrEmployee, self.with_context(edu_hr_defer_grade=True)).create(vals_list)
        finally:
            EMPLOYEE_AUDITING.reset(auditing)
        # Học hàm/chức danh nằm ở hồ sơ, được ghi SAU bản ghi công tác: tự gán bậc CM76 phải chạy lại khi đã đủ căn cứ.
        records._edu_regrade(vals_list)
        # Đọc trường edu_hr bằng sudo (không phụ thuộc quyền người gọi); ghi vẫn dùng quyền thật.
        managed = records.sudo().filtered('staff_code')
        if managed:
            departing = managed.filtered(lambda rec: rec.work_status in DEPARTURE_STATES)
            if departing:
                departing._edu_require_departure_admin()
                departing._edu_require_departure_decision()
            managed._edu_audit_log('create')
            pending = managed.filtered(lambda r: r.work_status != 'active')
            if pending:
                records.browse(pending.ids)._edu_apply_work_status({i: 'active' for i in pending.ids})
        return records

    def _edu_regrade(self, vals_list):
        """Có chọn VTVL mà không nêu bậc: tự gán bậc (VTVL một bậc, hoặc CM76 theo chức danh/học hàm) sau khi hồ sơ đã
        đủ dữ liệu. Không ghi đè bậc có sẵn."""
        if any(vals.get('vtvl_id') and not vals.get('grade_id') for vals in vals_list):
            self.sudo().mapped('version_id').filtered(lambda v: v.vtvl_id and not v.grade_id)._edu_auto_grade()

    def _edu_write_departure(self, decision, vals):
        self.ensure_one()
        # Keep other addons' write overrides and grant this exception only within this call.
        approval = _CONFIRMED_DEPARTURE.set((self.env.cr, self.id, decision.id))
        try:
            return self.write(vals)
        finally:
            _CONFIRMED_DEPARTURE.reset(approval)

    def write(self, vals):
        self._edu_guard_position_write(vals)
        vals = self._edu_clean_vals(dict(vals))
        if vals.keys() & _DELETE_STAMP and not self._edu_soft_delete_allowed():
            raise AccessError(_('Không được ghi trực tiếp dấu vết xóa mềm.'))
        if vals.get('work_status') in DEPARTURE_STATES:
            approval = _CONFIRMED_DEPARTURE.get() or (None, None, None)
            changing = self.sudo().filtered(
                lambda rec: (
                    (rec.env.cr, rec.id) != approval[:2] and vals.get('staff_code', rec.staff_code)
                    and rec.work_status != vals['work_status']
                ),
            )
            if changing and self.env['edu.hr.departure']._can_confirm_departure():
                employees = self.browse(changing.ids)
                remaining = self - employees
                if remaining:
                    remaining.write(vals)
                return employees._edu_confirm_profile_departure(vals)
            if changing:
                # Tới đây người gọi không phải Admin kiêm Phụ trách (nhánh trên đã xử lý): chặn mọi hồ sơ,
                # kể cả hồ sơ chưa có tài khoản (Q16, 10/12/2026).
                changing._edu_require_departure_admin()
                changing._edu_require_departure_decision(vals.get('user_id'))
        if vals.get('active') is False:
            deleting = self.sudo().filtered(
                lambda rec: rec.active and rec.staff_code
                and vals.get('work_status', rec.work_status) not in DEPARTURE_STATES)
            if deleting:
                # Lưu trữ hồ sơ không phải do nghỉ việc/hưu = xóa mềm: chỉ Admin hoặc mã máy chủ đã kiểm quyền.
                if not self._edu_soft_delete_allowed():
                    raise AccessError(_(
                        'Chỉ Admin hoặc Trưởng/phó đơn vị (trong đơn vị mình) được xóa hồ sơ nhân sự.'))
                targets = self.browse(deleting.ids)
                if targets != self:
                    (self - targets).write(vals)
                    return targets.write(vals)
                targets._edu_lock_accounts_for_deletion()
                vals = dict(vals, deleted_at=fields.Datetime.now(), deleted_by_id=self.env.uid)
        elif vals.get('active') is True:
            restoring = self.sudo().filtered(lambda rec: not rec.active and rec.deleted_at)
            if restoring:
                if not self._edu_restore_allowed():
                    raise AccessError(_('Chỉ Admin được khôi phục hồ sơ đã xóa.'))
                targets = self.browse(restoring.ids)
                if targets != self:
                    (self - targets).write(vals)
                    return targets.write(vals)
                vals = dict(vals, deleted_at=False, deleted_by_id=False)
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
        auditing = EMPLOYEE_AUDITING.set(True)
        try:
            res = super(HrEmployee, self.with_context(edu_hr_defer_grade=True)).write(vals)
        finally:
            EMPLOYEE_AUDITING.reset(auditing)
        self._edu_regrade([vals])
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
        if 'user_id' in vals and vals['user_id']:
            # B1: vai trò đã lưu từ trước nay có tài khoản thì sinh quyền theo phạm vi.
            self.env['edu.hr.role.assignment']._edu_sync_employees(self)
        return res

    # ------------------------------------------------------------------
    # Xóa mềm / khôi phục (tách khỏi nghỉ việc/nghỉ hưu)
    # ------------------------------------------------------------------
    @api.model
    def _edu_is_administrator(self):
        return self.env.user._edu_is_hr_admin()

    @api.model
    def _edu_soft_delete_allowed(self):
        """Admin, hoặc mã máy chủ đã kiểm quyền Trưởng/phó (cổng ContextVar), hoặc tiến trình hệ thống."""
        return (self.env.uid == SUPERUSER_ID or _SOFT_DELETE_APPROVED.get() is self.env.cr
                or self._edu_is_administrator())

    @api.model
    def _edu_restore_allowed(self):
        return self.env.uid == SUPERUSER_ID or self._edu_is_administrator()

    def _edu_lock_accounts_for_deletion(self):
        """Hồ sơ bị xóa mềm thì tài khoản liên kết chuyển Inactive (tạm khóa). Gặp tài khoản được bảo vệ
        (đang đăng nhập, quản trị, Phụ trách cuối) thì báo lỗi và hồ sơ KHÔNG bị xóa."""
        users = self.env['res.users'].sudo().browse(self.sudo().user_id.ids)
        users._edu_set_account_state('inactive', _('Hồ sơ nhân sự bị xóa mềm'), strict=True)

    def action_soft_delete(self):
        if not self._edu_is_administrator():
            raise AccessError(_('Chỉ Admin được xóa hồ sơ nhân sự từ màn hình này.'))
        self.check_access('write')
        self.lock_for_update(allow_referencing=True)
        for rec in self.sudo():
            if not rec.active or not rec.staff_code or rec.work_status in DEPARTURE_STATES:
                raise UserError(_(
                    'Chỉ xóa hồ sơ đang sử dụng, có mã nhân sự và chưa nghỉ việc/nghỉ hưu '
                    '(nghỉ việc/hưu xử lý bằng quyết định).'))
        self.write({'active': False})
        return True

    @api.ondelete(at_uninstall=False)
    def _edu_unlink_except_coded(self):
        """Hồ sơ đã có mã nhân sự không xóa cứng (kể cả sudo/Administrator): xóa mềm hoặc quyết định nghỉ việc/hưu.
        Chạy trước khi xóa bất cứ bản ghi nào nên cả lô bị từ chối nguyên vẹn. Không chặn khi gỡ cài đặt module."""
        coded = self.sudo().filtered('staff_code')
        if coded:
            raise UserError(_(
                'Không được xóa cứng hồ sơ nhân sự đã có mã nhân sự (%s). Hãy dùng chức năng Xóa mềm (Admin) hoặc '
                'quyết định nghỉ việc/nghỉ hưu; hồ sơ vẫn tra cứu được và khôi phục được.',
                ', '.join(coded[:5].mapped('staff_code')) + (', …' if len(coded) > 5 else '')))

    def unlink(self):
        """Lõi Odoo khai báo `hr_version.employee_id` ON DELETE SET NULL và không xóa version cùng hồ sơ: xóa hồ sơ
        (chỉ còn hồ sơ chưa có mã) làm các version thành bản ghi mồ côi. Xóa kèm version của chính các hồ sơ này."""
        versions = self.env['hr.version'].sudo().with_context(active_test=False).search([('employee_id', 'in', self.ids)])
        result = super().unlink()
        versions.invalidate_recordset()
        versions.exists().unlink()
        return result

    def action_restore(self):
        if not self._edu_restore_allowed():
            raise AccessError(_('Chỉ Admin được khôi phục hồ sơ đã xóa.'))
        self.check_access('write')
        self.lock_for_update(allow_referencing=True)
        for rec in self.sudo():
            if rec.active or not rec.deleted_at:
                raise UserError(_('Chỉ khôi phục được hồ sơ đã xóa mềm. Hồ sơ nghỉ việc/hưu không thuộc diện này.'))
        # Tài khoản liên kết vẫn Inactive: Admin mở lại riêng, không tự động.
        self.write({'active': True})
        return True

    @api.model
    def _edu_migrate_soft_delete(self):
        """Migration 2.10.0: hồ sơ có mã, đang lưu trữ nhưng trạng thái công tác là Đang công tác/Tạm nghỉ
        => coi là đã xóa mềm. Không biết người xóa thật nên ghi OdooBot; thời điểm lấy từ write_date.
        Hồ sơ lưu trữ do nghỉ việc/hưu giữ nguyên. Idempotent (chỉ chạm hồ sơ chưa có deleted_at)."""
        cr = self.env.cr
        cr.execute(
            "UPDATE hr_employee SET deleted_at = COALESCE(write_date, now() AT TIME ZONE 'UTC'), "
            "deleted_by_id = %s WHERE active IS NOT TRUE AND staff_code IS NOT NULL "
            "AND work_status IN ('active', 'on_leave') AND deleted_at IS NULL RETURNING id", [SUPERUSER_ID])
        ids = sorted(row[0] for row in cr.fetchall())
        self.invalidate_model(['deleted_at', 'deleted_by_id'])
        if ids:
            employees = self.sudo().with_context(active_test=False).browse(ids)
            self.env['edu.hr.audit.log'].sudo().create([{
                'employee_id': employee.id, 'employee_name': employee.name, 'staff_code': employee.staff_code,
                'action': 'write', 'source': 'migration', 'user_id': SUPERUSER_ID,
                'field_name': 'deleted_at', 'field_label': _('Xóa mềm (phân loại khi nâng cấp 2.10.0)'),
                'old_value': '', 'new_value': fields.Datetime.to_string(employee.deleted_at),
            } for employee in employees])
        _logger.info('edu_hr 2.10.0: phân loại xóa mềm %s hồ sơ (người xóa không rõ, ghi OdooBot): %s',
                     len(ids), ids)
        return {'soft_deleted': ids}

    # ------------------------------------------------------------------
    # Trạng thái công tác
    # ------------------------------------------------------------------
    def _edu_confirm_profile_departure(self, vals):
        decisions = self.env['edu.hr.departure']
        effective_date = vals.get('work_status_date', decisions._today())
        reason = (vals.get('work_status_reason') or '').strip()
        if not effective_date or not reason:
            raise ValidationError(_('Cần nhập ngày hiệu lực và lý do nghỉ việc hoặc nghỉ hưu.'))
        if 'active' in vals and any(employee.active != vals['active'] for employee in self):
            raise ValidationError(_('Trạng thái lưu trữ được cập nhật khi quyết định tới ngày hiệu lực.'))
        other_vals = {
            field_name: value for field_name, value in vals.items()
            if field_name not in ('work_status', 'work_status_date', 'work_status_reason')
        }
        self.check_access('write')
        if other_vals:
            self.write(other_vals)
        for employee in self:
            decisions.create({
                'employee_id': employee.id,
                'departure_type': vals['work_status'],
                'effective_date': effective_date,
                'reason': reason,
            }).action_confirm()
        return True

    @api.model
    def _edu_require_departure_admin(self):
        """Chuyển hồ sơ sang Đã nghỉ việc/Đã nghỉ hưu (sửa hồ sơ hoặc tạo mới ở trạng thái đó) chỉ dành cho
        Admin kiêm Phụ trách nhân sự, cùng điều kiện với quyết định nghỉ việc và nghỉ hưu (bước 9.1)."""
        self.env['edu.hr.departure']._check_administrator()

    def _edu_require_departure_decision(self, assigned_user_id=False):
        if self and (assigned_user_id or any(self.sudo().mapped('user_id'))):
            raise UserError(_('Dùng Quyết định nghỉ việc và nghỉ hưu để cập nhật hồ sơ đã có tài khoản.'))

    def action_edu_hr_departures(self):
        self.ensure_one()
        self.env['edu.hr.departure']._check_administrator()
        self.check_access('read')
        action = self.env['ir.actions.actions']._for_xml_id('edu_hr.action_edu_hr_departure')
        action['domain'] = [('employee_id', '=', self.id)]
        action['context'] = {'default_employee_id': self.id}
        return action

    def _edu_apply_work_status(self, previous):
        """Ghi lịch sử trạng thái; nghỉ việc/hưu thì lưu trữ hồ sơ (giữ để tra cứu)."""
        for rec in self:
            data = rec.sudo()          # đọc trường edu_hr bằng sudo; ghi/lưu trữ dùng quyền người gọi
            old = previous.get(rec.id, 'active')
            new = data.work_status
            if old == new:
                continue
            log = self.env['edu.hr.status.log'].sudo().create({
                'employee_id': rec.id,
                'staff_code': data.staff_code,
                'status_from': old,
                'status_to': new,
                'effective_date': data.work_status_date,
                'reason': data.work_status_reason,
                'user_id': self.env.user.id,
            })
            if new in DEPARTURE_STATES:
                decisions = self.env['edu.hr.departure'].sudo().with_context({})
                approval = _CONFIRMED_DEPARTURE.get() or (None, None, None)
                if (self.env.cr, rec.id) == approval[:2]:
                    decisions.browse(approval[2])._link_status_log(log)
                elif data.staff_code:
                    decisions._record_applied_status(log)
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
            elif old in DEPARTURE_STATES and not rec.active:
                rec.action_unarchive()
