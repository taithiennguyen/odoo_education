# -*- coding: utf-8 -*-
"""A4 – Tỷ lệ bậc nghề nghiệp theo VTVL (Phụ lục II, dự thảo) và báo cáo kiểm tra.

Quyết định của chủ dự án (15/12/2026):
- Tỷ lệ là DỮ LIỆU (bảng `edu.hr.grade.quota`, có nhãn phiên bản, nạp lại bản mới được mà không mất lịch sử); trần theo tổ hợp bậc
  (khoản 4 Mục I) là quy tắc, nằm ở `tools/grade_quota_data.py` (kiểm khi nạp) chứ không hard-code trong hàm nghiệp vụ.
- Cột 2026 là THỰC TRẠNG (`kind='actual'`), 2027-2031 là lộ trình tỷ lệ áp dụng (`kind='plan'`).
- Biên chế (`edu.hr.vtvl.headcount`) là bảng MINH HỌA gắn nhãn "MINH HỌA, KHÔNG PHẢI BIÊN CHẾ ĐƯỢC DUYỆT"; hệ thống KHÔNG lấy số
  người đang có thay cho biên chế.
- Chỉ tiêu = tỷ lệ × biên chế, làm tròn theo tham số `edu_hr.quota_rounding` (mặc định `down` = xuống; CHƯA XÁC NHẬN với trường).
- Vượt chỉ tiêu: BÁO ĐỎ trong báo cáo, KHÔNG chặn. Tham số `edu_hr.quota_block` = 1 mới chặn khi đặt/đổi bậc trên hồ sơ.
- Mỗi người chỉ tính một lần (theo VTVL và bậc trên hồ sơ, kể cả người giữ chức vụ quản lý). Chỉ tiêu thiếu ở một bậc không tự chuyển
  sang bậc khác. VTVL một bậc hoặc "không áp dụng" không có bảng tỷ lệ nên không được kiểm.
"""
import math

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from ..dates import bangkok_today

YEAR_FIRST, YEAR_LAST, PLAN_FIRST = 2026, 2031, 2027
YEARS = [(str(year), str(year) if year > YEAR_FIRST else '2026 (thực trạng)') for year in range(YEAR_FIRST, YEAR_LAST + 1)]
ROUNDING = ('down', 'nearest', 'up')
ILLUSTRATIVE_LABEL = 'MINH HỌA, KHÔNG PHẢI BIÊN CHẾ ĐƯỢC DUYỆT'
COUNTED_STATES = ('active', 'on_leave')
STATUSES = [
    ('actual', 'Thực trạng'), ('ok', 'Đạt'), ('over', 'VƯỢT CHỈ TIÊU'), ('no_headcount', 'Chưa có biên chế'),
    ('ungraded', 'Chưa gán bậc'),
]


def round_cap(value, mode):
    """Chỉ tiêu nguyên từ số lẻ. `down` (mặc định, đề xuất vì là mức tối đa), `nearest`, `up`."""
    if mode == 'up':
        return int(math.ceil(value - 1e-9))
    if mode == 'nearest':
        return int(math.floor(value + 0.5 + 1e-9))
    return int(math.floor(value + 1e-9))


class EduHrGradeQuota(models.Model):
    _name = 'edu.hr.grade.quota'
    _description = 'Tỷ lệ bậc nghề nghiệp theo VTVL và năm'
    _order = 'vtvl_id, year, grade_id desc'

    vtvl_id = fields.Many2one('edu.hr.vtvl', 'VTVL', required=True, index=True, ondelete='restrict')
    grade_id = fields.Many2one('edu.hr.grade', 'Bậc', required=True, ondelete='restrict')
    # Năm và tỷ lệ không cộng được: bỏ tổng khi nhóm (nhóm theo VTVL từng hiện năm "36.513", tỷ lệ "600,0").
    year = fields.Integer('Năm', required=True, index=True, aggregator=None)
    rate = fields.Float('Tỷ lệ (%)', digits=(5, 1), required=True, aggregator=None)
    kind = fields.Selection([('actual', 'Thực trạng (không phải tỷ lệ phê duyệt)'), ('plan', 'Tỷ lệ áp dụng trong năm')],
                            'Loại số liệu', required=True, default='plan')
    version = fields.Char('Phiên bản văn bản', required=True, default='Phụ lục II v9 (dự thảo)',
                          help='Nhãn phiên bản của Phụ lục II (bản dự thảo còn thay đổi). Nạp bản mới thì lưu trữ dòng cũ, không xóa.')
    active = fields.Boolean('Đang sử dụng', default=True)

    _unique_vtvl_grade_year = models.Constraint(
        'unique (vtvl_id, grade_id, year, version)', 'Mỗi VTVL, bậc, năm và phiên bản chỉ có một tỷ lệ.')
    _rate_range = models.Constraint('check (rate >= 0 and rate <= 100)', 'Tỷ lệ phải nằm trong khoảng 0 đến 100%.')

    @api.depends('vtvl_id.code', 'grade_id.level', 'year')
    def _compute_display_name(self):
        # Không có trường `name`: nếu không đặt, tiêu đề hiện "edu.hr.grade.quota,12".
        for rec in self:
            rec.display_name = ' · '.join(filter(None, [
                rec.vtvl_id.code, _('Bậc %s', rec.grade_id.level) if rec.grade_id else '', str(rec.year) if rec.year else '']))

    @api.constrains('vtvl_id', 'grade_id', 'year', 'kind')
    def _check_quota(self):
        for rec in self:
            if rec.grade_id not in rec.vtvl_id.grade_ids:
                raise ValidationError(_('Bậc %(grade)s không thuộc các bậc của VTVL %(code)s.',
                                        grade=rec.grade_id.level, code=rec.vtvl_id.code))
            if not YEAR_FIRST <= rec.year <= YEAR_LAST:
                raise ValidationError(_('Năm %(year)s ngoài lộ trình %(first)s-%(last)s.',
                                        year=rec.year, first=YEAR_FIRST, last=YEAR_LAST))
            if (rec.kind == 'actual') != (rec.year == YEAR_FIRST):
                raise ValidationError(_('Năm 2026 là thực trạng; các năm 2027-2031 là tỷ lệ áp dụng.'))

    @api.model
    def _edu_default_year(self):
        """Năm mặc định của báo cáo: năm hiện tại, nằm trong lộ trình áp dụng 2027-2031 (2026 chỉ là thực trạng)."""
        return min(max(bangkok_today(self.env).year, PLAN_FIRST), YEAR_LAST)

    @api.model
    def _edu_rounding(self):
        mode = (self.env['ir.config_parameter'].sudo().get_param('edu_hr.quota_rounding') or 'down').strip().lower()
        return mode if mode in ROUNDING else 'down'

    @api.model
    def _edu_block_enabled(self):
        return (self.env['ir.config_parameter'].sudo().get_param('edu_hr.quota_block') or '0').strip().lower() in ('1', 'true')

    @api.model
    def _edu_counts(self):
        """{(vtvl_id, grade_id hoặc False): số người đang công tác/tạm nghỉ}; mỗi người một lần (theo hồ sơ hiện tại)."""
        # `vtvl_id`/`grade_id` của hồ sơ là trường liên kết `_inherits` (không lưu trên hr.employee) nên không group_by được.
        counts = {}
        employees = self.env['hr.employee'].sudo().search(
            [('staff_code', '!=', False), ('work_status', 'in', COUNTED_STATES), ('vtvl_id', '!=', False)])
        for employee in employees:
            key = (employee.vtvl_id.id, employee.grade_id.id or False)
            counts[key] = counts.get(key, 0) + 1
        return counts

    @api.model
    def _edu_lines(self, year):
        """Các dòng của báo cáo kiểm tra cho một năm (danh sách dict); dùng chung cho báo cáo và kiểm tra chặn."""
        year = int(year)
        rounding = self._edu_rounding()
        quotas = self.sudo().search([('year', '=', year)])
        heads = {rec.vtvl_id.id: rec for rec in self.env['edu.hr.vtvl.headcount'].sudo().search([('year', '=', year)])}
        counts = self._edu_counts()
        lines = []
        for vtvl in quotas.vtvl_id.sorted(lambda v: (v.sequence, v.code)):
            head = heads.get(vtvl.id)
            for quota in quotas.filtered(lambda q: q.vtvl_id == vtvl).sorted(lambda q: -q.grade_id.level):
                actual = counts.get((vtvl.id, quota.grade_id.id), 0)
                line = {'vtvl_id': vtvl.id, 'grade_id': quota.grade_id.id, 'rate': quota.rate, 'rate_kind': quota.kind,
                        'headcount': head.headcount if head else 0, 'cap': 0, 'actual': actual, 'remaining': 0,
                        'status': 'actual', 'note': quota.version}
                if quota.kind == 'plan':
                    if not head:
                        line['status'] = 'no_headcount'
                    else:
                        line['cap'] = round_cap(quota.rate * head.headcount / 100.0, rounding)
                        line['remaining'] = line['cap'] - actual
                        line['status'] = 'over' if actual > line['cap'] else 'ok'
                        if head.illustrative:
                            line['note'] = '%s · %s' % (head.source_label or ILLUSTRATIVE_LABEL, quota.version)
                lines.append(line)
            missing = counts.get((vtvl.id, False), 0)
            if missing:
                lines.append({'vtvl_id': vtvl.id, 'grade_id': False, 'rate': 0, 'rate_kind': 'plan',
                              'headcount': head.headcount if head else 0, 'cap': 0, 'actual': missing, 'remaining': 0,
                              'status': 'ungraded', 'note': _('Có VTVL nhưng chưa gán bậc: không tính vào bậc nào.')})
        return lines

    @api.model
    def _edu_over_quota(self, vtvl, grade, year=None):
        """Chuỗi cảnh báo nếu số người ở (VTVL, bậc) vượt chỉ tiêu của năm; rỗng nếu đạt hoặc không có căn cứ để kiểm."""
        year = year or self._edu_default_year()
        for line in self._edu_lines(year):
            if line['vtvl_id'] == vtvl.id and line['grade_id'] == grade.id and line['status'] == 'over':
                return _('Bậc %(grade)s của VTVL %(code)s vượt chỉ tiêu năm %(year)s: %(actual)s người, chỉ tiêu %(cap)s '
                         '(tỷ lệ %(rate)s%% của biên chế %(head)s).', grade=grade.level, code=vtvl.code, year=year,
                         actual=line['actual'], cap=line['cap'], rate=line['rate'], head=line['headcount'])
        return ''


class EduHrVtvlHeadcount(models.Model):
    _name = 'edu.hr.vtvl.headcount'
    _description = 'Biên chế theo VTVL và năm'
    _order = 'vtvl_id, year'

    vtvl_id = fields.Many2one('edu.hr.vtvl', 'VTVL', required=True, index=True, ondelete='restrict')
    year = fields.Integer('Năm', required=True, aggregator=None)
    headcount = fields.Integer('Biên chế được phân bổ', required=True, aggregator=None)
    illustrative = fields.Boolean('Số minh họa', default=True,
                                  help='Đúng: số minh họa để chạy thử, không phải biên chế được duyệt. Tắt khi nhập số thật.')
    source_label = fields.Char('Nguồn', default=ILLUSTRATIVE_LABEL)

    _unique_vtvl_year = models.Constraint('unique (vtvl_id, year)', 'Mỗi VTVL chỉ có một số biên chế cho mỗi năm.')
    _headcount_positive = models.Constraint('check (headcount >= 0)', 'Biên chế không được âm.')

    @api.depends('vtvl_id.code', 'year')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = ' · '.join(filter(None, [rec.vtvl_id.code, str(rec.year) if rec.year else '']))

    @api.onchange('illustrative')
    def _onchange_illustrative(self):
        for rec in self:
            rec.source_label = ILLUSTRATIVE_LABEL if rec.illustrative else False


class EduHrGradeReport(models.TransientModel):
    _name = 'edu.hr.grade.report'
    _description = 'Kiểm tra tỷ lệ bậc nghề nghiệp'

    year = fields.Selection(YEARS, 'Năm', required=True, default=lambda self: str(self.env['edu.hr.grade.quota']._edu_default_year()))
    notice = fields.Char('Lưu ý', compute='_compute_notice')
    over_count = fields.Integer('Số dòng vượt chỉ tiêu', compute='_compute_notice')
    line_ids = fields.One2many('edu.hr.grade.report.line', 'report_id', 'Chi tiết')

    def _compute_display_name(self):
        # Màn hình báo cáo mở thẳng một bản ghi tạm: không đặt thì tiêu đề là "edu.hr.grade.report,NewId_0x…".
        for rec in self:
            rec.display_name = _('Kiểm tra tỷ lệ bậc nghề nghiệp')

    @api.depends('year', 'line_ids.status')
    def _compute_notice(self):
        rounding = self.env['edu.hr.grade.quota']._edu_rounding()
        for rec in self:
            rec.over_count = len(rec.line_ids.filtered(lambda l: l.status == 'over'))
            rec.notice = _('Biên chế là số MINH HỌA, không phải biên chế được duyệt. Số người đếm theo VTVL và bậc trên hồ sơ '
                           '(đang công tác, tạm nghỉ). Chỉ tiêu = tỷ lệ × biên chế, làm tròn %(mode)s (chưa xác nhận với '
                           'trường). Vượt chỉ tiêu chỉ báo đỏ, không chặn.', mode={'down': 'xuống', 'up': 'lên', 'nearest': 'gần nhất'}[rounding])

    @api.model
    def default_get(self, fields_list):
        result = super().default_get(fields_list)
        year = result.get('year') or str(self.env['edu.hr.grade.quota']._edu_default_year())
        if 'line_ids' in fields_list:
            result['line_ids'] = [(0, 0, vals) for vals in self.env['edu.hr.grade.quota']._edu_lines(year)]
        return result

    @api.onchange('year')
    def _onchange_year(self):
        if self.year:
            self.line_ids = [(5, 0, 0)] + [(0, 0, vals) for vals in self.env['edu.hr.grade.quota']._edu_lines(self.year)]

    def action_generate(self):
        for rec in self:
            rec.line_ids.unlink()
            rec.write({'line_ids': [(0, 0, vals) for vals in self.env['edu.hr.grade.quota']._edu_lines(rec.year)]})
        return True


class EduHrGradeReportLine(models.TransientModel):
    _name = 'edu.hr.grade.report.line'
    _description = 'Dòng kiểm tra tỷ lệ bậc'
    _order = 'id'

    report_id = fields.Many2one('edu.hr.grade.report', required=True, ondelete='cascade')
    vtvl_id = fields.Many2one('edu.hr.vtvl', 'VTVL')
    grade_id = fields.Many2one('edu.hr.grade', 'Bậc')
    rate = fields.Float('Tỷ lệ (%)', digits=(5, 1))
    rate_kind = fields.Selection([('actual', 'Thực trạng'), ('plan', 'Tỷ lệ áp dụng')], 'Loại số liệu')
    headcount = fields.Integer('Biên chế (minh họa)')
    cap = fields.Integer('Chỉ tiêu tối đa')
    actual = fields.Integer('Số người hiện có')
    remaining = fields.Integer('Chỉ tiêu còn lại')
    status = fields.Selection(STATUSES, 'Trạng thái')
    note = fields.Char('Ghi chú')
