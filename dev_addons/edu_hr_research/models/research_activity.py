"""Loại hoạt động NCKH (bảng RD LOAI_HOAT_DONG_NCKH): giờ chuẩn, đơn vị tính, cách chia giờ."""
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

SPLIT_METHODS = [
    ('main_shared', 'Chính + chung'),
    ('equal', 'Chia đều'),
    ('each_full', 'Mỗi người đủ giờ'),
    ('manual', 'Nhập tay (người duyệt nhập giờ)'),
]
UNITS = [('work', 'Công trình'), ('credit', 'Tín chỉ'), ('time', 'Lần'), ('project', 'Dự án')]
MAIN_LABELS = [('TGC', 'TGC (tác giả chính)'), ('CN', 'CN (chủ nhiệm)'), ('CB', 'CB (chủ biên)')]
MEMBER_LABELS = [('DTG', 'ĐTG (đồng tác giả)'), ('TV', 'TV (thành viên)')]


class EduHrResearchActivity(models.Model):
    _name = 'edu.hr.research.activity'
    _description = 'Loại hoạt động NCKH'
    _order = 'group_id, id'

    group_id = fields.Many2one(
        'edu.hr.research.group', 'Nhóm hoạt động', required=True, index=True, ondelete='restrict')
    name = fields.Char('Tên loại hoạt động', required=True, index=True)
    standard_hours = fields.Float('Giờ chuẩn (H)', help='Để trống với loại "Nhập tay".')
    unit = fields.Selection(UNITS, 'Đơn vị tính', required=True, default='work')
    split_method = fields.Selection(SPLIT_METHODS, 'Cách chia giờ', required=True, default='each_full')
    main_ratio = fields.Float('Tỷ lệ phần vai chính (p)', digits=(5, 4), help='Từ 0 đến 1; chỉ dùng cho "Chính + chung".')
    main_label = fields.Selection(MAIN_LABELS, 'Nhãn vai chính')
    member_label = fields.Selection(MEMBER_LABELS, 'Nhãn thành viên')
    counts_for_regime2 = fields.Boolean(
        'Tính điều kiện CĐLV 2', help='Giờ vai chính ở loại này được xét khi kiểm tra điều kiện chế độ làm việc 2.')
    year_from_id = fields.Many2one(
        'edu.hr.academic.year', 'Hiệu lực từ năm học', ondelete='restrict',
        help='Để trống = có hiệu lực từ mọi năm học.')
    year_to_id = fields.Many2one(
        'edu.hr.academic.year', 'Hiệu lực đến năm học', ondelete='restrict',
        help='Để trống = còn hiệu lực.')
    active = fields.Boolean('Đang dùng', default=True)
    note = fields.Text('Ghi chú nội bộ')
    company_id = fields.Many2one('res.company', 'Công ty', default=lambda self: self.env.company)
    is_configured = fields.Boolean('Đủ cấu hình', compute='_compute_is_configured', search='_search_is_configured')

    _standard_hours_positive = models.Constraint(
        'CHECK(standard_hours IS NULL OR standard_hours >= 0)', 'Giờ chuẩn không được âm.')
    _main_ratio_range = models.Constraint(
        'CHECK(main_ratio IS NULL OR (main_ratio >= 0 AND main_ratio <= 1))',
        'Tỷ lệ phần vai chính phải từ 0 đến 1.')

    @api.depends('split_method', 'standard_hours', 'main_label')
    def _compute_is_configured(self):
        for rec in self:
            if rec.split_method == 'manual':
                rec.is_configured = True
            else:
                rec.is_configured = rec.standard_hours > 0 and (
                    rec.split_method != 'main_shared' or bool(rec.main_label))

    def _search_is_configured(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            raise UserError(_('Chỉ tìm theo "Đủ cấu hình" bằng Có hoặc Không.'))
        configured = [
            '|', ('split_method', '=', 'manual'),
            '&', ('standard_hours', '>', 0),
            '|', ('split_method', '!=', 'main_shared'), ('main_label', '!=', False),
        ]
        wants_configured = (operator == '=') == value
        return configured if wants_configured else ['!'] + configured

    @api.constrains('split_method', 'main_label')
    def _check_main_shared_label(self):
        for rec in self:
            if rec.split_method == 'main_shared' and not rec.main_label:
                raise ValidationError(_(
                    'Loại "%s" chia theo "Chính + chung" nên phải chọn nhãn vai chính (TGC, CN hoặc CB).', rec.name))

    @api.constrains('year_from_id', 'year_to_id')
    def _check_years(self):
        for rec in self:
            if rec.year_from_id and rec.year_to_id and rec.year_from_id.date_start > rec.year_to_id.date_start:
                raise ValidationError(_('Năm học bắt đầu hiệu lực không được sau năm học kết thúc hiệu lực.'))
