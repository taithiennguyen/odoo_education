"""Kỳ đánh giá KPI (bảng RD KY_DANH_GIA): mỗi năm học một kỳ.

Vòng đời: Nháp → Đang đánh giá → Đã khóa. Chỉ Admin kiêm Phụ trách nhân sự:
* Mở kỳ: sinh phiếu cho nhân sự Đang công tác, mỗi nhóm mình thuộc một phiếu (người "Cả hai" có hai phiếu), chụp đơn vị
  chính và bản sao tiêu chí của bộ đang ban hành. Người Tạm nghỉ không sinh tự động; Admin thêm phiếu bằng tay.
* Khóa kỳ: điểm và xếp loại cố định, giờ NCKH được chụp vào `edu.hr.kpi.line.research`; sửa NCKH sau đó không đổi điểm.
Hạn tự đánh giá và hạn đơn vị đánh giá chỉ để nhắc (quá hạn hiển thị cảnh báo, không chặn).
"""
from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .kpi_gate import in_kpi_operation, in_state_write, kpi_operation, state_write
from .kpi_template import STAFF_GROUPS

PERIOD_STATES = [('draft', 'Nháp'), ('running', 'Đang đánh giá'), ('locked', 'Đã khóa')]
GROUP_FLAGS = {'lecturer': 'is_lecturer', 'staff': 'is_staff'}
IDENTITY_FIELDS = frozenset({'year_id'})


class EduHrKpiPeriod(models.Model):
    _name = 'edu.hr.kpi.period'
    _inherit = ['edu.hr.kpi.silent.thread']
    _description = 'Kỳ đánh giá KPI'
    _order = 'year_id desc, id desc'

    name = fields.Char('Tên kỳ', required=True, tracking=True)
    year_id = fields.Many2one('edu.hr.academic.year', 'Năm học', required=True, ondelete='restrict', index=True,
                              tracking=True)
    self_deadline = fields.Date('Hạn tự đánh giá', tracking=True)
    unit_deadline = fields.Date('Hạn đơn vị đánh giá', tracking=True)
    state = fields.Selection(PERIOD_STATES, 'Trạng thái', default='draft', required=True, readonly=True, copy=False,
                             tracking=True, index=True)
    opened_at = fields.Datetime('Mở kỳ lúc', readonly=True, copy=False)
    locked_by = fields.Many2one('res.users', 'Người khóa', readonly=True, copy=False)
    locked_at = fields.Datetime('Khóa lúc', readonly=True, copy=False)
    sheet_ids = fields.One2many('edu.hr.kpi.sheet', 'period_id', 'Phiếu KPI')
    sheet_count = fields.Integer('Số phiếu', compute='_compute_counts')
    evaluated_count = fields.Integer('Đã đánh giá', compute='_compute_counts')
    company_id = fields.Many2one('res.company', 'Công ty', default=lambda self: self.env.company, index=True)

    _year_unique = models.Constraint('UNIQUE(year_id)', 'Mỗi năm học chỉ có một kỳ đánh giá KPI.')

    @api.depends('sheet_ids.state')
    def _compute_counts(self):
        counts = {}
        if self.ids:
            for period, state, count in self.env['edu.hr.kpi.sheet'].sudo()._read_group(
                    [('period_id', 'in', self.ids)], ['period_id', 'state'], ['__count']):
                counts.setdefault(period.id, {})[state] = count
        for rec in self:
            by_state = counts.get(rec.id, {})
            rec.sheet_count = sum(by_state.values())
            rec.evaluated_count = by_state.get('evaluated', 0) + by_state.get('locked', 0)

    @api.constrains('self_deadline', 'unit_deadline')
    def _check_deadlines(self):
        for rec in self:
            if rec.self_deadline and rec.unit_deadline and rec.unit_deadline < rec.self_deadline:
                raise ValidationError(_('Hạn đơn vị đánh giá không được trước hạn tự đánh giá.'))

    # ------------------------------------------------------------------
    # Bảo vệ
    # ------------------------------------------------------------------
    @api.model
    def _check_administrator(self):
        if not (self.env.user._edu_is_hr_admin() or in_kpi_operation(self.env)):
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự được quản lý kỳ đánh giá KPI.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_administrator()
        years = self.env['edu.hr.academic.year'].browse([v['year_id'] for v in vals_list if v.get('year_id')])
        names = dict(zip(years.ids, years.mapped('name')))
        for vals in vals_list:
            if vals.get('state', 'draft') != 'draft' and not in_state_write(self.env):
                raise UserError(_('Kỳ mới phải ở trạng thái Nháp; dùng nút Mở kỳ.'))
            if vals.get('name'):
                vals['name'] = ' '.join(vals['name'].split())
            elif vals.get('year_id'):
                vals['name'] = _('KPI năm học %s', names.get(vals['year_id'], ''))
        return super().create(vals_list)

    def write(self, vals):
        self._check_administrator()
        if 'state' in vals and not in_state_write(self.env):
            raise UserError(_('Không ghi trực tiếp trạng thái kỳ; dùng nút Mở kỳ hoặc Khóa kỳ.'))
        if vals.keys() & IDENTITY_FIELDS and any(rec.state != 'draft' for rec in self):
            raise UserError(_('Kỳ đã mở: không đổi năm học của kỳ.'))
        if any(rec.state == 'locked' for rec in self) and not in_state_write(self.env):
            raise UserError(_('Kỳ đã khóa: không thay đổi.'))
        if vals.get('name'):
            vals = dict(vals, name=' '.join(vals['name'].split()))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _check_unlink(self):
        self._check_administrator()
        if any(rec.state != 'draft' for rec in self):
            raise UserError(_('Chỉ xóa được kỳ ở trạng thái Nháp.'))

    # ------------------------------------------------------------------
    # Sinh phiếu
    # ------------------------------------------------------------------
    def _published_templates(self):
        """Bộ đang ban hành theo nhóm: {'lecturer': template, 'staff': template}."""
        self.ensure_one()
        templates = self.env['edu.hr.kpi.template'].sudo().search([
            ('state', '=', 'published'), ('company_id', 'in', [False, self.company_id.id])])
        return {template.staff_group: template for template in templates}

    def _generate_sheets(self):
        """Tạo phiếu còn thiếu cho nhân sự Đang công tác; chạy lặp không tạo trùng. Trả {nhóm: số phiếu mới} và nhóm thiếu bộ."""
        self.ensure_one()
        templates = self._published_templates()
        employees = self.env['hr.employee'].sudo().search([
            ('work_status', '=', 'active'), ('company_id', 'in', [False, self.company_id.id])])
        have = {(sheet.employee_id.id, sheet.staff_group)
                for sheet in self.env['edu.hr.kpi.sheet'].sudo().search([('period_id', '=', self.id)])}
        created = {}
        missing = []
        for group, flag in GROUP_FLAGS.items():
            template = templates.get(group)
            people = employees.filtered(lambda emp: emp[flag] and (emp.id, group) not in have)
            if not template:
                if people:
                    missing.append(group)
                continue
            if people:
                with kpi_operation(self.env):
                    self.env['edu.hr.kpi.sheet'].sudo().with_context(tracking_disable=True)._create_sheets(
                        self, people, group, template)
            created[group] = len(people)
        return created, missing

    def _log_generation(self, created, missing):
        labels = dict(STAFF_GROUPS)
        parts = [_('%(group)s: %(count)s phiếu mới', group=labels[group], count=count) for group, count in created.items()]
        message = _('Sinh phiếu KPI: %s.', '; '.join(parts) if parts else _('không có phiếu mới'))
        if missing:
            message += ' ' + _('Chưa sinh phiếu cho nhóm %s vì chưa có bộ tiêu chí đang ban hành.',
                               ', '.join(labels[group] for group in missing))
        self.message_post(body=message)
        return message

    def action_open(self):
        self._check_administrator()
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_('Kỳ "%s" không ở trạng thái Nháp.', rec.name))
            if not rec._published_templates():
                raise UserError(_('Chưa có bộ tiêu chí nào đang ban hành: ban hành bộ cho Giảng viên và/hoặc Chuyên viên '
                                  'trước khi mở kỳ.'))
            with state_write(self.env):
                rec.write({'state': 'running', 'opened_at': fields.Datetime.now()})
            created, missing = rec._generate_sheets()
            rec._log_generation(created, missing)
        return True

    def action_generate_sheets(self):
        """Bổ sung phiếu cho người mới đủ điều kiện sau khi đã mở kỳ."""
        self._check_administrator()
        for rec in self:
            if rec.state != 'running':
                raise UserError(_('Chỉ sinh thêm phiếu khi kỳ đang đánh giá.'))
            created, missing = rec._generate_sheets()
            rec._log_generation(created, missing)
        return True

    def add_sheet(self, employee, group):
        """Admin thêm phiếu bằng tay (ví dụ người Tạm nghỉ hoặc vào giữa kỳ). Trả phiếu vừa tạo."""
        self.ensure_one()
        self._check_administrator()
        if self.state != 'running':
            raise UserError(_('Chỉ thêm phiếu khi kỳ đang đánh giá.'))
        template = self._published_templates().get(group)
        if not template:
            raise UserError(_('Nhóm %s chưa có bộ tiêu chí đang ban hành.', dict(STAFF_GROUPS).get(group, group)))
        with kpi_operation(self.env):
            return self.env['edu.hr.kpi.sheet'].sudo().with_context(tracking_disable=True)._create_sheets(
                self, employee.sudo(), group, template, manual=True)

    # ------------------------------------------------------------------
    # Khóa kỳ
    # ------------------------------------------------------------------
    def action_lock(self):
        self._check_administrator()
        for rec in self:
            if rec.state != 'running':
                raise UserError(_('Chỉ khóa được kỳ đang đánh giá.'))
            sheets = rec.sheet_ids.sudo()
            pending = sheets.filtered(lambda sheet: sheet.state != 'evaluated')
            with kpi_operation(self.env), state_write(self.env):
                sheets._lock()
                rec.write({'state': 'locked', 'locked_by': self.env.uid, 'locked_at': fields.Datetime.now()})
            message = _('Đã khóa kỳ: %(total)s phiếu, trong đó %(pending)s phiếu chưa được đánh giá (không có điểm cuối).',
                        total=len(sheets), pending=len(pending))
            rec.message_post(body=message)
        return True

    def action_lock_wizard(self):
        """Nút "Khóa kỳ": hộp thoại cảnh báo (số phiếu chưa đánh giá, danh sách đơn vị) trước khi khóa thật."""
        self.ensure_one()
        self._check_administrator()
        if self.state != 'running':
            raise UserError(_('Chỉ khóa được kỳ đang đánh giá.'))
        return {
            'type': 'ir.actions.act_window', 'name': _('Khóa kỳ %s', self.name),
            'res_model': 'edu.hr.kpi.period.lock.wizard', 'view_mode': 'form', 'target': 'new',
            'context': {'default_period_id': self.id},
        }

    def action_open_sheets(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': _('Phiếu KPI – %s', self.name), 'res_model': 'edu.hr.kpi.sheet',
            'view_mode': 'list,form', 'domain': [('period_id', '=', self.id)],
            'context': {'default_period_id': self.id},
        }


class EduHrKpiPeriodLockWizard(models.TransientModel):
    _name = 'edu.hr.kpi.period.lock.wizard'
    _description = 'Cảnh báo trước khi khóa kỳ KPI'

    period_id = fields.Many2one('edu.hr.kpi.period', 'Kỳ', required=True, ondelete='cascade')
    total_count = fields.Integer('Tổng số phiếu', compute='_compute_summary')
    pending_count = fields.Integer('Phiếu chưa được đánh giá', compute='_compute_summary')
    summary = fields.Html('Chi tiết', compute='_compute_summary', sanitize=False)

    @api.depends('period_id')
    def _compute_summary(self):
        labels = dict(self.env['edu.hr.kpi.sheet']._fields['state']._description_selection(self.env))
        for wizard in self:
            sheets = self.env['edu.hr.kpi.sheet'].sudo().search([('period_id', '=', wizard.period_id.id)])
            pending = sheets.filtered(lambda sheet: sheet.state != 'evaluated')
            wizard.total_count, wizard.pending_count = len(sheets), len(pending)
            if not pending:
                wizard.summary = Markup('<p>%s</p>') % _('Tất cả %s phiếu đã được đánh giá.', len(sheets))
                continue
            items = []
            for department, group in sorted(pending.grouped('department_id').items(), key=lambda item: item[0].complete_name or ''):
                states = {}
                for sheet in group:
                    states[sheet.state] = states.get(sheet.state, 0) + 1
                detail = ', '.join('%s %s' % (count, labels[state].lower()) for state, count in states.items())
                items.append(Markup('<li>%s: <b>%s</b> phiếu (%s)</li>') % (
                    department.complete_name or _('Chưa có đơn vị'), len(group), detail))
            wizard.summary = (
                Markup('<p>%s</p><ul>') % _('Khi khóa, %(pending)s trên %(total)s phiếu chưa được đơn vị đánh giá sẽ '
                                            'không có điểm cuối và xếp loại; không mở khóa lại được. Các đơn vị còn phiếu:',
                                            pending=len(pending), total=len(sheets))
                + Markup('').join(items) + Markup('</ul>'))

    def action_confirm(self):
        self.ensure_one()
        self.period_id.action_lock()
        return {'type': 'ir.actions.act_window_close'}
