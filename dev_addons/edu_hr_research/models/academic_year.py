"""Năm học (bảng RD NAM_HOC): mặc định 22/08 đến 15/07 năm sau; có thể khóa."""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.edu_hr.dates import bangkok_today

# Cổng ghi trạng thái: chỉ hai nút Khóa/Mở khóa được đổi `state`. ContextVar gắn với cursor (giống
# `edu_hr.models.transfer`), không dùng context ORM vì context do máy khách gửi lên được.
_YEAR_STATE_WRITE = ContextVar('edu_hr_research_year_state_write', default=None)
LOCKED_FIELDS = frozenset({'name', 'date_start', 'date_end'})


@contextmanager
def _state_write(env):
    token = _YEAR_STATE_WRITE.set(env.cr)
    try:
        yield
    finally:
        _YEAR_STATE_WRITE.reset(token)


def default_year_bounds(today):
    """Năm học chứa `today`: bắt đầu 22/08, kết thúc 15/07 năm sau."""
    start_year = today.year if (today.month, today.day) >= (8, 22) else today.year - 1
    return date(start_year, 8, 22), date(start_year + 1, 7, 15)


class EduHrAcademicYear(models.Model):
    _name = 'edu.hr.academic.year'
    _inherit = ['mail.thread']
    _description = 'Năm học'
    _order = 'date_start desc, id desc'

    name = fields.Char('Năm học', required=True, index=True, tracking=True, help='Ví dụ 2025-2026')
    date_start = fields.Date('Từ ngày', required=True, tracking=True)
    date_end = fields.Date('Đến ngày', required=True, tracking=True)
    state = fields.Selection(
        [('open', 'Đang mở'), ('locked', 'Đã khóa')], 'Trạng thái',
        default='open', required=True, readonly=True, copy=False, tracking=True)
    company_id = fields.Many2one('res.company', 'Công ty', default=lambda self: self.env.company, index=True)

    _name_unique = models.Constraint('UNIQUE(name)', 'Năm học này đã tồn tại.')
    _date_order = models.Constraint('CHECK(date_end > date_start)', 'Ngày kết thúc phải sau ngày bắt đầu.')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        start, end = default_year_bounds(bangkok_today(self.env))
        res.setdefault('date_start', start)
        res.setdefault('date_end', end)
        res.setdefault('name', '%s-%s' % (start.year, end.year))
        return res

    @api.constrains('date_start', 'date_end')
    def _check_no_overlap(self):
        for rec in self:
            if not rec.date_start or not rec.date_end:
                continue
            other = self.sudo().search([
                ('id', '!=', rec.id), ('date_start', '<=', rec.date_end), ('date_end', '>=', rec.date_start),
            ], limit=1)
            if other:
                raise ValidationError(_('Năm học %(this)s chồng thời gian với năm học %(other)s.',
                                        this=rec.name, other=other.name))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name'):
                vals['name'] = ' '.join(vals['name'].split())
            if vals.get('state', 'open') != 'open' and _YEAR_STATE_WRITE.get() is not self.env.cr:
                raise UserError(_('Năm học mới phải ở trạng thái Đang mở; dùng nút Khóa để khóa năm học.'))
        return super().create(vals_list)

    def write(self, vals):
        if 'state' in vals and _YEAR_STATE_WRITE.get() is not self.env.cr:
            raise UserError(_('Không ghi trực tiếp trạng thái năm học; dùng nút Khóa hoặc Mở khóa.'))
        if vals.get('name'):
            vals = dict(vals, name=' '.join(vals['name'].split()))
        if vals.keys() & LOCKED_FIELDS and any(rec.state == 'locked' for rec in self):
            raise UserError(_('Năm học đã khóa: không sửa tên và thời gian. Mở khóa trước nếu cần.'))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _check_unlink_locked(self):
        if any(rec.state == 'locked' for rec in self):
            raise UserError(_('Không xóa được năm học đã khóa.'))

    # ------------------------------------------------------------------
    # Khóa / mở khóa (chỉ Admin kiêm Phụ trách nhân sự)
    # ------------------------------------------------------------------
    @api.model
    def _check_administrator(self):
        if not self.env.user._edu_is_hr_admin():
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự được khóa hoặc mở khóa năm học.'))

    def action_lock(self):
        self._check_administrator()
        for rec in self:
            if rec.state != 'open':
                raise UserError(_('Năm học %s không ở trạng thái Đang mở.', rec.name))
        with _state_write(self.env):
            self.write({'state': 'locked'})
        return True

    def action_unlock(self):
        self._check_administrator()
        for rec in self:
            if rec.state != 'locked':
                raise UserError(_('Năm học %s chưa bị khóa.', rec.name))
        with _state_write(self.env):
            self.write({'state': 'open'})
        return True
