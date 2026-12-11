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
MIN_UNLOCK_REASON = 5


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
    _inherit = ['edu.hr.silent.thread']
    _description = 'Năm học'
    _order = 'date_start desc, id desc'

    name = fields.Char('Năm học', required=True, index=True, tracking=True, help='Ví dụ 2025-2026')
    date_start = fields.Date('Từ ngày', required=True, tracking=True)
    date_end = fields.Date('Đến ngày', required=True, tracking=True)
    state = fields.Selection(
        [('open', 'Đang mở'), ('locked', 'Đã khóa')], 'Trạng thái',
        default='open', required=True, readonly=True, copy=False, tracking=True)
    company_id = fields.Many2one('res.company', 'Công ty', default=lambda self: self.env.company, index=True)
    lock_log_ids = fields.One2many('edu.hr.academic.year.log', 'year_id', 'Lịch sử khóa và mở khóa', readonly=True)
    summary_count = fields.Integer('Số dòng tổng hợp', compute='_compute_summary_count')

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

    def _log_lock(self, action, reason=''):
        logs = self.env['edu.hr.academic.year.log'].sudo()
        logs.create([{'year_id': rec.id, 'action': action, 'reason': reason or False, 'user_id': self.env.uid}
                     for rec in self])

    def action_lock(self):
        self._check_administrator()
        for rec in self:
            if rec.state != 'open':
                raise UserError(_('Năm học %s không ở trạng thái Đang mở.', rec.name))
        with _state_write(self.env):
            self.write({'state': 'locked'})
        self.env['edu.hr.research.summary']._freeze_units(self)
        self._log_lock('lock')
        for rec in self:
            rec.message_post(body=_('%s khóa năm học.', self.env.user.name))
        return True

    def action_unlock(self):
        """Mở khóa luôn đi qua hộp thoại bắt buộc lý do (`_do_unlock`), không mở thẳng."""
        self._check_administrator()
        self.ensure_one()
        if self.state != 'locked':
            raise UserError(_('Năm học %s chưa bị khóa.', self.name))
        return {
            'type': 'ir.actions.act_window', 'name': _('Mở khóa năm học'),
            'res_model': 'edu.hr.academic.year.unlock.wizard', 'view_mode': 'form', 'target': 'new',
            'context': {'default_year_id': self.id},
        }

    def _do_unlock(self, reason):
        self._check_administrator()
        reason = ' '.join((reason or '').split())
        if len(reason) < MIN_UNLOCK_REASON:
            raise ValidationError(_('Cần nhập lý do mở khóa (ít nhất %s ký tự).', MIN_UNLOCK_REASON))
        if len(reason) > 1000:
            raise ValidationError(_('Lý do mở khóa dài tối đa 1000 ký tự.'))
        for rec in self:
            if rec.state != 'locked':
                raise UserError(_('Năm học %s chưa bị khóa.', rec.name))
        with _state_write(self.env):
            self.write({'state': 'open'})
        self.env['edu.hr.research.summary']._unfreeze_units(self)
        self._log_lock('unlock', reason)
        for rec in self:
            rec.message_post(body=_('%(user)s mở khóa năm học. Lý do: %(reason)s', user=self.env.user.name, reason=reason))
        return True

    def _compute_summary_count(self):
        data = dict(self.env['edu.hr.research.summary']._read_group(
            [('year_id', 'in', self.ids)], ['year_id'], ['__count']))
        for rec in self:
            rec.summary_count = data.get(rec, 0)

    def action_generate_summaries(self):
        """Tạo dòng tổng hợp (định mức để Admin nhập) cho mọi giảng viên đang công tác chưa có dòng của năm học này."""
        self._check_administrator()
        self.ensure_one()
        if self.state != 'open':
            raise UserError(_('Năm học đã khóa: không tạo thêm dòng tổng hợp.'))
        created = self.env['edu.hr.research.summary']._generate(self)
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {'title': _('Tổng hợp năm học'), 'type': 'success', 'sticky': False,
                       'message': _('Đã tạo %s dòng tổng hợp mới.', created)},
        }

    def action_open_summaries(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('edu_hr_research.action_research_summary')
        action['domain'] = [('year_id', '=', self.id)]
        action['context'] = {'default_year_id': self.id}
        return action


class EduHrAcademicYearLog(models.Model):
    """Lịch sử khóa và mở khóa năm học: chỉ thêm, không sửa, không xóa."""
    _name = 'edu.hr.academic.year.log'
    _description = 'Lịch sử khóa năm học'
    _order = 'id desc'

    year_id = fields.Many2one('edu.hr.academic.year', 'Năm học', required=True, index=True, ondelete='cascade')
    action = fields.Selection([('lock', 'Khóa'), ('unlock', 'Mở khóa')], 'Thao tác', required=True)
    reason = fields.Text('Lý do')
    user_id = fields.Many2one('res.users', 'Người thực hiện', required=True)
    create_date = fields.Datetime('Thời điểm', readonly=True)

    def write(self, vals):
        raise UserError(_('Lịch sử khóa năm học không sửa được.'))

    def unlink(self):
        raise UserError(_('Lịch sử khóa năm học không xóa được.'))


class EduHrAcademicYearUnlockWizard(models.TransientModel):
    _name = 'edu.hr.academic.year.unlock.wizard'
    _description = 'Mở khóa năm học (bắt buộc lý do)'

    year_id = fields.Many2one('edu.hr.academic.year', 'Năm học', required=True, readonly=True)
    reason = fields.Text('Lý do mở khóa', required=True)

    def action_confirm(self):
        self.ensure_one()
        self.year_id._do_unlock(self.reason)
        return {'type': 'ir.actions.act_window_close'}
