"""Người tham gia bản ghi NCKH (bảng RD THAM_GIA_NCKH) và công thức chia giờ."""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .research_gate import in_research_operation, may_adjust_hours

ROLES = [('main', 'Vai chính'), ('member', 'Thành viên')]
STRUCTURE_FIELDS = frozenset({'record_id', 'employee_id', 'role'})
ADJUST_FIELDS = frozenset({'adjusted_hours', 'adjust_reason'})
HOURS_DIGITS = (16, 4)


def share_hours(activity, quantity, total_people, main_count, role):
    """Giờ tính theo bảng của MỘT người (tài liệu 15 mục 4.2).

    H = giờ chuẩn, SL = số lượng, N = tổng số người, C = số người vai chính, p = tỷ lệ phần vai chính.
    * Chính + chung: vai chính p·H·SL/C + (1−p)·H·SL/N; thành viên (1−p)·H·SL/N.
    * Chia đều: H·SL/N. Mỗi người đủ giờ: H·SL.
    Loại "Nhập tay" hoặc chưa có giờ chuẩn trả None (cần người duyệt nhập giờ), không tự cho 0.
    """
    method, hours = activity.split_method, activity.standard_hours
    if method == 'manual' or not hours:
        return None
    total = hours * quantity
    people = max(total_people, 1)
    if method == 'each_full':
        return total
    if method == 'equal':
        return total / people
    ratio = activity.main_ratio or 0.0
    shared = (1.0 - ratio) * total / people
    if role == 'main' and main_count:
        return ratio * total / main_count + shared
    return shared


class EduHrResearchParticipant(models.Model):
    _name = 'edu.hr.research.participant'
    _description = 'Người tham gia NCKH'
    _order = 'record_id, role, id'

    record_id = fields.Many2one('edu.hr.research.record', 'Bản ghi NCKH', required=True, index=True, ondelete='cascade')
    employee_id = fields.Many2one('hr.employee', 'Nhân sự', required=True, index=True, ondelete='restrict')
    role = fields.Selection(ROLES, 'Vai trò', default='member', required=True)
    computed_hours = fields.Float(
        'Giờ tính theo bảng', compute='_compute_computed_hours', store=True, digits=HOURS_DIGITS)
    adjusted_hours = fields.Float('Giờ điều chỉnh', digits=HOURS_DIGITS)
    adjust_reason = fields.Char('Lý do điều chỉnh')
    counted_hours = fields.Float(
        'Giờ được tính', compute='_compute_counted_hours', store=True, digits=HOURS_DIGITS)
    needs_adjustment = fields.Boolean('Cần nhập giờ', compute='_compute_needs_adjustment')
    year_id = fields.Many2one(related='record_id.year_id', store=True, index=True)
    group_id = fields.Many2one(related='record_id.group_id', string='Nhóm hoạt động', store=True, index=True)
    record_state = fields.Selection(related='record_id.state', string='Trạng thái bản ghi', store=True, index=True)
    company_id = fields.Many2one(related='record_id.company_id', store=True)

    _unique_employee = models.Constraint(
        'UNIQUE(record_id, employee_id)', 'Mỗi nhân sự chỉ xuất hiện một lần trong một bản ghi NCKH.')
    _adjusted_non_negative = models.Constraint(
        'CHECK(adjusted_hours IS NULL OR adjusted_hours >= 0)', 'Giờ điều chỉnh không được âm.')

    # ------------------------------------------------------------------
    # Tính giờ
    # ------------------------------------------------------------------
    @api.depends(
        'role', 'record_id.quantity', 'record_id.total_people', 'record_id.activity_id',
        'record_id.activity_id.standard_hours', 'record_id.activity_id.split_method',
        'record_id.activity_id.main_ratio', 'record_id.participant_ids.role')
    def _compute_computed_hours(self):
        for rec in self:
            record = rec.record_id
            people = max(record.total_people or 0, len(record.participant_ids), 1)
            main_count = len(record.participant_ids.filtered(lambda p: p.role == 'main'))
            value = share_hours(record.activity_id, record.quantity, people, main_count, rec.role)
            rec.computed_hours = value or 0.0

    @staticmethod
    def _has_adjustment(rec):
        return bool((rec.adjust_reason or '').strip())

    @api.depends('computed_hours', 'adjusted_hours', 'adjust_reason')
    def _compute_counted_hours(self):
        for rec in self:
            rec.counted_hours = rec.adjusted_hours if self._has_adjustment(rec) else rec.computed_hours

    @api.depends('adjust_reason', 'record_id.activity_id.split_method', 'record_id.activity_id.standard_hours')
    def _compute_needs_adjustment(self):
        for rec in self:
            activity = rec.record_id.activity_id
            unset = activity.split_method == 'manual' or not activity.standard_hours
            rec.needs_adjustment = bool(unset and not self._has_adjustment(rec))

    @api.constrains('adjusted_hours', 'adjust_reason')
    def _check_adjustment_reason(self):
        for rec in self:
            if rec.adjusted_hours and not self._has_adjustment(rec):
                raise ValidationError(_(
                    'Giờ điều chỉnh của "%s" cần có lý do.', rec.employee_id.name))

    @api.constrains('record_id')
    def _check_people_count(self):
        self.record_id._check_total_people()

    # ------------------------------------------------------------------
    # Cổng ghi
    # ------------------------------------------------------------------
    @api.model
    def _check_actor(self):
        self.env['edu.hr.research.record']._check_actor()

    def _check_rules(self, vals, creating=False):
        """Chỉnh cấu trúc (thêm/xóa/đổi nhân sự, vai trò) chỉ khi Nháp/Trả lại; chỉnh giờ chỉ khi chưa duyệt và có quyền."""
        records = self.record_id if not creating else self.env['edu.hr.research.record'].browse(
            [v.get('record_id') for v in vals if v.get('record_id')])
        for record in records:
            record._check_year_open()
        keys = set().union(*(v.keys() for v in vals)) if creating else set(vals.keys())
        if keys & STRUCTURE_FIELDS:
            for record in records:
                if record.state not in ('draft', 'returned'):
                    raise UserError(_(
                        'Chỉ sửa người tham gia của bản ghi "%s" khi còn Nháp hoặc đã bị trả lại.', record.name))
        if keys & ADJUST_FIELDS:
            if not (may_adjust_hours(self.env) or self.env.user._edu_is_hr_admin()):
                raise AccessError(_('Chỉ người duyệt hoặc Admin được điều chỉnh giờ.'))
            for record in records:
                if record.state == 'approved':
                    raise UserError(_('Bản ghi "%s" đã duyệt: Admin mở lại về Nháp trước khi điều chỉnh giờ.', record.name))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_actor()
        self._check_rules(vals_list, creating=True)
        records = super().create(vals_list)
        for rec in records:
            if not rec.employee_id.sudo().active:
                raise ValidationError(_(
                    'Nhân sự "%s" đã nghỉ hoặc bị lưu trữ, không thêm vào bản ghi NCKH mới.', rec.employee_id.name))
        return records

    def write(self, vals):
        self._check_actor()
        self._check_rules(vals)
        if vals.get('employee_id'):
            if not self.env['hr.employee'].sudo().browse(vals['employee_id']).active:
                raise ValidationError(_('Nhân sự đã nghỉ hoặc bị lưu trữ, không thêm vào bản ghi NCKH mới.'))
        return super().write(vals)

    def unlink(self):
        self._check_actor()
        for rec in self:
            rec.record_id._check_year_open()
            if rec.record_id.state not in ('draft', 'returned'):
                raise UserError(_(
                    'Chỉ bớt người tham gia của bản ghi "%s" khi còn Nháp hoặc đã bị trả lại.', rec.record_id.name))
        return super().unlink()
