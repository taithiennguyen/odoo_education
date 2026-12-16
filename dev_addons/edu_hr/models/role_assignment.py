# -*- coding: utf-8 -*-
"""Vai trò nhân sự (B1): NGUỒN DUY NHẤT của vai quản lý (Hiệu trưởng, Phó HT, Trưởng/Phó đơn vị, Thư ký khoa).

Quyết định của chủ dự án (15/12/2026):
- Chỉ Admin kiêm Phụ trách (`res.users._edu_is_hr_admin()`) tạo/sửa được, kiểm ở máy chủ nên chặn cả ORM lẫn RPC;
  Trưởng khoa, Hiệu trưởng và mọi vai khác đều bị từ chối. Mã máy chủ dùng sudo (không có đường nào từ máy khách).
- Mỗi vai biên dịch ra một dòng `edu.hr.scope.grant` (dùng lại `edu.hr.scope.auto._role_for`, không viết lại logic vai),
  có hiệu lực ngay, không cần duyệt thêm. Chưa có tài khoản: vai vẫn lưu ("Chờ tài khoản"), quyền sinh khi tài khoản được
  cấp/liên kết. Tài khoản quản trị hoặc HR rộng: vai lưu ở trạng thái "Tạm treo" (quyền phạm vi không áp dụng cho họ).
- Chức vụ một người (Hiệu trưởng, Trưởng đơn vị): máy chủ chặn hai người cùng giữ trong cùng khoảng ngày; đổi người bằng
  `replace_holder` (người cũ kết thúc ngày hiệu lực mới - 1, người mới có hiệu lực, một transaction). Phó và Thư ký khoa
  cho nhiều người, cảnh báo khi quá 2.
- Một vai quản lý mỗi người ở mỗi đơn vị (chủ dự án chốt 15/12/2026): cấp vai quản lý mới (Trưởng thay Phó, Phó thay Trưởng,
  Thư ký khoa...) thì mọi vai quản lý KHÁC của chính người đó ở CÙNG đơn vị (kể cả dòng quyền cấp tay) tự kết thúc ở ngày
  hiệu lực mới - 1, dùng số quyết định của vai mới, cùng một transaction (`_edu_assign`). Vai ở đơn vị khác và vai chuyên
  môn (Giảng viên, Chuyên viên là cờ hồ sơ) không bị đụng.
- Kết thúc vai: bắt buộc ngày kết thúc và số quyết định miễn nhiệm; không xóa lịch sử; không đụng VTVL hay bậc.
- Mỗi vai tự tạo một dòng Bổ nhiệm CHỈ ĐỌC liên kết `assignment_id`. Dòng Bổ nhiệm nhập tay KHÔNG BAO GIỜ đổi quyền
  (không có đường nào từ Bổ nhiệm sang quyền: đây là chỗ chặn việc người giữ quyền tự nâng quyền cho người khác).
- `hr.employee.position_id` (P3) chỉ được ghi từ vai trò (hoặc quyết định điều chuyển), xem `EduHrEmployee`.
"""
import logging
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError

from ..dates import bangkok_today
from .hr_employee import DEPARTURE_STATES
from .process import system_operation
from .scope_grant import ROLE_SELECTION, ROLE_UNIT_TYPES, SCHOOL_ROLE_KEYS, SECRETARY_ROLE

_logger = logging.getLogger(__name__)

SCHOOL_POSITIONS = {'rector': 'position_hieu_truong', 'vice_rector': 'position_pho_hieu_truong'}
SECRETARY_POSITION = 'position_thu_ky_khoa'
SOURCES = [('matrix', 'Ma trận phân quyền'), ('transfer', 'Điều chuyển lên chức vụ'), ('import', 'Nhập Excel')]
# Nguồn do Admin kiêm Phụ trách nhập trực tiếp (Ma trận, sheet "Vai và kiêm nhiệm" của tệp nhân sự - đợt 2.21): cùng quy tắc
# đồng bộ Bổ nhiệm và "Hủy vai nhập nhầm" trong 24 giờ. Vai sinh từ điều chuyển xử lý ở quyết định điều chuyển.
DIRECT_SOURCES = ('matrix', 'import')
STATES = [
    ('pending', 'Chờ hiệu lực'), ('waiting', 'Chờ tài khoản'), ('suspended', 'Tạm treo'),
    ('effective', 'Đang có hiệu lực'), ('ended', 'Đã kết thúc'),
]
WARN_MORE_THAN = 2          # Phó/Thư ký khoa: cảnh báo khi quá số này (H4, chờ trường xác nhận)
IMMUTABLE = frozenset({'employee_id', 'role', 'department_id', 'date_from', 'source', 'source_transfer_id', 'company_id'})
AUDIT_SOURCE = 'role_assignment'


def is_single_holder(role):
    """Hiệu trưởng và Trưởng đơn vị chỉ có MỘT người giữ tại một thời điểm."""
    return role == 'rector' or (role or '').startswith('head_')


def role_priority(role):
    if role == 'rector':
        return 0
    if role == 'vice_rector':
        return 1
    if (role or '').startswith('head_'):
        return 2
    if (role or '').startswith('deputy_'):
        return 3
    return 4


def _overlap(date_from, date_to, other_from, other_to):
    """Hai khoảng ngày [từ, đến] (đến trống = không giới hạn) có giao nhau không."""
    return (not other_to or other_to >= date_from) and (not date_to or date_to >= other_from)


class EduHrRoleAssignment(models.Model):
    _name = 'edu.hr.role.assignment'
    _inherit = ['edu.hr.attachment.mixin']
    _description = 'Vai trò nhân sự'
    _order = 'date_from desc, id desc'

    employee_id = fields.Many2one('hr.employee', 'Nhân sự', required=True, index=True, ondelete='restrict')
    staff_code = fields.Char('Mã nhân sự', related='employee_id.staff_code', store=True)
    company_id = fields.Many2one('res.company', 'Công ty', required=True, index=True,
                                 default=lambda self: self.env.company)
    role = fields.Selection(ROLE_SELECTION, 'Loại vai', required=True, index=True)
    department_id = fields.Many2one('hr.department', 'Đơn vị', index=True, ondelete='restrict')
    position_id = fields.Many2one(
        'edu.hr.position', 'Chức danh', compute='_compute_position_id', store=True, readonly=True, index=True,
        help='Suy ra từ loại vai và loại đơn vị (ánh xạ Phụ lục B, kể cả ngoại lệ Văn phòng Đảng ủy); không nhập tay.')
    vtvl_code = fields.Char('Mã QL', related='position_id.vtvl_id.code')
    date_from = fields.Date('Hiệu lực từ', required=True, index=True,
                            default=lambda self: bangkok_today(self.env))
    date_to = fields.Date('Kết thúc đến hết ngày')
    decision_no = fields.Char('Số quyết định bổ nhiệm')
    end_decision_no = fields.Char('Số quyết định miễn nhiệm')
    note = fields.Text('Ghi chú')
    source = fields.Selection(SOURCES, 'Nguồn', required=True, default='matrix', index=True)
    source_transfer_id = fields.Many2one('edu.hr.transfer', 'Quyết định điều chuyển', ondelete='set null', index=True)
    appointment_id = fields.Many2one('edu.hr.appointment', 'Bổ nhiệm (chỉ đọc)', ondelete='set null', index=True)
    grant_id = fields.Many2one('edu.hr.scope.grant', 'Quyền theo phạm vi', ondelete='set null', index=True)
    grant_created = fields.Boolean(
        'Quyền do vai này tạo', default=False,
        help='Đúng: dòng quyền do vai này sinh ra nên kết thúc cùng vai. Sai: vai chỉ liên kết với dòng quyền cấp tay '
             'đã có, hệ thống không đổi dòng quyền đó.')
    appointment_created = fields.Boolean(
        'Bổ nhiệm do vai này tạo', default=False, copy=False,
        help='Đúng: dòng Bổ nhiệm chỉ đọc do chính vai này sinh ra (gỡ cùng vai khi hủy nhập nhầm). Sai: vai nhận lại một '
             'dòng Bổ nhiệm có từ trước, hệ thống không xóa dòng đó.')
    replaced_by_id = fields.Many2one('edu.hr.role.assignment', 'Được thay bởi', ondelete='set null', readonly=True)
    replaces_ids = fields.One2many('edu.hr.role.assignment', 'replaced_by_id', 'Đã thay', readonly=True)
    active = fields.Boolean('Đang sử dụng', default=True)
    state = fields.Selection(STATES, 'Trạng thái', compute='_compute_state')
    warning = fields.Char('Cảnh báo', compute='_compute_warning')

    # ------------------------------------------------------------------
    # Tính toán
    # ------------------------------------------------------------------
    @api.depends('employee_id.name', 'role', 'department_id.name')
    def _compute_display_name(self):
        # Không có trường `name`: các ô liên kết ("Được thay bởi", ...) từng hiện "edu.hr.role.assignment,5".
        labels = dict(ROLE_SELECTION)
        for rec in self:
            parts = [rec.employee_id.name, labels.get(rec.role), rec.department_id.name]
            rec.display_name = ' – '.join(filter(None, parts)) or _('Vai trò nhân sự')
    @api.model
    def _position_for(self, role, unit):
        """Chức danh (chức vụ gắn mã QL) của vai tại đơn vị, hoặc bản ghi rỗng."""
        Position = self.env['edu.hr.position']
        if role in SCHOOL_POSITIONS:
            return self.env.ref('edu_hr.%s' % SCHOOL_POSITIONS[role], raise_if_not_found=False) or Position
        if role == SECRETARY_ROLE:
            return self.env.ref('edu_hr.%s' % SECRETARY_POSITION, raise_if_not_found=False) or Position
        if not role or not unit:
            return Position
        head, deputy = unit._edu_manager_positions()
        return head if role.startswith('head_') else deputy

    @api.depends('role', 'department_id', 'department_id.unit_type_id', 'department_id.unit_type_id.head_position_id',
                 'department_id.unit_type_id.deputy_position_id', 'department_id.head_position_id',
                 'department_id.deputy_position_id')
    def _compute_position_id(self):
        for rec in self:
            rec.position_id = rec._position_for(rec.role, rec.department_id)

    @api.depends('active', 'date_from', 'date_to', 'employee_id.user_id', 'grant_id', 'grant_id.effective_state',
                 'grant_id.active')
    def _compute_state(self):
        today = bangkok_today(self.env)
        Grant = self.env['edu.hr.scope.grant']
        for rec in self:
            if not rec.active or (rec.date_to and rec.date_to < today):
                rec.state = 'ended'
            elif rec.date_from > today:
                rec.state = 'pending'
            else:
                user = rec.employee_id.sudo().user_id
                if not user:
                    rec.state = 'waiting'
                elif Grant._wide_rights(user):
                    rec.state = 'suspended'
                elif rec.grant_id and rec.grant_id.sudo().effective_state == 'effective':
                    rec.state = 'effective'
                else:
                    rec.state = 'waiting'

    @api.depends('role', 'department_id', 'date_from', 'date_to', 'active')
    def _compute_warning(self):
        today = bangkok_today(self.env)
        for rec in self:
            rec.warning = False
            if not rec.active or is_single_holder(rec.role) or not rec.id:
                continue
            count = self.sudo().search_count([
                ('role', '=', rec.role), ('department_id', '=', rec.department_id.id or False),
                ('active', '=', True), ('date_from', '<=', today),
                '|', ('date_to', '=', False), ('date_to', '>=', today)])
            if count > WARN_MORE_THAN:
                rec.warning = _('Đơn vị đang có %(count)s người cùng giữ vai này (khuyến nghị tối đa %(max)s); '
                                'hãy kiểm tra lại.', count=count, max=WARN_MORE_THAN)

    # ------------------------------------------------------------------
    # Quyền ghi: chỉ Admin kiêm Phụ trách (ORM và RPC đều đi qua đây)
    # ------------------------------------------------------------------
    def _edu_require_hr_admin(self):
        if self.env.su:
            return
        if not self.env.user._edu_is_hr_admin():
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự được cấp, thay, kết thúc vai trò.'))

    # ------------------------------------------------------------------
    # Chuẩn hóa và kiểm tra
    # ------------------------------------------------------------------
    @api.model
    def _edu_prepare_vals(self, vals):
        vals = dict(vals)
        for key in ('decision_no', 'end_decision_no'):
            if isinstance(vals.get(key), str):
                vals[key] = vals[key].strip() or False
        position_id = vals.pop('position_id', False)
        if not vals.get('role'):
            if not position_id:
                raise ValidationError(_('Cần chọn loại vai hoặc chức danh.'))
            unit = self.env['hr.department'].browse(vals.get('department_id') or 0)
            role, problem = self.env['edu.hr.scope.auto']._role_for(self.env['edu.hr.position'].browse(position_id), unit)
            if not role:
                raise ValidationError(problem or _('Chức danh này không tương ứng với vai quản lý nào.'))
            vals['role'] = role
        elif position_id:
            unit = self.env['hr.department'].browse(vals.get('department_id') or 0)
            if self._position_for(vals['role'], unit).id != position_id:
                raise ValidationError(_('Chức danh không khớp với loại vai và đơn vị đã chọn.'))
        if vals['role'] in SCHOOL_ROLE_KEYS:
            vals['department_id'] = False
        return vals

    @api.constrains('role', 'department_id', 'company_id', 'employee_id', 'active')
    def _check_role_unit(self):
        for rec in self.filtered('active'):
            employee = rec.employee_id.sudo()
            if not employee.active or employee.work_status in DEPARTURE_STATES:
                raise ValidationError(_('Không cấp vai cho nhân sự đã nghỉ việc/nghỉ hưu hoặc hồ sơ đã lưu trữ.'))
            if rec.role in SCHOOL_ROLE_KEYS:
                if rec.department_id:
                    raise ValidationError(_('Vai Hiệu trưởng/Phó Hiệu trưởng là toàn trường, không gắn với đơn vị.'))
                continue
            unit_type = self.env.ref('edu_hr.unit_type_' + ROLE_UNIT_TYPES[rec.role])
            if (not rec.department_id or not rec.department_id.active
                    or rec.department_id.unit_type_id != unit_type
                    or rec.department_id.company_id != rec.company_id):
                raise ValidationError(_('Chọn đơn vị đang hoạt động, đúng loại vai (%(type)s) và đúng công ty.',
                                        type=unit_type.name))
            if not rec.position_id:
                raise ValidationError(_('Không xác định được chức danh (mã QL) của vai này tại đơn vị "%s".',
                                        rec.department_id.name))

    @api.constrains('date_from', 'date_to', 'decision_no', 'end_decision_no', 'source')
    def _check_dates_and_decisions(self):
        for rec in self:
            if rec.date_to and rec.date_to < rec.date_from:
                raise ValidationError(_('Ngày kết thúc phải từ ngày hiệu lực trở đi.'))
            if rec.source != 'transfer' and not (rec.decision_no or '').strip():
                raise ValidationError(_('Số quyết định bổ nhiệm là bắt buộc.'))
            if rec.date_to and not (rec.end_decision_no or '').strip():
                raise ValidationError(_('Kết thúc vai bắt buộc có số quyết định miễn nhiệm (cùng ngày kết thúc).'))
            if (rec.end_decision_no or '').strip() and not rec.date_to:
                raise ValidationError(_('Có số quyết định miễn nhiệm thì phải có ngày kết thúc.'))

    @api.constrains('employee_id', 'role', 'department_id', 'date_from', 'date_to', 'active')
    def _check_overlap(self):
        """Máy chủ chặn: cùng một người giữ trùng vai/đơn vị; hai người cùng giữ chức vụ một người (khoảng ngày giao nhau)."""
        for rec in self.filtered('active'):
            others = self.sudo().search([
                ('id', '!=', rec.id), ('active', '=', True), ('role', '=', rec.role),
                ('department_id', '=', rec.department_id.id or False)])
            for other in others:
                if not _overlap(rec.date_from, rec.date_to, other.date_from, other.date_to):
                    continue
                if other.employee_id == rec.employee_id:
                    raise ValidationError(_('%(name)s đã có vai này tại đơn vị trong khoảng ngày giao nhau (từ %(day)s).',
                                            name=rec.employee_id.name, day=other.date_from))
                if is_single_holder(rec.role):
                    raise ValidationError(_(
                        'Chức vụ này chỉ có một người giữ: %(name)s đang giữ (từ %(day)s). '
                        'Hãy dùng "Thay thế" để kết thúc người cũ và đặt người mới trong cùng một thao tác.',
                        name=other.employee_id.name, day=other.date_from))

    # ------------------------------------------------------------------
    # ORM
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        self._edu_require_hr_admin()
        vals_list = [self._edu_prepare_vals(vals) for vals in vals_list]
        records = super().create(vals_list)
        for rec in records:
            rec._edu_after_create()
        return records

    def write(self, vals):
        self._edu_require_hr_admin()
        if not self.env.su and IMMUTABLE & set(vals):
            raise ValidationError(_('Không đổi nhân sự, loại vai, đơn vị, ngày hiệu lực của vai đã ghi; hãy kết thúc vai '
                                    'này rồi tạo vai mới.'))
        result = super().write(vals)
        if {'date_to', 'end_decision_no', 'active'} & set(vals):
            self._edu_after_change()
        return result

    def unlink(self):
        if not self.env.su:
            raise AccessError(_('Không xóa lịch sử vai trò; hãy kết thúc vai bằng ngày kết thúc và số quyết định miễn nhiệm.'))
        return super().unlink()

    def _edu_write_raw(self, vals):
        """Ghi không qua kiểm quyền/kéo theo (chỉ mã máy chủ gọi, sau khi đã tự kiểm)."""
        return super(EduHrRoleAssignment, self.sudo()).write(vals)

    # ------------------------------------------------------------------
    # Nhật ký
    # ------------------------------------------------------------------
    def _edu_audit(self, label, old, new):
        for rec in self.sudo():
            employee = rec.employee_id
            self.env['edu.hr.audit.log'].sudo().create({
                'employee_id': employee.id, 'employee_name': employee.name, 'staff_code': employee.staff_code,
                'action': 'write', 'source': AUDIT_SOURCE, 'user_id': self.env.user.id,
                'field_name': '%s:%d' % (AUDIT_SOURCE, rec.id), 'field_label': label,
                'old_value': old, 'new_value': new, 'effective_date': rec.date_from,
            })

    def _edu_describe(self):
        self.ensure_one()
        labels = dict(self._fields['role']._description_selection(self.env))
        unit = self.department_id.name or _('toàn trường')
        return '%s (%s), từ %s%s' % (labels.get(self.role, self.role), unit, self.date_from,
                                      ', đến %s' % self.date_to if self.date_to else '')

    # ------------------------------------------------------------------
    # Sau khi tạo / đổi
    # ------------------------------------------------------------------
    def _edu_after_create(self):
        self.ensure_one()
        self._edu_audit(_('Vai trò nhân sự (cấp)'), '', '%s; QĐ %s' % (self._edu_describe(), self.decision_no or ''))
        self._edu_link_appointment()
        self._edu_sync_grant()
        self._edu_refresh_employee_position()

    def _edu_after_change(self):
        for rec in self.sudo():
            rec._edu_audit(_('Vai trò nhân sự (kết thúc/đổi)'), '',
                           '%s; QĐ miễn nhiệm %s' % (rec._edu_describe(), rec.end_decision_no or ''))
            rec._edu_sync_appointment()
            rec._edu_sync_grant()
            rec._edu_refresh_employee_position()

    # -------------------- Bổ nhiệm chỉ đọc --------------------
    def _edu_link_appointment(self):
        """Tạo (hoặc nhận lại) dòng Bổ nhiệm chỉ đọc của vai. Bổ nhiệm KHÔNG sinh quyền, chỉ ghi nhận quyết định."""
        self.ensure_one()
        rec = self.sudo()
        if rec.appointment_id:
            return
        appointment = False
        if rec.source == 'transfer' and rec.source_transfer_id.appointment_id:
            appointment = rec.source_transfer_id.appointment_id.sudo()
        with system_operation(self.env):
            Appointment = self.env['edu.hr.appointment'].sudo().with_context(active_test=False)
            if not appointment:
                appointment = Appointment.search([
                    ('employee_id', '=', rec.employee_id.id), ('department_id', '=', rec.department_id.id or False),
                    ('position_id', '=', rec.position_id.id), ('date_from', '=', rec.date_from),
                    ('assignment_id', '=', False)], limit=1)
            created = not appointment
            if not appointment:
                appointment = Appointment.create({
                    'employee_id': rec.employee_id.id, 'department_id': rec.department_id.id or False,
                    'position_id': rec.position_id.id, 'date_from': rec.date_from, 'date_to': rec.date_to,
                    'decision_no': rec.decision_no, 'company_id': rec.company_id.id,
                    'note': _('Sinh từ Nhập Excel (chỉ đọc); sửa ở Vai trò nhân sự.') if rec.source == 'import'
                    else _('Sinh từ Ma trận phân quyền (chỉ đọc); sửa ở Vai trò nhân sự.'),
                })
            appointment.write({'assignment_id': rec.id})
        rec._edu_write_raw({'appointment_id': appointment.id, 'appointment_created': created})

    def _edu_sync_appointment(self):
        self.ensure_one()
        rec = self.sudo()
        if rec.appointment_id and rec.source in DIRECT_SOURCES and rec.appointment_id.date_to != rec.date_to:
            with system_operation(self.env):
                rec.appointment_id.write({'date_to': rec.date_to})

    # -------------------- Biên dịch ra scope.grant --------------------
    def _edu_sync_grant(self):
        """Tạo/cập nhật dòng quyền theo vai. Chưa có tài khoản hoặc không đủ điều kiện: không tạo (xem `state`)."""
        auto = self.env['edu.hr.scope.auto']
        today = bangkok_today(self.env)
        for rec in self.sudo():
            grant = rec.grant_id
            if grant:
                if not rec.grant_created:
                    continue                                   # dòng cấp tay đã có: không đổi
                vals = {}
                if not rec.active or (rec.date_to and rec.date_to < rec.date_from):
                    vals = {'active': False}
                elif grant.date_to != rec.date_to:
                    vals = {'date_to': rec.date_to}
                if vals and grant.active:
                    grant.write(vals)
                continue
            if not rec.active or (rec.date_to and rec.date_to < today):
                continue
            employee = rec.employee_id
            if auto._ineligible_reason(employee, rec.department_id, rec.company_id):
                continue
            existing = auto._existing_equivalent(employee, rec.role, rec.department_id, rec.company_id, rec.date_from)
            if existing:
                rec._edu_write_raw({'grant_id': existing.id, 'grant_created': False})
                continue
            new_grant = self.env['edu.hr.scope.grant'].sudo().create({
                'user_id': employee.user_id.id, 'company_id': rec.company_id.id, 'role': rec.role,
                'department_id': rec.department_id.id or False, 'date_from': rec.date_from, 'date_to': rec.date_to,
            })
            rec._edu_write_raw({'grant_id': new_grant.id, 'grant_created': True})

    @api.model
    def _edu_sync_employees(self, employees):
        """Gọi khi nhân sự được gán/đổi tài khoản: sinh quyền cho vai còn hiệu lực đã lưu từ trước."""
        today = bangkok_today(self.env)
        pending = self.sudo().search([
            ('employee_id', 'in', employees.ids), ('active', '=', True), ('grant_id', '=', False),
            '|', ('date_to', '=', False), ('date_to', '>=', today)])
        for rec in pending:
            rec._edu_sync_grant()

    # -------------------- Đồng bộ lại (cron hằng đêm và nút "Đồng bộ lại") --------------------
    @api.model
    def _cron_resync(self):
        return self.sudo()._edu_resync()

    @api.model
    def _edu_resync(self):
        """Đưa dữ liệu dẫn xuất về đúng theo các vai đã lưu; chạy lặp an toàn, không ghi trùng.

        1) Sinh dòng quyền còn thiếu (tài khoản được liên kết mà không qua hook).
        2) Gỡ/đặt lại `hr.employee.position_id` khi vai hết hạn theo ngày (chỉ khi chức vụ đang là của một vai).
        3) Vai của tài khoản đã có quyền quản trị/HR rộng: quyền được TREO (dòng quyền giữ nguyên, gỡ quyền rộng thì có
           lại); ghi nhật ký đúng một lần cho mỗi vai.
        4) Nhóm menu "người dùng theo phạm vi" khớp với việc còn dòng quyền hiệu lực."""
        today = bangkok_today(self.env)
        Grant = self.env['edu.hr.scope.grant'].sudo()
        records = self.sudo().with_context(active_test=False).search([])
        active = records.filtered('active')
        had_grant = active.filtered('grant_id')
        for rec in active:
            rec._edu_sync_grant()
        granted = len(active.filtered('grant_id') - had_grant)
        employees = records.employee_id
        before = {employee.id: employee.position_id.id for employee in employees}
        records._edu_refresh_employee_position()
        employees.invalidate_recordset(['position_id'])
        positions = sum(1 for employee in employees if before[employee.id] != employee.position_id.id)
        suspended = 0
        for rec in active:
            rec.invalidate_recordset(['state'])
            if rec.state != 'suspended' or rec.date_from > today:
                continue
            suspended += 1
            label = _('Vai trò nhân sự (tạm treo: tài khoản có quyền quản trị/HR rộng)')
            if not self.env['edu.hr.audit.log'].sudo().search_count([
                    ('field_name', '=', '%s:%d' % (AUDIT_SOURCE, rec.id)), ('field_label', '=', label)]):
                rec._edu_audit(label, '', rec._edu_describe())
        users = employees.user_id
        in_group = self.env.ref('edu_hr.group_edu_hr_scoped_user')
        with_grants = Grant.with_context(active_test=False).search([
            ('user_id', 'in', users.ids), ('active', '=', True)]).user_id
        stale = users.filtered(lambda user: (user in with_grants) != (in_group in user.group_ids))
        if stale:
            Grant._sync_menu_group(stale)
        result = {'granted': granted, 'positions': positions, 'suspended': suspended, 'menus': len(stale)}
        _logger.info('edu_hr: đồng bộ lại vai trò nhân sự: %s', result)
        return result

    @api.model
    def action_resync_all(self):
        """Nút "Đồng bộ lại" (chỉ Admin kiêm Phụ trách)."""
        self._edu_require_hr_admin()
        result = self._edu_resync()
        message = _('Đã đồng bộ lại: %(granted)s quyền mới sinh, %(positions)s chức vụ hồ sơ được cập nhật, '
                    '%(suspended)s vai đang tạm treo, %(menus)s tài khoản được chỉnh nhóm menu.', **result)
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': _('Vai trò nhân sự'), 'message': message, 'type': 'success', 'sticky': False}}

    # -------------------- Chức vụ trên hồ sơ (P3) --------------------
    def _edu_refresh_employee_position(self):
        """`hr.employee.position_id` = chức danh của vai cao nhất đang có hiệu lực; hết vai thì gỡ nếu đang là chức danh của vai."""
        today = bangkok_today(self.env)
        for employee in self.sudo().employee_id:
            actives = self.sudo().search([
                ('employee_id', '=', employee.id), ('active', '=', True), ('date_from', '<=', today),
                '|', ('date_to', '=', False), ('date_to', '>=', today)])
            target = False
            if actives:
                target = sorted(actives, key=lambda r: (role_priority(r.role), r.id))[0].position_id
            else:
                own = self.sudo().with_context(active_test=False).search([('employee_id', '=', employee.id)]).position_id
                if employee.position_id and employee.position_id in own:
                    target = self.env['edu.hr.position']
                else:
                    continue
            if employee.position_id == target:
                continue
            with system_operation(self.env):
                employee.with_context(edu_hr_source=AUDIT_SOURCE).write({'position_id': target.id or False})

    # ------------------------------------------------------------------
    # Thao tác của Admin
    # ------------------------------------------------------------------
    def action_end(self, date_to, end_decision_no):
        """Kết thúc vai: bắt buộc ngày kết thúc và số quyết định miễn nhiệm. Không xóa; không đụng VTVL/bậc."""
        self._edu_require_hr_admin()
        if not date_to or not (end_decision_no or '').strip():
            raise ValidationError(_('Kết thúc vai bắt buộc có ngày kết thúc và số quyết định miễn nhiệm.'))
        for rec in self:
            if not rec.active:
                raise ValidationError(_('Vai này đã được lưu trữ.'))
            rec.write({'date_to': fields.Date.to_date(date_to), 'end_decision_no': end_decision_no.strip()})
        return True

    # -------------------- Hủy vai nhập nhầm --------------------
    CANCEL_WINDOW = timedelta(hours=24)

    def _edu_cancel_problem(self):
        """Lý do vai này KHÔNG được hủy (chuỗi rỗng = được hủy). Không ném lỗi: dashboard dùng để ẩn/hiện nút."""
        self.ensure_one()
        rec = self.sudo()
        if not rec.active:
            return _('Vai này đã được lưu trữ.')
        if rec.source not in DIRECT_SOURCES:
            return _('Chỉ hủy được vai cấp từ Ma trận phân quyền hoặc Nhập Excel; vai sinh từ điều chuyển xử lý ở quyết định '
                     'điều chuyển.')
        if rec.date_to or rec.end_decision_no:
            return _('Vai đã có ngày kết thúc hoặc số quyết định miễn nhiệm; không hủy được.')
        if rec.replaced_by_id or rec.replaces_ids:
            return _('Vai này có liên quan đến việc thay người; hãy dùng "Kết thúc vai" kèm số quyết định miễn nhiệm.')
        if not rec.create_date or fields.Datetime.now() - rec.create_date > self.CANCEL_WINDOW:
            return _('Đã quá 24 giờ kể từ lúc tạo vai; hãy dùng "Kết thúc vai" kèm số quyết định miễn nhiệm.')
        return ''

    def action_cancel_mistaken(self, reason):
        """"Hủy vai nhập nhầm": chỉ Admin kiêm Phụ trách, chỉ trong 24 giờ kể từ lúc tạo, lý do bắt buộc. Không xóa vai: lưu trữ
        kèm lý do và nhật ký; lưu trữ dòng quyền do vai tạo (dòng cấp tay không đụng); gỡ dòng Bổ nhiệm do chính vai sinh ra
        (dòng nhập tay có từ trước chỉ bị gỡ liên kết). Không đòi số quyết định miễn nhiệm vì vai coi như chưa có hiệu lực."""
        self._edu_require_hr_admin()
        reason = (reason or '').strip() if isinstance(reason, str) else ''
        if not reason:
            raise ValidationError(_('Hủy vai nhập nhầm bắt buộc có lý do.'))
        if len(reason) > 500:
            raise ValidationError(_('Lý do tối đa 500 ký tự.'))
        for rec in self:
            problem = rec._edu_cancel_problem()
            if problem:
                raise ValidationError(problem)
        for rec in self.sudo():
            before = rec._edu_describe()
            appointment = rec.appointment_id
            created_here = bool(appointment) and rec.appointment_created
            rec._edu_write_raw({'active': False})
            rec._edu_audit(_('Vai trò nhân sự (hủy nhập nhầm)'), '%s; QĐ %s' % (before, rec.decision_no or ''),
                           _('Lý do hủy: %s', reason))
            rec._edu_sync_grant()
            if appointment:
                with system_operation(self.env):
                    if created_here:
                        appointment.unlink()
                    else:
                        appointment.write({'assignment_id': False})
            rec._edu_refresh_employee_position()
        return True

    @api.model
    @api.model
    def _edu_current_holders(self, role, unit_id, date_from):
        """Những người đang (hoặc sẽ) giữ vai này tại đơn vị tính từ `date_from`: dùng chung cho cảnh báo của dashboard và
        cho `replace_holder`, để hai nơi không bao giờ lệch nhau."""
        return self.sudo().search([
            ('active', '=', True), ('role', '=', role), ('department_id', '=', unit_id or False),
            '|', ('date_to', '=', False), ('date_to', '>=', date_from)])

    def replace_holder(self, vals, end_decision_no=None):
        """Thay người giữ chức vụ một người trong MỘT transaction: người cũ kết thúc ngày hiệu lực mới - 1, người mới có
        hiệu lực. Lỗi ở bất kỳ bước nào thì không đổi gì. `end_decision_no` mặc định là số quyết định của người mới
        (một quyết định thường vừa bổ nhiệm người mới vừa miễn nhiệm người cũ)."""
        self._edu_require_hr_admin()
        vals = self._edu_prepare_vals(vals)
        if not is_single_holder(vals['role']):
            raise ValidationError(_('Chỉ chức vụ một người (Hiệu trưởng, Trưởng đơn vị) mới có "Thay thế".'))
        date_from = fields.Date.to_date(vals.get('date_from')) or bangkok_today(self.env)
        vals['date_from'] = date_from
        day_before = date_from - timedelta(days=1)
        with self.env.cr.savepoint():
            holders = self._edu_current_holders(vals['role'], vals.get('department_id') or False, date_from)
            if vals['employee_id'] in holders.employee_id.ids:
                raise ValidationError(_('Người này đang giữ chức vụ này rồi.'))
            end_no = (end_decision_no or vals.get('decision_no') or '').strip()
            for old in holders:
                if old.date_from > day_before:
                    raise ValidationError(_('Ngày hiệu lực mới phải sau ngày bắt đầu của người đang giữ (%s).', old.date_from))
                old.write({'date_to': day_before, 'end_decision_no': end_no})
            new = self.create(vals)
            holders._edu_write_raw({'replaced_by_id': new.id})
        return new

    # ------------------------------------------------------------------
    # Một vai quản lý mỗi người ở mỗi đơn vị
    # ------------------------------------------------------------------
    @api.model
    def _edu_revocations(self, employee, role, unit_id, date_from):
        """Vai quản lý KHÁC của `employee` ở CÙNG đơn vị (so đúng đơn vị; `False` = toàn trường) còn hiệu lực từ `date_from`:
        sẽ bị thu hồi khi cấp `role`. Trả (vai trò nhân sự, dòng quyền cấp tay). Dòng quyền do chính các vai này sinh ra không
        có trong danh sách thứ hai (kết thúc theo vai). Không đụng vai ở đơn vị khác và không có "vai chuyên môn" nào ở đây."""
        employee = employee.sudo()
        unit = unit_id or False
        current = ['|', ('date_to', '=', False), ('date_to', '>=', date_from)]
        assignments = self.sudo().search([
            ('employee_id', '=', employee.id), ('active', '=', True), ('role', '!=', role),
            ('department_id', '=', unit)] + current)
        grants = self.env['edu.hr.scope.grant'].sudo()
        if employee.user_id:
            grants = grants.search([
                ('user_id', '=', employee.user_id.id), ('active', '=', True), ('role', '!=', role),
                ('department_id', '=', unit)] + current) - assignments.filtered('grant_created').grant_id
        return assignments, grants

    def _edu_assign(self, vals, replace=False, end_decision_no=None):
        """Cấp vai quản lý mới trong MỘT transaction: thu hồi vai quản lý khác của cùng người ở cùng đơn vị (ngày hiệu lực mới
        - 1, số quyết định của vai mới, không xóa lịch sử, có nhật ký), rồi tạo vai (hoặc thay người giữ chức vụ một người
        khi `replace`). Lỗi ở bất kỳ bước nào thì không đổi gì."""
        self._edu_require_hr_admin()
        vals = self._edu_prepare_vals(vals)
        date_from = fields.Date.to_date(vals.get('date_from')) or bangkok_today(self.env)
        vals['date_from'] = date_from
        employee = self.env['hr.employee'].sudo().browse(vals['employee_id'])
        decision_no = (vals.get('decision_no') or '').strip()
        with self.env.cr.savepoint():
            assignments, grants = self._edu_revocations(employee, vals['role'], vals.get('department_id'), date_from)
            self._edu_revoke(assignments, grants, employee, date_from - timedelta(days=1), decision_no)
            if replace:
                return self.replace_holder(vals, end_decision_no=end_decision_no)
            return self.create(vals)

    def _edu_revoke(self, assignments, grants, employee, day_before, decision_no):
        label = _('Vai trò nhân sự (thu hồi do cấp vai quản lý mới cùng đơn vị)')
        assignments._edu_close(day_before, decision_no, label=label)
        auto = self.env['edu.hr.scope.auto']
        for grant in grants:
            if not grant.active or (grant.date_to and grant.date_to <= day_before):
                continue
            before = '%s, từ %s (cấp tay)' % (auto._describe(grant), grant.date_from)
            archive = day_before < grant.date_from
            try:
                with self.env.cr.savepoint():
                    grant.write({'active': False} if archive else {'date_to': day_before})
            except Exception:  # noqa: BLE001 - tài khoản không còn đủ điều kiện: đóng bằng lưu trữ
                grant.write({'active': False} if archive else {'date_to': day_before, 'active': False})
            after = _('đã lưu trữ') if (archive or not grant.active) else _('kết thúc đến hết ngày %s', day_before)
            self.env['edu.hr.audit.log'].sudo().create({
                'employee_id': employee.id, 'employee_name': employee.name, 'staff_code': employee.staff_code,
                'action': 'write', 'source': AUDIT_SOURCE, 'user_id': self.env.user.id,
                'field_name': '%s:revoke:grant:%d' % (AUDIT_SOURCE, grant.id), 'field_label': label,
                'old_value': before, 'new_value': '%s; QĐ %s' % (after, decision_no), 'effective_date': day_before,
            })

    # ------------------------------------------------------------------
    # Đồng bộ từ các luồng tự động (điều chuyển, nghỉ việc/hưu): chỉ mã máy chủ gọi
    # ------------------------------------------------------------------
    def _edu_close(self, date_to, end_decision_no, sync_grant=True, label=None):
        """Đóng vai (mã máy chủ): lưu trữ nếu ngày kết thúc sớm hơn ngày bắt đầu, ngược lại ghi ngày và số quyết định."""
        label = label or _('Vai trò nhân sự (tự kết thúc)')
        for rec in self.sudo():
            if not rec.active or (rec.date_to and rec.date_to <= date_to):
                continue
            before = rec._edu_describe()
            if date_to < rec.date_from:
                rec._edu_write_raw({'active': False})
            else:
                rec._edu_write_raw({'date_to': date_to,
                                    'end_decision_no': (end_decision_no or '').strip() or _('Tự kết thúc theo quyết định')})
            rec._edu_audit(label, before, rec._edu_describe())
            rec._edu_sync_appointment()
            if sync_grant:
                rec._edu_sync_grant()
            rec._edu_refresh_employee_position()

    @api.model
    def _edu_mirror_grant_end(self, grants, date_to, decision_no):
        """Dòng quyền đã bị kết thúc/lưu trữ bởi luồng tự động: vai liên kết cũng kết thúc (không đụng dòng quyền nữa)."""
        self.sudo().search([('grant_id', 'in', grants.ids), ('active', '=', True)])._edu_close(
            date_to, decision_no, sync_grant=False)

    @api.model
    def _edu_end_for_departure(self, employee, decision):
        """Nghỉ việc/hưu được áp dụng: kết thúc mọi vai còn hiệu lực của nhân sự (kể cả vai chưa có tài khoản)."""
        rows = self.sudo().search([('employee_id', '=', employee.id), ('active', '=', True)])
        reference = getattr(decision, 'decision_no', False) or _('Quyết định nghỉ việc/hưu số %s', decision.id)
        rows._edu_close(decision.effective_date, reference, sync_grant=False)
