"""Phiếu KPI (bảng RD PHIEU_KPI): một phiếu cho mỗi (kỳ, nhân sự, nhóm).

Luồng: Đang thực hiện → Đã gửi → (Trả lại → Đang thực hiện) → Đã đánh giá → Đã khóa.
* Nhân sự nhập kết quả tự khai rồi gửi; đơn vị (Trưởng/Phó, Thư ký khoa) hoặc Admin nhập kết quả xác nhận, hoặc trả lại
  kèm lý do. Phiếu của người đang giữ vai quyền theo phạm vi, và phiếu của chính người đánh giá, do Admin đánh giá.
* Điểm cuối = điểm đơn vị; xếp loại theo thang của bộ tiêu chí; chỉ có sau khi đơn vị đánh giá.
* Đơn vị trên phiếu được chụp lúc sinh phiếu; điều chuyển sau đó không đổi người có quyền đánh giá phiếu này.
Ghi trực tiếp (ORM) chỉ Admin kiêm Phụ trách; mọi người khác đi qua `edu.hr.kpi.service` (đã kiểm vai, mở cổng
`kpi_operation`). `state` chỉ đổi bằng các hàm chuyển trạng thái.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import float_round

from odoo.addons.edu_hr.models.status_log import DEPARTURE_STATUS

from .kpi_gate import in_kpi_operation, in_state_write, kpi_operation, state_write
from .kpi_period import GROUP_FLAGS
from .kpi_template import STAFF_GROUPS

SHEET_STATES = [
    ('in_progress', 'Đang thực hiện'), ('submitted', 'Đã gửi'), ('returned', 'Trả lại'),
    ('evaluated', 'Đã đánh giá'), ('locked', 'Đã khóa'),
]
SELF_STATES = ('in_progress', 'returned')
MAX_COMMENT = 2000
MIN_REASON = 5
MAX_REASON = 1000
STATE_FIELDS = frozenset({'state', 'return_reason', 'evaluator_id', 'evaluated_at', 'submitted_at'})
IDENTITY_FIELDS = frozenset({'period_id', 'employee_id', 'staff_group', 'template_id', 'department_id'})
DEPARTED = tuple(code for code, _label in DEPARTURE_STATUS)


class EduHrKpiSheet(models.Model):
    _name = 'edu.hr.kpi.sheet'
    _inherit = ['edu.hr.silent.thread']
    _description = 'Phiếu KPI'
    _order = 'period_id desc, department_id, employee_id, staff_group'

    period_id = fields.Many2one('edu.hr.kpi.period', 'Kỳ đánh giá', required=True, ondelete='restrict', index=True)
    year_id = fields.Many2one(related='period_id.year_id', store=True, index=True)
    employee_id = fields.Many2one('hr.employee', 'Nhân sự', required=True, ondelete='restrict', index=True)
    staff_group = fields.Selection(STAFF_GROUPS, 'Nhóm', required=True)
    template_id = fields.Many2one('edu.hr.kpi.template', 'Bộ tiêu chí', required=True, ondelete='restrict')
    department_id = fields.Many2one('hr.department', 'Đơn vị (chụp lúc sinh phiếu)', ondelete='restrict', index=True)
    state = fields.Selection(SHEET_STATES, 'Trạng thái', default='in_progress', required=True, readonly=True,
                             copy=False, tracking=True, index=True)
    line_ids = fields.One2many('edu.hr.kpi.sheet.line', 'sheet_id', 'Dòng phiếu')
    self_score = fields.Float('Điểm tự đánh giá', compute='_compute_scores', store=True, digits=(16, 2))
    unit_score = fields.Float('Điểm đơn vị', compute='_compute_scores', store=True, digits=(16, 2))
    final_score = fields.Float('Điểm cuối', compute='_compute_scores', store=True, digits=(16, 2),
                               aggregator='avg')   # thống kê lấy trung bình, không cộng điểm các phiếu
    rating_name = fields.Char('Xếp loại', compute='_compute_scores', store=True)
    comment = fields.Text('Nhận xét của đơn vị')
    return_reason = fields.Char('Lý do trả lại', readonly=True, copy=False)
    evaluator_id = fields.Many2one('res.users', 'Người đánh giá', readonly=True, copy=False)
    evaluated_at = fields.Datetime('Đánh giá lúc', readonly=True, copy=False)
    submitted_at = fields.Datetime('Gửi lúc', readonly=True, copy=False)
    self_overdue = fields.Boolean('Quá hạn tự đánh giá', compute='_compute_overdue')
    unit_overdue = fields.Boolean('Quá hạn đơn vị đánh giá', compute='_compute_overdue')
    company_id = fields.Many2one(related='period_id.company_id', store=True, index=True)

    _sheet_unique = models.Constraint(
        'UNIQUE(period_id, employee_id, staff_group)', 'Nhân sự đã có phiếu KPI của nhóm này trong kỳ.')

    @api.depends('employee_id.name', 'staff_group', 'period_id.name')
    def _compute_display_name(self):
        labels = dict(STAFF_GROUPS)
        for rec in self:
            rec.display_name = '%s – %s (%s)' % (
                rec.employee_id.sudo().name or '', labels.get(rec.staff_group, ''), rec.period_id.sudo().name or '')

    # ------------------------------------------------------------------
    # Điểm và xếp loại
    # ------------------------------------------------------------------
    @api.depends('line_ids.self_points', 'line_ids.unit_points', 'evaluated_at', 'template_id')
    def _compute_scores(self):
        for rec in self:
            rec.self_score = min(float_round(sum(rec.line_ids.mapped('self_points')), 2), 100.0)
            rec.unit_score = min(float_round(sum(rec.line_ids.mapped('unit_points')), 2), 100.0)
            rec.final_score = rec.unit_score if rec.evaluated_at else 0.0
            rec.rating_name = rec._rating_for(rec.final_score) if rec.evaluated_at else ''

    def _rating_for(self, score):
        self.ensure_one()
        for band in self.template_id.sudo().band_ids.sorted('score_from'):
            if band.score_from <= score <= band.score_to:
                return band.name
        return ''

    @api.depends('state', 'period_id.self_deadline', 'period_id.unit_deadline')
    def _compute_overdue(self):
        today = self.env['edu.hr.scope.grant']._scope_today()
        for rec in self:
            period = rec.period_id
            rec.self_overdue = bool(
                rec.state in SELF_STATES and period.state == 'running' and period.self_deadline and today > period.self_deadline)
            rec.unit_overdue = bool(
                rec.state == 'submitted' and period.state == 'running' and period.unit_deadline and today > period.unit_deadline)

    # ------------------------------------------------------------------
    # Bảo vệ
    # ------------------------------------------------------------------
    @api.model
    def _check_actor(self):
        if not (self.env.user._edu_is_hr_admin() or in_kpi_operation(self.env)):
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự được ghi trực tiếp phiếu KPI; '
                                'nhân sự và đơn vị thao tác qua màn hình KPI.'))

    def check_access(self, operation):
        """Phiếu KPI là dữ liệu nhạy cảm: chỉ Admin kiêm Phụ trách đọc/ghi qua ORM (người khác đi qua dịch vụ có kiểm vai)."""
        if not self.env.su and not self.env.user._edu_is_hr_admin():
            raise AccessError(_('Không có quyền truy cập phiếu KPI.'))
        return super().check_access(operation)

    @api.model_create_multi
    def create(self, vals_list):
        self._check_actor()
        Template = self.env['edu.hr.kpi.template'].sudo()
        Employee = self.env['hr.employee'].sudo()
        for vals in vals_list:
            period = self.env['edu.hr.kpi.period'].sudo().browse(vals.get('period_id'))
            if not period.exists() or period.state != 'running':
                raise UserError(_('Chỉ tạo phiếu khi kỳ đang đánh giá.'))
            if vals.get('state', 'in_progress') != 'in_progress':
                raise UserError(_('Phiếu mới phải ở trạng thái Đang thực hiện.'))
            template = Template.browse(vals.get('template_id'))
            if template.state != 'published' or template.staff_group != vals.get('staff_group'):
                raise UserError(_('Phiếu phải dùng bộ tiêu chí đang ban hành của đúng nhóm.'))
            employee = Employee.browse(vals.get('employee_id'))
            flag = GROUP_FLAGS.get(vals.get('staff_group'))
            if not employee.exists() or not flag or not employee[flag]:
                raise UserError(_('Nhân sự không thuộc nhóm %s.', dict(STAFF_GROUPS).get(vals.get('staff_group'), '')))
            if not employee.active or employee.work_status in DEPARTED:
                raise UserError(_('Không tạo phiếu cho nhân sự đã nghỉ việc/nghỉ hưu.'))
            vals.setdefault('department_id', employee.department_id.id)
            if 'line_ids' not in vals:
                vals['line_ids'] = [(0, 0, {
                    'criterion_id': crit.id, 'sequence': crit.sequence, 'code': crit.code, 'name': crit.name,
                    'measure': crit.measure, 'uom': crit.uom, 'source': crit.source, 'weight': crit.weight,
                    'target': crit.target}) for crit in template.criterion_ids]
        sheets = super().create(vals_list)
        sheets.line_ids._sync_research()
        return sheets

    def write(self, vals):
        self._check_actor()
        if vals.keys() & STATE_FIELDS and not in_state_write(self.env):
            raise UserError(_('Không ghi trực tiếp trạng thái phiếu; dùng các nút Gửi, Đánh giá, Trả lại.'))
        if vals.keys() & IDENTITY_FIELDS:
            raise UserError(_('Không đổi kỳ, nhân sự, nhóm, bộ tiêu chí hoặc đơn vị của phiếu đã tạo.'))
        if any(rec.state == 'locked' for rec in self) and not in_state_write(self.env):
            raise UserError(_('Phiếu đã khóa: không thay đổi.'))
        if 'comment' in vals and not in_state_write(self.env) and any(rec.state != 'submitted' for rec in self):
            raise UserError(_('Chỉ ghi nhận xét khi phiếu đã gửi và đang chờ đánh giá.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _check_unlink(self):
        self._check_actor()
        if any(rec.state != 'in_progress' or rec.period_id.state != 'running' for rec in self):
            raise UserError(_('Chỉ xóa được phiếu đang thực hiện của kỳ đang đánh giá.'))

    # ------------------------------------------------------------------
    # Sinh phiếu, đồng bộ giờ NCKH
    # ------------------------------------------------------------------
    @api.model
    def _create_sheets(self, period, employees, group, template, manual=False):
        """Tạo phiếu cho `employees` (đã được kiểm điều kiện ở nơi gọi, ORM kiểm lại ở `create`)."""
        if manual and any(emp.work_status in DEPARTED or not emp.active for emp in employees):
            raise UserError(_('Không thêm phiếu cho nhân sự đã nghỉ việc/nghỉ hưu.'))
        return self.create([{
            'period_id': period.id, 'employee_id': emp.id, 'staff_group': group, 'template_id': template.id,
        } for emp in employees])

    @api.model
    def _sync_research(self, employees, years):
        """Cập nhật giờ NCKH trên dòng nguồn NCKH của phiếu chưa khóa (gọi khi bản ghi NCKH được duyệt hoặc mở lại)."""
        sheets = self.sudo().search([
            ('employee_id', 'in', employees.ids), ('year_id', 'in', years.ids), ('state', '!=', 'locked')])
        sheets.line_ids.filtered(lambda line: line.source == 'research_hours')._sync_research()

    # ------------------------------------------------------------------
    # Chuyển trạng thái (hàm thật; kiểm vai nằm ở dịch vụ hoặc nút của Admin)
    # ------------------------------------------------------------------
    def _require(self, states, label):
        for rec in self:
            if rec.state not in states or rec.period_id.state != 'running':
                raise UserError(_('Phiếu của %(name)s không thể %(label)s ở trạng thái hiện tại.',
                                  name=rec.employee_id.name, label=label))

    def _do_submit(self):
        self._require(SELF_STATES, _('gửi'))
        with kpi_operation(self.env):
            self.line_ids._sync_research()
            with state_write(self.env):
                self.write({'state': 'submitted', 'submitted_at': fields.Datetime.now(), 'return_reason': False,
                            'evaluator_id': False, 'evaluated_at': False})
            for line in self.line_ids.filtered(lambda l: l.source == 'manual'):
                # Kết quả xác nhận bắt đầu bằng kết quả tự khai; đơn vị sửa lại nếu khác.
                line.write({'unit_value': line.self_value})
        for rec in self:
            rec.message_post(body=_('Đã gửi phiếu KPI để đơn vị đánh giá.'))

    def _do_return(self, reason):
        reason = ' '.join((reason or '').split())
        if len(reason) < MIN_REASON or len(reason) > MAX_REASON:
            raise UserError(_('Lý do trả lại cần từ %(min)s đến %(max)s ký tự.', min=MIN_REASON, max=MAX_REASON))
        self._require(('submitted',), _('trả lại'))
        with kpi_operation(self.env), state_write(self.env):
            self.write({'state': 'returned', 'return_reason': reason, 'evaluator_id': self.env.uid})
        for rec in self:
            rec.message_post(body=_('Trả lại phiếu KPI: %s', reason))

    def _do_evaluate(self, unit_values=None, comment=None):
        """Đơn vị xác nhận. `unit_values` = {line_id: kết quả} phải đủ mọi dòng nhập tay; None = dùng giá trị đã có trên dòng."""
        self._require(('submitted',), _('đánh giá'))
        comment = ' '.join((comment or '').split()) if comment is not None else None
        if comment is not None and len(comment) > MAX_COMMENT:
            raise UserError(_('Nhận xét dài tối đa %s ký tự.', MAX_COMMENT))
        for rec in self:
            manual = rec.line_ids.filtered(lambda line: line.source == 'manual')
            if unit_values is not None:
                if set(unit_values) != set(manual.ids):
                    raise UserError(_('Cần nhập kết quả xác nhận cho đủ mọi tiêu chí nhập tay của phiếu.'))
        with kpi_operation(self.env):
            if unit_values is not None:
                for rec in self:
                    for line in rec.line_ids.filtered(lambda l: l.source == 'manual'):
                        line.write({'unit_value': unit_values[line.id]})
            self.line_ids._sync_research()
            with state_write(self.env):
                vals = {'state': 'evaluated', 'evaluator_id': self.env.uid, 'evaluated_at': fields.Datetime.now()}
                if comment is not None:
                    vals['comment'] = comment
                self.write(vals)
        for rec in self:
            rec.message_post(body=_('Đã đánh giá phiếu KPI: %(score)s điểm, xếp loại "%(rating)s".',
                                    score=rec.final_score, rating=rec.rating_name or _('chưa có thang')))

    def _lock(self):
        """Khóa kỳ: chụp giờ NCKH rồi đóng băng phiếu (chạy trong cổng của kỳ)."""
        for rec in self:
            lines = rec.line_ids.filtered(lambda line: line.source == 'research_hours')
            lines._snapshot_research()
        with state_write(self.env):
            self.write({'state': 'locked'})

    # ------------------------------------------------------------------
    # Nút của Admin trên form phiếu (Admin thao tác thay: kiểm bằng `_edu_is_hr_admin`)
    # ------------------------------------------------------------------
    def _check_admin_button(self):
        if not self.env.user._edu_is_hr_admin():
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự được thao tác thay trên phiếu KPI.'))

    def action_submit(self):
        self._check_admin_button()
        self.sudo()._do_submit()
        return True

    def action_evaluate(self):
        self._check_admin_button()
        for rec in self:
            if rec.employee_id.user_id == self.env.user:
                rec.message_post(body=_('Admin tự đánh giá phiếu KPI của chính mình.'))
        self.sudo()._do_evaluate(None, None)
        return True

    def action_return(self):
        self._check_admin_button()
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': _('Trả lại phiếu KPI'),
            'res_model': 'edu.hr.kpi.sheet.return.wizard', 'view_mode': 'form', 'target': 'new',
            'context': {'default_sheet_id': self.id},
        }


class EduHrKpiSheetReturnWizard(models.TransientModel):
    _name = 'edu.hr.kpi.sheet.return.wizard'
    _description = 'Trả lại phiếu KPI'

    sheet_id = fields.Many2one('edu.hr.kpi.sheet', 'Phiếu', required=True, ondelete='cascade')
    reason = fields.Char('Lý do trả lại', required=True)

    def action_confirm(self):
        self.ensure_one()
        self.sheet_id._check_admin_button()
        self.sheet_id.sudo()._do_return(self.reason)
        return {'type': 'ir.actions.act_window_close'}
