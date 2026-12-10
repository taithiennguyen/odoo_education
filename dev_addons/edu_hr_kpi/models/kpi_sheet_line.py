"""Dòng phiếu KPI (bảng RD DONG_PHIEU_KPI) và bảng chụp giờ NCKH khi khóa kỳ (DONG_PHIEU_NCKH).

Tên, trọng số, chỉ tiêu, kiểu đo, nguồn là bản sao từ tiêu chí lúc sinh phiếu (không đổi sau đó).
Tỷ lệ hoàn thành = min(kết quả / chỉ tiêu, 1); Đạt/Không đạt = 1 hoặc 0; điểm dòng = trọng số × tỷ lệ.
Dòng nguồn NCKH: kết quả là giờ NCKH đã duyệt của năm học của kỳ (tự lấy, không sửa được); chỉ Admin được ghi đè kèm
lý do (khi có lý do thì giá trị ghi đè thay cho giờ tự lấy ở cả điểm tự đánh giá và điểm đơn vị).
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import float_round

from .kpi_criterion import MEASURES, SOURCES
from .kpi_gate import in_kpi_operation, kpi_operation
from .kpi_sheet import MIN_REASON, SELF_STATES

MAX_VALUE = 1000000.0
SNAPSHOT_FIELDS = frozenset({'sheet_id', 'criterion_id', 'sequence', 'code', 'name', 'measure', 'uom', 'source',
                             'weight', 'target'})
MAX_OVERRIDE_REASON = 500


def ratio(measure, value, target):
    """Tỷ lệ hoàn thành của một tiêu chí, trong [0, 1]."""
    if measure == 'pass_fail':
        return 1.0 if value >= 1 else 0.0
    if target <= 0:
        return 0.0
    return max(0.0, min(value / target, 1.0))


class EduHrKpiSheetLine(models.Model):
    _name = 'edu.hr.kpi.sheet.line'
    _description = 'Dòng phiếu KPI'
    _order = 'sheet_id, sequence, id'

    sheet_id = fields.Many2one('edu.hr.kpi.sheet', 'Phiếu', required=True, ondelete='cascade', index=True)
    sheet_state = fields.Selection(related='sheet_id.state')
    criterion_id = fields.Many2one('edu.hr.kpi.criterion', 'Tiêu chí gốc', ondelete='restrict')
    sequence = fields.Integer('Thứ tự', default=10)
    code = fields.Char('Mã', required=True)
    name = fields.Char('Tiêu chí', required=True)
    measure = fields.Selection(MEASURES, 'Kiểu đo', required=True)
    uom = fields.Char('Đơn vị đo')
    source = fields.Selection(SOURCES, 'Nguồn kết quả', required=True)
    weight = fields.Float('Trọng số', required=True, digits=(16, 2))
    target = fields.Float('Chỉ tiêu', digits=(16, 2))
    self_value = fields.Float('Kết quả tự khai', digits=(16, 2))
    unit_value = fields.Float('Kết quả xác nhận', digits=(16, 2))
    research_value = fields.Float('Giờ NCKH đã duyệt', digits=(16, 2), readonly=True,
                                  help='Tự lấy từ tổng hợp NCKH của năm học; được chụp lại khi khóa kỳ.')
    override_value = fields.Float('Giá trị Admin ghi đè', digits=(16, 2))
    override_reason = fields.Char('Lý do ghi đè')
    overridden = fields.Boolean('Có ghi đè', compute='_compute_points', store=True)
    self_points = fields.Float('Điểm tự khai', compute='_compute_points', store=True, digits=(16, 2))
    unit_points = fields.Float('Điểm xác nhận', compute='_compute_points', store=True, digits=(16, 2))
    self_ratio = fields.Float('Tỷ lệ tự khai', compute='_compute_points', store=True, digits=(16, 4))
    unit_ratio = fields.Float('Tỷ lệ xác nhận', compute='_compute_points', store=True, digits=(16, 4))
    research_line_ids = fields.One2many('edu.hr.kpi.line.research', 'line_id', 'Giờ NCKH đã chụp')

    @api.depends('weight', 'target', 'measure', 'source', 'self_value', 'unit_value', 'research_value',
                 'override_value', 'override_reason')
    def _compute_points(self):
        for rec in self:
            rec.overridden = rec.source == 'research_hours' and bool((rec.override_reason or '').strip())
            if rec.source == 'research_hours':
                value = rec.override_value if rec.overridden else rec.research_value
                self_value = unit_value = value
            else:
                self_value, unit_value = rec.self_value, rec.unit_value
            rec.self_ratio = ratio(rec.measure, self_value, rec.target)
            rec.unit_ratio = ratio(rec.measure, unit_value, rec.target)
            rec.self_points = float_round(rec.weight * rec.self_ratio, 2)
            rec.unit_points = float_round(rec.weight * rec.unit_ratio, 2)

    @api.constrains('self_value', 'unit_value', 'override_value', 'research_value', 'measure')
    def _check_values(self):
        for rec in self:
            for label, value in ((_('Kết quả tự khai'), rec.self_value), (_('Kết quả xác nhận'), rec.unit_value),
                                 (_('Giá trị ghi đè'), rec.override_value), (_('Giờ NCKH'), rec.research_value)):
                if value < 0 or value > MAX_VALUE:
                    raise ValidationError(_('%(label)s của tiêu chí "%(name)s" phải từ 0 đến %(max)s.',
                                            label=label, name=rec.name, max=int(MAX_VALUE)))
            if rec.measure == 'percent' and (rec.self_value > 100 or rec.unit_value > 100):
                raise ValidationError(_('Tiêu chí "%s" đo theo phần trăm: kết quả phải từ 0 đến 100.', rec.name))
            if rec.measure == 'pass_fail' and (rec.self_value not in (0, 1) or rec.unit_value not in (0, 1)):
                raise ValidationError(_('Tiêu chí "%s" chỉ nhận 1 (Đạt) hoặc 0 (Không đạt).', rec.name))

    @api.constrains('source', 'override_value', 'override_reason')
    def _check_override(self):
        for rec in self:
            reason = ' '.join((rec.override_reason or '').split())
            if rec.source != 'research_hours':
                if reason or rec.override_value:
                    raise ValidationError(_('Chỉ tiêu chí nguồn giờ NCKH mới được ghi đè (tiêu chí "%s").', rec.name))
            elif rec.override_value and not reason:
                raise ValidationError(_('Ghi đè giờ NCKH của tiêu chí "%s" bắt buộc có lý do.', rec.name))
            elif reason and not MIN_REASON <= len(reason) <= MAX_OVERRIDE_REASON:
                raise ValidationError(_('Lý do ghi đè cần từ %(min)s đến %(max)s ký tự.',
                                        min=MIN_REASON, max=MAX_OVERRIDE_REASON))

    # ------------------------------------------------------------------
    # Bảo vệ
    # ------------------------------------------------------------------
    @api.model
    def _check_actor(self):
        if not (self.env.user._edu_is_hr_admin() or in_kpi_operation(self.env)):
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự được ghi trực tiếp dòng phiếu KPI.'))

    def check_access(self, operation):
        if not self.env.su and not self.env.user._edu_is_hr_admin():
            raise AccessError(_('Không có quyền truy cập dòng phiếu KPI.'))
        return super().check_access(operation)

    @api.model_create_multi
    def create(self, vals_list):
        self._check_actor()
        sheets = self.env['edu.hr.kpi.sheet'].sudo().browse([v['sheet_id'] for v in vals_list if v.get('sheet_id')])
        if any(sheet.state != 'in_progress' for sheet in sheets):
            raise UserError(_('Chỉ thêm dòng khi phiếu mới được tạo.'))
        for vals in vals_list:
            if vals.get('override_reason'):
                vals['override_reason'] = ' '.join(vals['override_reason'].split())
        return super().create(vals_list)

    def write(self, vals):
        self._check_actor()
        if vals.keys() & SNAPSHOT_FIELDS:
            raise UserError(_('Tên, trọng số, chỉ tiêu và nguồn của dòng phiếu là bản chụp từ bộ tiêu chí, không sửa.'))
        for rec in self:
            sheet = rec.sheet_id
            if sheet.state == 'locked' or sheet.period_id.state == 'locked':
                raise UserError(_('Phiếu đã khóa: không thay đổi.'))
            if 'self_value' in vals and (sheet.state not in SELF_STATES or sheet.period_id.state != 'running'):
                raise UserError(_('Chỉ nhập kết quả tự khai khi phiếu đang thực hiện hoặc bị trả lại.'))
            if 'unit_value' in vals and (sheet.state != 'submitted' or sheet.period_id.state != 'running'):
                raise UserError(_('Chỉ nhập kết quả xác nhận khi phiếu đã gửi và đang chờ đánh giá.'))
            if vals.keys() & {'self_value', 'unit_value'} and rec.source != 'manual':
                raise UserError(_('Tiêu chí "%s" lấy kết quả tự động từ NCKH, không nhập tay.', rec.name))
            if vals.keys() & {'override_value', 'override_reason'} and (
                    not self.env.user._edu_is_hr_admin() or sheet.period_id.state != 'running'):
                raise AccessError(_('Chỉ Admin kiêm Phụ trách được ghi đè giờ NCKH, và chỉ khi kỳ đang đánh giá.'))
        if 'research_value' in vals and not in_kpi_operation(self.env):
            raise UserError(_('Giờ NCKH được hệ thống tự cập nhật, không sửa tay.'))
        if vals.get('override_reason'):
            vals = dict(vals, override_reason=' '.join(vals['override_reason'].split()))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _check_unlink(self):
        self._check_actor()
        if any(rec.sheet_id.state != 'in_progress' for rec in self):
            raise UserError(_('Không xóa dòng của phiếu đã gửi hoặc đã khóa.'))

    # ------------------------------------------------------------------
    # Giờ NCKH
    # ------------------------------------------------------------------
    @api.model
    def _research_hours(self, employees, years):
        """{(employee_id, year_id): giờ} của công trình đã duyệt, có ghi danh HCMUTE (cùng điều kiện với tổng hợp năm học)."""
        sums = {}
        if employees and years:
            for employee, year, hours in self.env['edu.hr.research.participant'].sudo()._read_group(
                    [('employee_id', 'in', employees.ids), ('year_id', 'in', years.ids),
                     ('record_state', '=', 'approved'), ('record_id.hcmute_affiliated', '=', True)],
                    ['employee_id', 'year_id'], ['counted_hours:sum']):
                sums[(employee.id, year.id)] = hours or 0.0
        return sums

    def _sync_research(self):
        """Đặt `research_value` của các dòng nguồn NCKH (chưa khóa) bằng giờ đã duyệt hiện tại."""
        lines = self.sudo().filtered(lambda line: line.source == 'research_hours' and line.sheet_id.state != 'locked')
        if not lines:
            return
        sheets = lines.sheet_id
        sums = self._research_hours(sheets.employee_id, sheets.year_id)
        with kpi_operation(self.env):
            for line in lines:
                hours = round(sums.get((line.sheet_id.employee_id.id, line.sheet_id.year_id.id), 0.0), 2)
                if abs(line.research_value - hours) > 0.004:
                    line.with_context(tracking_disable=True).write({'research_value': hours})

    def _snapshot_research(self):
        """Khóa kỳ: lưu từng khoản giờ (người tham gia công trình đã duyệt) và đặt giờ cuối cùng cho dòng."""
        Snapshot = self.env['edu.hr.kpi.line.research'].sudo()
        Participant = self.env['edu.hr.research.participant'].sudo()
        for line in self.sudo():
            sheet = line.sheet_id
            parts = Participant.search([
                ('employee_id', '=', sheet.employee_id.id), ('year_id', '=', sheet.year_id.id),
                ('record_state', '=', 'approved'), ('record_id.hcmute_affiliated', '=', True)])
            Snapshot.create([{'line_id': line.id, 'participant_id': part.id, 'hours': part.counted_hours} for part in parts])
            line.write({'research_value': round(sum(parts.mapped('counted_hours')), 2)})


class EduHrKpiLineResearch(models.Model):
    _name = 'edu.hr.kpi.line.research'
    _description = 'Giờ NCKH chụp vào dòng phiếu KPI khi khóa kỳ'
    _order = 'line_id, id'

    line_id = fields.Many2one('edu.hr.kpi.sheet.line', 'Dòng phiếu', required=True, ondelete='cascade', index=True)
    participant_id = fields.Many2one('edu.hr.research.participant', 'Người tham gia công trình', required=True,
                                     ondelete='restrict', index=True)
    record_id = fields.Many2one(related='participant_id.record_id')
    hours = fields.Float('Giờ', digits=(16, 2), readonly=True)

    def check_access(self, operation):
        if not self.env.su and not self.env.user._edu_is_hr_admin():
            raise AccessError(_('Không có quyền truy cập giờ NCKH đã chụp.'))
        return super().check_access(operation)

    @api.model_create_multi
    def create(self, vals_list):
        if not in_kpi_operation(self.env):
            raise UserError(_('Giờ NCKH chỉ được chụp khi khóa kỳ.'))
        return super().create(vals_list)

    def write(self, vals):
        raise UserError(_('Giờ NCKH đã chụp không sửa được.'))
