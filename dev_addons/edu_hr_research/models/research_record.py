"""Bản ghi NCKH (bảng RD BAN_GHI_NCKH) và luồng Nháp → Chờ duyệt → Trả lại / Đã duyệt.

Phân tách trách nhiệm:
* Mô hình này giữ **bất biến dữ liệu** (trạng thái chỉ đổi qua hàm chuyển trạng thái, bản ghi đã duyệt khóa, năm học khóa thì
  không thêm/sửa/duyệt/mở lại) và chặn mọi ghi trực tiếp của người không phải Admin kiêm Phụ trách.
* Dịch vụ RPC `edu.hr.research.service` quyết định **ai được làm gì** theo vai (nhân sự, Trưởng/Phó, Thư ký khoa, Admin) rồi
  mới mở cổng `research_operation` để ghi.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .research_gate import in_research_operation, in_state_write, state_write

RECORD_STATES = [
    ('draft', 'Nháp'), ('submitted', 'Chờ duyệt'), ('returned', 'Trả lại'), ('approved', 'Đã duyệt'),
]
EDITABLE_STATES = ('draft', 'returned')
# Chỉ hàm chuyển trạng thái được ghi các trường này.
PROTECTED_FIELDS = frozenset({'state', 'return_reason', 'approved_by', 'approved_at'})
# Nội dung kê khai: chỉ sửa khi Nháp hoặc Trả lại.
CONTENT_FIELDS = frozenset({
    'year_id', 'activity_id', 'name', 'quantity', 'total_people', 'hcmute_affiliated', 'publication_info',
    'declarant_id', 'company_id',
})
MAX_REASON = 1000


class EduHrResearchRecord(models.Model):
    _name = 'edu.hr.research.record'
    _inherit = ['edu.hr.silent.thread']
    _description = 'Bản ghi NCKH'
    _order = 'year_id desc, id desc'

    year_id = fields.Many2one(
        'edu.hr.academic.year', 'Năm học', required=True, index=True, ondelete='restrict', tracking=True)
    activity_id = fields.Many2one(
        'edu.hr.research.activity', 'Loại hoạt động', required=True, index=True, ondelete='restrict', tracking=True)
    group_id = fields.Many2one(related='activity_id.group_id', string='Nhóm hoạt động', store=True, index=True)
    name = fields.Char('Tên công trình / hoạt động', required=True, tracking=True)
    quantity = fields.Float(
        'Số lượng', default=1.0, digits=(16, 2), required=True,
        help='Số tín chỉ, số lần... theo đơn vị tính của loại hoạt động.')
    total_people = fields.Integer(
        'Tổng số người tham gia', default=1, required=True,
        help='Gồm cả người ngoài trường; không nhỏ hơn số người trong trường đã khai.')
    hcmute_affiliated = fields.Boolean(
        'Ghi danh HCMUTE', default=True, help='Chỉ công trình có ghi danh HCMUTE mới được tính vào giờ NCKH năm học.')
    publication_info = fields.Char('Thông tin xuất bản')
    declarant_id = fields.Many2one(
        'hr.employee', 'Nhân sự kê khai', required=True, index=True, ondelete='restrict', tracking=True)
    state = fields.Selection(RECORD_STATES, 'Trạng thái', default='draft', required=True, readonly=True,
                             copy=False, index=True, tracking=True)
    return_reason = fields.Text('Lý do trả lại', readonly=True, copy=False)
    approved_by = fields.Many2one('res.users', 'Người duyệt', readonly=True, copy=False)
    approved_at = fields.Datetime('Ngày duyệt', readonly=True, copy=False)
    participant_ids = fields.One2many('edu.hr.research.participant', 'record_id', 'Người tham gia', copy=True)
    company_id = fields.Many2one('res.company', 'Công ty', default=lambda self: self.env.company, index=True)

    participant_count = fields.Integer('Số người trong trường', compute='_compute_counts')
    main_count = fields.Integer('Số người vai chính', compute='_compute_counts')
    counted_total = fields.Float('Tổng giờ được tính', compute='_compute_counts', digits=(16, 2))
    hours_issue = fields.Text('Vấn đề cần xử lý', compute='_compute_hours_issue')
    duplicate_warning = fields.Char('Cảnh báo trùng', compute='_compute_duplicate_warning')

    _quantity_positive = models.Constraint('CHECK(quantity > 0)', 'Số lượng phải lớn hơn 0.')
    _people_positive = models.Constraint('CHECK(total_people >= 1)', 'Tổng số người tham gia phải từ 1 trở lên.')
    _approved_has_approver = models.Constraint(
        "CHECK(state <> 'approved' OR (approved_by IS NOT NULL AND approved_at IS NOT NULL))",
        'Bản ghi đã duyệt phải có người duyệt và ngày duyệt.')
    _returned_has_reason = models.Constraint(
        "CHECK(state <> 'returned' OR return_reason IS NOT NULL)", 'Bản ghi trả lại phải có lý do.')

    # ------------------------------------------------------------------
    # Tính toán hiển thị
    # ------------------------------------------------------------------
    @api.depends('participant_ids', 'participant_ids.role', 'participant_ids.counted_hours')
    def _compute_counts(self):
        for rec in self:
            rec.participant_count = len(rec.participant_ids)
            rec.main_count = len(rec.participant_ids.filtered(lambda p: p.role == 'main'))
            rec.counted_total = sum(rec.participant_ids.mapped('counted_hours'))

    @api.depends('state', 'year_id.state', 'activity_id', 'activity_id.standard_hours', 'activity_id.split_method',
                 'participant_ids.role', 'participant_ids.adjust_reason', 'participant_ids.needs_adjustment',
                 'total_people')
    def _compute_hours_issue(self):
        for rec in self:
            rec.hours_issue = '\n'.join(rec._problems(approval=True)) if rec.state != 'approved' and rec.id else False

    @api.depends('name', 'year_id', 'activity_id')
    def _compute_duplicate_warning(self):
        for rec in self:
            warning = False
            name = (rec.name or '').strip()
            if name and rec.year_id and rec.activity_id:
                domain = [('year_id', '=', rec.year_id.id), ('activity_id', '=', rec.activity_id.id),
                          ('name', '=ilike', name)]
                if rec._origin.id:
                    domain.append(('id', '!=', rec._origin.id))
                if self.env['edu.hr.research.record'].sudo().search_count(domain, limit=1):
                    warning = _('Đã có công trình cùng tên, cùng loại hoạt động trong năm học này.')
            rec.duplicate_warning = warning

    # ------------------------------------------------------------------
    # Ràng buộc dữ liệu
    # ------------------------------------------------------------------
    @api.model
    def _activity_valid_for_year(self, activity, year):
        start, end = activity.year_from_id, activity.year_to_id
        if start and year.date_start < start.date_start:
            return False
        if end and year.date_start > end.date_start:
            return False
        return True

    @api.constrains('activity_id', 'year_id')
    def _check_activity_year(self):
        for rec in self:
            if not self._activity_valid_for_year(rec.activity_id, rec.year_id):
                raise ValidationError(_(
                    'Loại hoạt động "%(activity)s" không có hiệu lực trong năm học %(year)s.',
                    activity=rec.activity_id.name, year=rec.year_id.name))

    @api.constrains('total_people', 'participant_ids')
    def _check_total_people(self):
        for rec in self:
            if rec.total_people < len(rec.participant_ids):
                raise ValidationError(_(
                    'Tổng số người tham gia (%(total)s) không được nhỏ hơn số người trong trường đã khai (%(rows)s).',
                    total=rec.total_people, rows=len(rec.participant_ids)))

    @api.constrains('name')
    def _check_name(self):
        if any(not (rec.name or '').strip() for rec in self):
            raise ValidationError(_('Cần nhập tên công trình, hoạt động.'))

    @api.constrains('declarant_id')
    def _check_declarant_active(self):
        for rec in self:
            if not rec.declarant_id.sudo().active:
                raise ValidationError(_(
                    'Nhân sự "%s" đã nghỉ hoặc bị lưu trữ, không nhận bản ghi NCKH mới.', rec.declarant_id.name))

    def _problems(self, approval=False):
        """Điều kiện còn thiếu để gửi duyệt (approval=False) hoặc để duyệt (approval=True)."""
        self.ensure_one()
        problems = []
        year, activity, parts = self.year_id, self.activity_id, self.participant_ids
        if year.state == 'locked':
            problems.append(_('Năm học %s đã khóa.', year.name))
        if not activity.active:
            problems.append(_('Loại hoạt động "%s" đã ngừng dùng.', activity.name))
        elif not self._activity_valid_for_year(activity, year):
            problems.append(_('Loại hoạt động "%(activity)s" không có hiệu lực trong năm học %(year)s.',
                              activity=activity.name, year=year.name))
        if not parts:
            problems.append(_('Chưa khai người tham gia trong trường.'))
        elif activity.split_method == 'main_shared' and not parts.filtered(lambda p: p.role == 'main'):
            problems.append(_('Cách chia "Chính + chung" cần ít nhất một người vai chính.'))
        if approval:
            missing = parts.filtered('needs_adjustment')
            if missing:
                problems.append(_(
                    'Thiếu cấu hình giờ chuẩn hoặc loại nhập tay: người duyệt phải nhập giờ và lý do cho %s.',
                    ', '.join(missing.mapped('employee_id.name'))))
        return problems

    # ------------------------------------------------------------------
    # Cổng ghi
    # ------------------------------------------------------------------
    @api.model
    def _check_actor(self):
        """Ghi trực tiếp (ORM/RPC chuẩn của Odoo) chỉ dành cho Admin kiêm Phụ trách; vai khác đi qua dịch vụ NCKH."""
        if in_research_operation(self.env):
            return
        if not self.env.user._edu_is_hr_admin():
            raise AccessError(_(
                'Chỉ Admin kiêm Phụ trách nhân sự được ghi trực tiếp bản ghi NCKH. '
                'Các vai khác kê khai và duyệt trên Trang cá nhân.'))

    def _check_year_open(self, year=None):
        for rec in self:
            target = year or rec.year_id
            if target.state == 'locked':
                raise UserError(_('Năm học %s đã khóa: không thêm, sửa, xóa, duyệt hay mở lại bản ghi NCKH.', target.name))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_actor()
        years = self.env['edu.hr.academic.year']
        clean = []
        for vals in vals_list:
            year = years.browse(vals.get('year_id'))
            if year.state == 'locked':
                raise UserError(_('Năm học %s đã khóa: không thêm bản ghi NCKH.', year.name))
            vals = dict(vals, state='draft', return_reason=False, approved_by=False, approved_at=False)
            if isinstance(vals.get('name'), str):
                vals['name'] = vals['name'].strip()
            clean.append(vals)
        return super().create(clean)

    def write(self, vals):
        self._check_actor()
        if isinstance(vals.get('name'), str):
            vals = dict(vals, name=vals['name'].strip())
        touches = vals.keys() & (PROTECTED_FIELDS | CONTENT_FIELDS)
        if touches:
            if vals.keys() & PROTECTED_FIELDS and not in_state_write(self.env):
                raise AccessError(_('Trạng thái chỉ đổi bằng các nút Gửi duyệt, Duyệt, Trả lại và Mở lại.'))
            new_year = self.env['edu.hr.academic.year'].browse(vals['year_id']) if vals.get('year_id') else None
            for rec in self:
                rec._check_year_open()
                if new_year:
                    rec._check_year_open(new_year)
                if vals.keys() & CONTENT_FIELDS and rec.state not in EDITABLE_STATES:
                    raise UserError(_(
                        'Chỉ sửa nội dung bản ghi "%s" khi còn Nháp hoặc đã bị trả lại.', rec.name))
        return super().write(vals)

    def unlink(self):
        self._check_actor()
        for rec in self:
            if rec.state == 'approved':
                raise UserError(_('Bản ghi "%s" đã duyệt, không xóa được. Admin mở lại về Nháp trước.', rec.name))
            rec._check_year_open()
        return super().unlink()

    # ------------------------------------------------------------------
    # Chuyển trạng thái (hàm có dấu gạch dưới đầu: không gọi được từ RPC của máy khách)
    # ------------------------------------------------------------------
    def _lock_expect(self, *states):
        self.lock_for_update()
        self.invalidate_recordset(['state'])
        labels = dict(RECORD_STATES)
        for rec in self:
            if rec.state not in states:
                raise UserError(_(
                    'Bản ghi "%(name)s" đang ở trạng thái "%(state)s", không thực hiện được thao tác này.',
                    name=rec.name, state=labels[rec.state]))

    def _transition(self, new_state, **extra):
        with state_write(self.env):
            self.write(dict(extra, state=new_state))

    @api.model
    def _clean_reason(self, reason):
        reason = (reason or '').strip() if isinstance(reason, str) else ''
        if not reason:
            raise ValidationError(_('Cần nhập lý do.'))
        if len(reason) > MAX_REASON:
            raise ValidationError(_('Lý do dài tối đa %s ký tự.', MAX_REASON))
        return reason

    def _audit(self, label, old='', new=''):
        logs = self.env['edu.hr.audit.log'].sudo()
        logs.create([{
            'employee_id': rec.declarant_id.id, 'employee_name': rec.declarant_id.name,
            'staff_code': rec.declarant_id.staff_code, 'action': 'write', 'source': 'research',
            'field_name': 'research_record', 'field_label': label,
            'old_value': old, 'new_value': '%s – %s%s' % (rec.year_id.name, rec.name, (' – ' + new) if new else ''),
            'user_id': self.env.uid,
        } for rec in self])

    def _refresh_summaries(self):
        """Cập nhật tổng hợp năm học của mọi người trong các bản ghi này (sau khi duyệt hoặc mở lại)."""
        self.env['edu.hr.research.summary']._refresh(self.participant_ids.employee_id, self.year_id)

    def _do_submit(self):
        self._check_actor()
        self._lock_expect('draft', 'returned')
        for rec in self:
            problems = rec._problems()
            if problems:
                raise UserError('\n'.join(problems))
        self._transition('submitted', return_reason=False)
        self._audit(_('NCKH: gửi duyệt'))

    def _do_return(self, reason):
        self._check_actor()
        reason = self._clean_reason(reason)
        self._lock_expect('submitted')
        self._transition('returned', return_reason=reason, approved_by=False, approved_at=False)
        self._audit(_('NCKH: trả lại'), new=reason)

    def _do_approve(self, user):
        self._check_actor()
        self._lock_expect('submitted')
        for rec in self:
            problems = rec._problems(approval=True)
            if problems:
                raise UserError('\n'.join(problems))
        self._transition('approved', approved_by=user.id, approved_at=fields.Datetime.now(), return_reason=False)
        self._audit(_('NCKH: duyệt'))
        self._refresh_summaries()
        # Admin được duyệt bản ghi có tên mình (không chặn) nhưng phải để lại dấu vết riêng, dễ tìm.
        own = self.filtered(lambda rec: user.employee_id and user.employee_id in rec.declarant_id | rec.participant_ids.employee_id)
        if own:
            own._audit(_('NCKH: người duyệt tự duyệt bản ghi của chính mình'), new=user.name)
            for rec in own:
                rec.message_post(body=_('%s tự duyệt bản ghi có tên mình (Admin kiêm Phụ trách).', user.name))

    def _do_reopen(self, reason):
        """Mở lại bản ghi đã duyệt về Nháp: chỉ Admin kiêm Phụ trách, có lý do, có nhật ký; không mở nếu năm học khóa."""
        if not self.env.user._edu_is_hr_admin():
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự được mở lại bản ghi đã duyệt.'))
        reason = self._clean_reason(reason)
        self._lock_expect('approved')
        self._transition('draft', approved_by=False, approved_at=False)
        self._audit(_('NCKH: mở lại'), new=reason)
        self._refresh_summaries()

    # --- Nút trên giao diện quản trị (Admin kiêm Phụ trách) ---
    def action_submit(self):
        self._do_submit()
        return True

    def action_approve(self):
        self._check_actor()
        self._do_approve(self.env.user)
        return True

    def action_return_wizard(self):
        return self._reason_wizard('return')

    def action_reopen_wizard(self):
        return self._reason_wizard('reopen')

    def _reason_wizard(self, kind):
        self.ensure_one()
        self._check_actor()
        return {
            'type': 'ir.actions.act_window', 'name': _('Trả lại bản ghi') if kind == 'return' else _('Mở lại bản ghi'),
            'res_model': 'edu.hr.research.reason.wizard', 'view_mode': 'form', 'target': 'new',
            'context': {'default_record_id': self.id, 'default_kind': kind},
        }
