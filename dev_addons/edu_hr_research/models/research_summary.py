"""Tổng hợp giờ NCKH theo năm học (bảng RD TONG_HOP_NCKH_NAM, tài liệu 15 mục 4.3, tài liệu 18 mục 4).

Quyết định của Thiện (10/12/2026): giờ dư chỉ ghi nhận ở năm học đó, không bảo lưu sang năm sau (Q6); không có hệ số
nhân tổng giờ (Q7); chế độ làm việc để sau, Admin nhập thẳng định mức từng người (Q8). Vì vậy công thức gọn lại:

    định mức thực tính = định mức × (1 − tỷ lệ miễn giảm) × (tỷ lệ kiêm nhiệm nếu > 0, ngược lại 1)
    kết quả            = tổng giờ thực hiện − định mức thực tính        (âm là thiếu)
    giờ dư năm học     = max(0, kết quả)

Tổng giờ thực hiện = tổng giờ được tính của nhân sự trong bản ghi Đã duyệt, có ghi danh HCMUTE, thuộc năm học.
Ghi trực tiếp chỉ Admin kiêm Phụ trách; tổng giờ do máy chủ tính lại mỗi khi bản ghi được duyệt hoặc mở lại.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import float_compare

from .research_gate import in_research_operation, research_operation
from .research_participant import HOURS_DIGITS

RESULTS = [('no_quota', 'Chưa nhập định mức'), ('done', 'Hoàn thành'), ('not_done', 'Không hoàn thành')]
INPUT_FIELDS = frozenset({'quota', 'reduction_rate', 'reduction_reason', 'concurrent_rate'})
IDENTITY_FIELDS = frozenset({'employee_id', 'year_id'})
MAX_QUOTA = 100000.0


class EduHrResearchSummary(models.Model):
    _name = 'edu.hr.research.summary'
    _inherit = ['edu.hr.silent.thread']
    _description = 'Tổng hợp NCKH năm học'
    _order = 'year_id desc, faculty_id, employee_id'

    employee_id = fields.Many2one('hr.employee', 'Nhân sự', required=True, index=True, ondelete='restrict')
    year_id = fields.Many2one('edu.hr.academic.year', 'Năm học', required=True, index=True, ondelete='restrict')
    quota = fields.Float('Định mức nghĩa vụ (giờ)', digits=HOURS_DIGITS, tracking=True,
                         help='Admin nhập thẳng cho từng người; 0 nghĩa là chưa nhập.')
    reduction_rate = fields.Float('Tỷ lệ miễn/giảm', digits=(16, 4), tracking=True,
                                  help='Từ 0 (không miễn) đến 1 (miễn toàn bộ).')
    reduction_reason = fields.Char('Lý do miễn/giảm', tracking=True)
    concurrent_rate = fields.Float(
        'Tỷ lệ định mức khi kiêm nhiệm quản lý', digits=(16, 4), tracking=True,
        help='0 hoặc để trống: không kiêm nhiệm. Nếu có thì từ 0 đến 1 (ví dụ 0,8).')
    effective_quota = fields.Float('Định mức thực tính', compute='_compute_effective_quota', store=True,
                                   digits=HOURS_DIGITS)
    total_hours = fields.Float('Tổng giờ thực hiện', compute='_compute_total_hours', store=True, digits=HOURS_DIGITS)
    record_count = fields.Integer('Số công trình đã duyệt', compute='_compute_total_hours', store=True)
    balance = fields.Float('Kết quả (âm là thiếu)', compute='_compute_result', store=True, digits=HOURS_DIGITS)
    surplus_hours = fields.Float('Giờ dư trong năm học', compute='_compute_result', store=True, digits=HOURS_DIGITS,
                                 help='Chỉ ghi nhận ở năm học này, không bảo lưu sang năm sau.')
    result = fields.Selection(RESULTS, 'Đánh giá', compute='_compute_result', store=True, index=True)
    unit_frozen = fields.Boolean('Đã chụp đơn vị', readonly=True, copy=False,
                                 help='Bật khi khóa năm học, tắt khi mở khóa.')
    snapshot_department_id = fields.Many2one(
        'hr.department', 'Đơn vị khi khóa năm học', readonly=True, copy=False,
        help='Đơn vị công tác chính của nhân sự tại thời điểm khóa năm học; chỉ có khi năm học đang khóa.')
    department_id = fields.Many2one(
        'hr.department', 'Đơn vị', compute='_compute_department', store=True, index=True,
        help='Năm học đã khóa: đơn vị đã chụp khi khóa. Năm học chưa khóa: đơn vị công tác chính hiện tại của nhân sự.')
    faculty_id = fields.Many2one(related='department_id.faculty_id', string='Khoa/Viện', store=True, index=True)
    year_state = fields.Selection(related='year_id.state', string='Trạng thái năm học')
    company_id = fields.Many2one('res.company', 'Công ty', default=lambda self: self.env.company, index=True)

    _unique_employee_year = models.Constraint(
        'UNIQUE(employee_id, year_id)', 'Nhân sự này đã có dòng tổng hợp của năm học này.')
    _quota_non_negative = models.Constraint('CHECK(quota >= 0)', 'Định mức không được âm.')
    _reduction_range = models.Constraint(
        'CHECK(reduction_rate >= 0 AND reduction_rate <= 1)', 'Tỷ lệ miễn/giảm phải từ 0 đến 1.')
    _concurrent_range = models.Constraint(
        'CHECK(concurrent_rate >= 0 AND concurrent_rate <= 1)', 'Tỷ lệ kiêm nhiệm phải từ 0 đến 1.')

    # ------------------------------------------------------------------
    # Tính
    # ------------------------------------------------------------------
    @api.depends('quota', 'reduction_rate', 'concurrent_rate')
    def _compute_effective_quota(self):
        for rec in self:
            ratio = rec.concurrent_rate if rec.concurrent_rate > 0 else 1.0
            rec.effective_quota = rec.quota * (1.0 - rec.reduction_rate) * ratio

    @api.depends('employee_id.department_id', 'unit_frozen', 'snapshot_department_id')
    def _compute_department(self):
        for rec in self:
            rec.department_id = rec.snapshot_department_id if rec.unit_frozen else rec.employee_id.sudo().department_id

    @api.depends('employee_id', 'year_id')
    def _compute_total_hours(self):
        """Tổng giờ Đã duyệt có ghi danh HCMUTE. Cũng được gọi lại bằng `_refresh` khi bản ghi đổi trạng thái."""
        parts = self.env['edu.hr.research.participant'].sudo()
        employees = self.employee_id.ids
        years = self.year_id.ids
        sums = {}
        if employees and years:
            for employee, year, hours, records in parts._read_group(
                    [('employee_id', 'in', employees), ('year_id', 'in', years), ('record_state', '=', 'approved'),
                     ('record_id.hcmute_affiliated', '=', True)],
                    ['employee_id', 'year_id'], ['counted_hours:sum', 'record_id:count_distinct']):
                sums[(employee.id, year.id)] = (hours or 0.0, records or 0)
        for rec in self:
            rec.total_hours, rec.record_count = sums.get((rec.employee_id.id, rec.year_id.id), (0.0, 0))

    @api.depends('effective_quota', 'total_hours', 'quota')
    def _compute_result(self):
        for rec in self:
            rec.balance = rec.total_hours - rec.effective_quota
            rec.surplus_hours = max(0.0, rec.balance)
            if float_compare(rec.quota, 0.0, precision_digits=2) <= 0:
                rec.result = 'no_quota'
            elif float_compare(rec.total_hours, rec.effective_quota, precision_digits=2) >= 0:
                rec.result = 'done'
            else:
                rec.result = 'not_done'

    # ------------------------------------------------------------------
    # Bảo vệ ghi
    # ------------------------------------------------------------------
    @api.model
    def _check_actor(self):
        if not (self.env.user._edu_is_hr_admin() or in_research_operation(self.env)):
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự được sửa tổng hợp NCKH năm học.'))

    def _check_year_open(self, years=None):
        for year in (years if years is not None else self.year_id):
            if year.state == 'locked':
                raise UserError(_('Năm học %s đã khóa: không thay đổi tổng hợp. Mở khóa (kèm lý do) trước nếu cần.', year.name))

    @api.constrains('reduction_rate', 'reduction_reason')
    def _check_reduction_reason(self):
        for rec in self:
            if rec.reduction_rate > 0 and not (rec.reduction_reason or '').strip():
                raise ValidationError(_('Có miễn/giảm thì phải nhập lý do miễn/giảm (%s).', rec.employee_id.name))

    @api.constrains('quota')
    def _check_quota_max(self):
        for rec in self:
            if rec.quota > MAX_QUOTA:
                raise ValidationError(_('Định mức vượt quá %s giờ.', int(MAX_QUOTA)))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_actor()
        years = self.env['edu.hr.academic.year'].browse({vals['year_id'] for vals in vals_list if vals.get('year_id')})
        self._check_year_open(years)
        for vals in vals_list:
            for name in ('reduction_reason',):
                if vals.get(name):
                    vals[name] = ' '.join(vals[name].split())
        return super().create(vals_list)

    def write(self, vals):
        self._check_actor()
        if vals.keys() & IDENTITY_FIELDS:
            raise UserError(_('Không đổi nhân sự hoặc năm học của dòng tổng hợp; xóa và tạo dòng mới.'))
        if vals.keys() & INPUT_FIELDS:
            self._check_year_open()
        if vals.get('reduction_reason'):
            vals = dict(vals, reduction_reason=' '.join(vals['reduction_reason'].split()))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _check_unlink(self):
        self._check_actor()
        self._check_year_open()
        if any(rec.record_count for rec in self):
            raise UserError(_('Không xóa dòng tổng hợp đã có công trình được duyệt.'))

    # ------------------------------------------------------------------
    # Đồng bộ với bản ghi NCKH
    # ------------------------------------------------------------------
    @api.model
    def _refresh(self, employees, years):
        """Bảo đảm có dòng tổng hợp cho mỗi (nhân sự, năm học) rồi tính lại tổng giờ. Gọi khi bản ghi được duyệt hoặc mở lại."""
        employees, years = employees.sudo(), years.sudo()
        if not employees or not years:
            return self.browse()
        rows = self.sudo().search([('employee_id', 'in', employees.ids), ('year_id', 'in', years.ids)])
        have = {(row.employee_id.id, row.year_id.id) for row in rows}
        missing = [{'employee_id': emp.id, 'year_id': year.id}
                   for year in years for emp in employees if (emp.id, year.id) not in have]
        if missing:
            with research_operation(self.env):
                rows |= self.sudo().with_context(tracking_disable=True).create(missing)
        self.env.add_to_compute(self._fields['total_hours'], rows)
        self.env.add_to_compute(self._fields['record_count'], rows)
        rows.flush_recordset()
        return rows

    @api.model
    def _generate(self, year):
        """Tạo dòng còn thiếu cho giảng viên đang công tác (Admin bấm nút trên năm học). Trả số dòng đã tạo."""
        employees = self.env['hr.employee'].sudo().search([('is_lecturer', '=', True), ('work_status', '=', 'active')])
        have = set(self.sudo().search([('year_id', '=', year.id)]).employee_id.ids)
        todo = employees.filtered(lambda emp: emp.id not in have)
        if todo:
            self.with_context(tracking_disable=True).create([{'employee_id': emp.id, 'year_id': year.id} for emp in todo])
        return len(todo)

    @api.model
    def _freeze_units(self, years):
        """Khóa năm học: chụp đơn vị chính hiện tại vào từng dòng; thống kê của năm đã khóa đọc giá trị này."""
        self._check_actor()
        rows = self.sudo().search([('year_id', 'in', years.ids)])
        with research_operation(self.env):
            for dept, group in rows.grouped(lambda row: row.employee_id.sudo().department_id).items():
                group.with_context(tracking_disable=True).write({'unit_frozen': True, 'snapshot_department_id': dept.id})
        return rows

    @api.model
    def _unfreeze_units(self, years):
        """Mở khóa: bỏ ảnh chụp, dòng đọc lại đơn vị chính hiện tại."""
        self._check_actor()
        rows = self.sudo().search([('year_id', 'in', years.ids), ('unit_frozen', '=', True)])
        with research_operation(self.env):
            rows.with_context(tracking_disable=True).write({'unit_frozen': False, 'snapshot_department_id': False})
        return rows

    def action_recompute(self):
        """Tính lại tổng giờ từ bản ghi đã duyệt (phòng khi dữ liệu bị sửa ngoài luồng)."""
        self._check_actor()
        self.env.add_to_compute(self._fields['total_hours'], self)
        self.env.add_to_compute(self._fields['record_count'], self)
        return True
