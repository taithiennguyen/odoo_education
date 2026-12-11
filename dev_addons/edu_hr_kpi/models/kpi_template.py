"""Bộ tiêu chí KPI (bảng RD BO_TIEU_CHI): mỗi nhóm (Giảng viên, Chuyên viên) một bộ đang ban hành.

Vòng đời: Nháp → Đã ban hành → Ngừng dùng. Ban hành khi tổng trọng số các tiêu chí bằng 100 và chưa có bộ nào khác của
cùng nhóm đang ban hành. Bộ đã ban hành không sửa tiêu chí và thang; muốn đổi thì sao chép thành bộ mới.
Chỉ Admin kiêm Phụ trách nhân sự được ban hành và ngừng dùng; không có bộ tiêu chí minh họa (quyết định Q6).
"""
from contextlib import contextmanager
from contextvars import ContextVar

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import float_compare

STAFF_GROUPS = [('lecturer', 'Giảng viên'), ('staff', 'Chuyên viên')]
TEMPLATE_STATES = [('draft', 'Nháp'), ('published', 'Đã ban hành'), ('retired', 'Ngừng dùng')]
FROZEN_FIELDS = frozenset({'name', 'staff_group'})
TOTAL_WEIGHT = 100.0

# Cổng ghi trạng thái: chỉ các nút Ban hành/Ngừng dùng đổi `state` (ContextVar gắn với cursor, không dùng context ORM).
_STATE_WRITE = ContextVar('edu_hr_kpi_template_state_write', default=None)


@contextmanager
def _state_write(env):
    token = _STATE_WRITE.set(env.cr)
    try:
        yield
    finally:
        _STATE_WRITE.reset(token)


class EduHrKpiTemplate(models.Model):
    _name = 'edu.hr.kpi.template'
    _inherit = ['edu.hr.kpi.silent.thread']
    _description = 'Bộ tiêu chí KPI'
    _order = 'staff_group, name, id'

    name = fields.Char('Tên bộ tiêu chí', required=True, index=True, tracking=True)
    staff_group = fields.Selection(STAFF_GROUPS, 'Nhóm áp dụng', required=True, tracking=True)
    state = fields.Selection(TEMPLATE_STATES, 'Trạng thái', default='draft', required=True, readonly=True, copy=False,
                             tracking=True, index=True)
    note = fields.Text('Ghi chú')
    criterion_ids = fields.One2many('edu.hr.kpi.criterion', 'template_id', 'Tiêu chí', copy=True)
    band_ids = fields.One2many('edu.hr.kpi.rating', 'template_id', 'Thang xếp loại', copy=True)
    total_weight = fields.Float('Tổng trọng số', compute='_compute_total_weight', digits=(16, 2))
    criterion_count = fields.Integer('Số tiêu chí', compute='_compute_total_weight')
    published_by = fields.Many2one('res.users', 'Người ban hành', readonly=True, copy=False)
    published_at = fields.Datetime('Ngày ban hành', readonly=True, copy=False)
    company_id = fields.Many2one('res.company', 'Công ty', default=lambda self: self.env.company, index=True)

    _name_unique = models.Constraint('UNIQUE(name)', 'Tên bộ tiêu chí đã tồn tại.')

    @api.depends('criterion_ids.weight')
    def _compute_total_weight(self):
        for rec in self:
            rec.total_weight = sum(rec.criterion_ids.mapped('weight'))
            rec.criterion_count = len(rec.criterion_ids)

    # ------------------------------------------------------------------
    # Bảo vệ
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name'):
                vals['name'] = ' '.join(vals['name'].split())
            if vals.get('state', 'draft') != 'draft' and _STATE_WRITE.get() is not self.env.cr:
                raise UserError(_('Bộ tiêu chí mới phải ở trạng thái Nháp; dùng nút Ban hành.'))
        return super().create(vals_list)

    def write(self, vals):
        if 'state' in vals and _STATE_WRITE.get() is not self.env.cr:
            raise UserError(_('Không ghi trực tiếp trạng thái bộ tiêu chí; dùng nút Ban hành hoặc Ngừng dùng.'))
        if vals.get('name'):
            vals = dict(vals, name=' '.join(vals['name'].split()))
        if vals.keys() & FROZEN_FIELDS and any(rec.state != 'draft' for rec in self):
            raise UserError(_('Bộ tiêu chí đã ban hành: không đổi tên và nhóm áp dụng. Sao chép thành bộ mới để chỉnh.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _check_unlink_draft(self):
        if any(rec.state != 'draft' for rec in self):
            raise UserError(_('Chỉ xóa được bộ tiêu chí ở trạng thái Nháp; bộ đã ban hành chỉ được ngừng dùng.'))

    def copy_data(self, default=None):
        default = dict(default or {})
        default.setdefault('name', _('%s (bản sao)', self.name))
        return super().copy_data(default)

    # ------------------------------------------------------------------
    # Ban hành, ngừng dùng (chỉ Admin kiêm Phụ trách nhân sự)
    # ------------------------------------------------------------------
    @api.model
    def _check_administrator(self):
        if not self.env.user._edu_is_hr_admin():
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự được ban hành hoặc ngừng dùng bộ tiêu chí.'))

    def _publish_problems(self):
        self.ensure_one()
        problems = []
        if self.state != 'draft':
            problems.append(_('Bộ "%s" không ở trạng thái Nháp.', self.name))
            return problems
        if not self.criterion_ids:
            problems.append(_('Bộ "%s" chưa có tiêu chí nào.', self.name))
        elif float_compare(self.total_weight, TOTAL_WEIGHT, precision_digits=2) != 0:
            problems.append(_('Tổng trọng số của bộ "%(name)s" là %(total)s, phải bằng 100.',
                              name=self.name, total=round(self.total_weight, 2)))
        other = self.sudo().search([
            ('id', '!=', self.id), ('staff_group', '=', self.staff_group), ('state', '=', 'published'),
            ('company_id', 'in', [False, self.company_id.id])], limit=1)
        if other:
            problems.append(_('Nhóm %(group)s đã có bộ "%(other)s" đang ban hành; cho bộ đó ngừng dùng trước.',
                              group=dict(STAFF_GROUPS)[self.staff_group], other=other.name))
        return problems

    def action_publish(self):
        self._check_administrator()
        for rec in self:
            problems = rec._publish_problems()
            if problems:
                raise UserError('\n'.join(problems))
        with _state_write(self.env):
            self.write({'state': 'published', 'published_by': self.env.uid, 'published_at': fields.Datetime.now()})
        return True

    def action_retire(self):
        self._check_administrator()
        for rec in self:
            if rec.state != 'published':
                raise UserError(_('Chỉ ngừng dùng được bộ đang ban hành ("%s").', rec.name))
        with _state_write(self.env):
            self.write({'state': 'retired'})
        return True

    def _check_editable(self):
        """Dùng cho tiêu chí và thang: chỉ sửa khi bộ còn Nháp."""
        for template in self:
            if template.state != 'draft':
                raise UserError(_('Bộ tiêu chí "%s" đã ban hành: không sửa tiêu chí và thang xếp loại. '
                                  'Sao chép thành bộ mới để chỉnh.', template.name))

    @api.constrains('name')
    def _check_name_not_blank(self):
        for rec in self:
            if not (rec.name or '').strip():
                raise ValidationError(_('Cần nhập tên bộ tiêu chí.'))
