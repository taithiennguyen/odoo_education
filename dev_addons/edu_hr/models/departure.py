from collections import defaultdict, deque
from datetime import datetime, time, timedelta, timezone
import logging
import os
import traceback

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, LockError, UserError, ValidationError

from ..dates import bangkok_today
from .hr_employee import DEPARTURE_STATES
from .status_log import DEPARTURE_STATUS


_logger = logging.getLogger(__name__)
BANGKOK = timezone(timedelta(hours=7))
DECISION_FIELDS = {'employee_id', 'departure_type', 'effective_date', 'reason'}


class EduHrDeparture(models.Model):
    _name = 'edu.hr.departure'
    _inherit = ['edu.hr.attachment.mixin']
    _description = 'Quyết định nghỉ việc và nghỉ hưu'
    _order = 'effective_date desc, id desc'
    _rec_name = 'employee_id'

    employee_id = fields.Many2one(
        'hr.employee', 'Nhân sự', required=True, index=True, ondelete='restrict',
    )
    company_id = fields.Many2one('res.company', related='employee_id.company_id', store=True, index=True)
    departure_type = fields.Selection(DEPARTURE_STATUS, 'Trạng thái sau khi áp dụng', required=True)
    effective_date = fields.Date('Ngày hiệu lực', required=True, default=lambda self: self._today())
    reason = fields.Char('Lý do', required=True)
    state = fields.Selection([
        ('draft', 'Nháp'),
        ('confirmed', 'Chờ hiệu lực'),
        ('applied', 'Đã áp dụng'),
        ('cancelled', 'Đã hủy'),
    ], 'Trạng thái', default='draft', required=True, readonly=True, copy=False, index=True)
    confirmed_by = fields.Many2one('res.users', 'Người xác nhận', readonly=True, copy=False, ondelete='restrict')
    applied_at = fields.Datetime('Thời điểm áp dụng', readonly=True, copy=False)
    revoked_user_id = fields.Many2one('res.users', 'Tài khoản đã khóa', readonly=True, copy=False)
    account_note = fields.Char(
        'Ghi chú tài khoản', readonly=True, copy=False,
        help='Có nội dung khi tài khoản liên kết KHÔNG bị khóa (tài khoản được bảo vệ). '
             'Quyết định vẫn được áp dụng; Phụ trách nhân sự cần xử lý tài khoản thủ công.')
    status_log_id = fields.Many2one('edu.hr.status.log', 'Lịch sử trạng thái', readonly=True, copy=False)
    recorded_by = fields.Many2one(related='status_log_id.user_id', string='Người ghi nhận', readonly=True)

    _one_pending_decision = models.UniqueIndex(
        "(employee_id) WHERE state = 'confirmed'",
        'Nhân sự này đã có một quyết định nghỉ việc hoặc nghỉ hưu đang chờ hiệu lực.',
    )
    _unique_status_log = models.Constraint(
        'unique(status_log_id)', 'Mỗi lần đổi trạng thái chỉ có một dòng trong danh sách nghỉ việc và nghỉ hưu.',
    )

    @api.model
    def _today(self):
        return bangkok_today(self.env)

    @api.model
    def _can_confirm_departure(self):
        user = self.env.user
        return user._edu_is_hr_admin()

    @api.model
    def _check_administrator(self):
        if not self._can_confirm_departure():
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự được quản lý quyết định nghỉ việc và nghỉ hưu.'))

    @api.constrains('reason')
    def _check_reason(self):
        if any(not (decision.reason or '').strip() for decision in self):
            raise ValidationError(_('Cần nhập lý do nghỉ việc hoặc nghỉ hưu.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_administrator()
        if any(vals.keys() - DECISION_FIELDS for vals in vals_list):
            raise AccessError(_('Chỉ được nhập nội dung quyết định ở bước tạo nháp.'))
        decisions = super().create([
            dict(vals, state='draft', confirmed_by=False, applied_at=False, revoked_user_id=False,
                 status_log_id=False, account_note=False)
            for vals in vals_list
        ])
        decisions.employee_id.check_access('read')
        return decisions

    def write(self, vals):
        self._check_administrator()
        self.check_access('write')
        self.lock_for_update()
        # Tệp đính kèm là chứng từ: bổ sung được ở mọi trạng thái; nội dung quyết định chỉ sửa khi còn Nháp.
        content_keys = vals.keys() - {'attachment_ids'}
        if content_keys and (content_keys - DECISION_FIELDS or any(d.state != 'draft' for d in self)):
            raise UserError(_('Chỉ sửa nội dung khi quyết định còn ở trạng thái Nháp.'))
        result = super().write(vals)
        self.employee_id.check_access('read')
        return result

    def _link_status_log(self, status_log):
        self.ensure_one()
        return super().write({'status_log_id': status_log.id})

    @api.model
    def _record_applied_status(self, status_log):
        if not status_log.effective_date or not (status_log.reason or '').strip():
            return
        super().create({
            'employee_id': status_log.employee_id.id,
            'departure_type': status_log.status_to,
            'effective_date': status_log.effective_date,
            'reason': status_log.reason,
            'state': 'applied',
            'confirmed_by': False,
            'applied_at': status_log.create_date,
            'revoked_user_id': False,
            'status_log_id': status_log.id,
        })

    @api.model
    def _backfill_departure_status_logs(self):
        """Expose existing status transitions without applying them again."""
        def key(employee, status, effective, reason, actor):
            return employee.id, status, effective, (reason or '').strip(), actor.id

        decisions = self.with_context({}).sudo().search([('state', '=', 'applied')], order='applied_at, id')
        linked = set(decisions.status_log_id.ids)
        existing = defaultdict(deque)
        for decision in decisions.filtered(lambda item: not item.status_log_id):
            existing[key(
                decision.employee_id, decision.departure_type, decision.effective_date,
                decision.reason, decision.confirmed_by,
            )].append(decision)

        logs = self.env['edu.hr.status.log'].sudo().with_context({}).search([
            ('status_to', 'in', sorted(DEPARTURE_STATES)),
            ('employee_id.staff_code', '!=', False),
            ('effective_date', '!=', False),
        ], order='id')
        for log in logs:
            if log.id in linked:
                continue
            matches = existing[key(log.employee_id, log.status_to, log.effective_date, log.reason, log.user_id)]
            if matches:
                matches.popleft()._link_status_log(log)
            else:
                self.with_context({}).sudo()._record_applied_status(log)

    def _check_target(self):
        self.ensure_one()
        employee = self.employee_id.sudo()
        employee.lock_for_update(allow_referencing=True)
        employee.resource_id.lock_for_update(allow_referencing=True)
        if not employee.staff_code or employee.work_status in DEPARTURE_STATES:
            raise UserError(_('Quyết định yêu cầu hồ sơ nhân sự có mã và đang công tác hoặc tạm nghỉ.'))
        user = employee.user_id
        user.lock_for_update()
        if user and (user._is_system() or user._is_admin()):
            raise UserError(_('Tài khoản quản trị được bảo vệ. Hãy kiểm tra liên kết tài khoản trên hồ sơ.'))
        if user and self.env['hr.employee'].sudo().with_context({}).search_count([
            ('user_id', '=', user.id), ('id', '!=', employee.id), ('active', '=', True),
        ], limit=1):
            raise UserError(_('Tài khoản còn liên kết với một hồ sơ nhân sự đang hoạt động khác.'))
        return employee, user

    def action_confirm(self):
        self.ensure_one()
        self._check_administrator()
        self.check_access('write')
        self.lock_for_update()
        if self.state != 'draft':
            raise UserError(_('Chỉ xác nhận được quyết định ở trạng thái Nháp.'))
        self.employee_id.check_access('write')
        self._check_target()
        if self.search_count([
            ('employee_id', '=', self.employee_id.id), ('state', '=', 'confirmed'),
        ], limit=1):
            raise UserError(_('Nhân sự này đã có quyết định đang chờ hiệu lực.'))
        super().write({'state': 'confirmed', 'confirmed_by': self.env.uid})
        today = self._today()
        if self.effective_date <= today:
            self._apply_due(today)
        else:
            midnight = datetime.combine(self.effective_date, time.min, BANGKOK)
            self.env.ref('edu_hr.ir_cron_edu_hr_apply_departures').sudo()._trigger(
                at=midnight.astimezone(timezone.utc).replace(tzinfo=None),
            )
        return True

    def action_cancel(self):
        self.ensure_one()
        self._check_administrator()
        self.check_access('write')
        self.lock_for_update()
        if self.state not in ('draft', 'confirmed'):
            raise UserError(_('Chỉ hủy được quyết định chưa áp dụng.'))
        return super().write({'state': 'cancelled'})

    def action_apply(self):
        self.ensure_one()
        self._check_administrator()
        self.check_access('write')
        self.lock_for_update()
        if not self._apply_due(self._today()):
            raise UserError(_('Chỉ áp dụng được quyết định đã xác nhận và đã tới ngày hiệu lực.'))
        return True

    def _apply_due(self, today):
        self.ensure_one()
        if self.state != 'confirmed' or self.effective_date > today:
            return False
        employee, user = self._check_target()
        employee.with_user(self.confirmed_by).sudo().with_context(
            {}, edu_hr_source='departure', tz='Asia/Bangkok',
        )._edu_write_departure(self, {
            'work_status': self.departure_type,
            'work_status_date': self.effective_date,
            'work_status_reason': self.reason.strip(),
        })
        # Tài khoản chuyển sang Disable (vô hiệu vĩnh viễn). Tài khoản được bảo vệ (quản trị, người đang
        # thao tác, Phụ trách nhân sự cuối cùng) KHÔNG bị khóa: quyết định vẫn áp dụng, ghi rõ lý do và báo.
        was_active = user.active
        note = False
        if user:
            blocked = user.with_user(self.confirmed_by).sudo()._edu_set_account_state(
                'disable', _('Nghỉ việc/nghỉ hưu theo quyết định'), strict=False)
            if blocked:
                note = _(
                    'Không khóa tài khoản: %s Quyết định nghỉ việc vẫn được áp dụng; '
                    'Phụ trách nhân sự cần xử lý tài khoản thủ công.', blocked[user.id])
                self._report_skipped_account_lock(employee, note)
        revoked = user.filtered(lambda account: was_active and not account.active)
        self._archive_scope_grants(employee)
        super().write({
            'state': 'applied', 'applied_at': fields.Datetime.now(), 'revoked_user_id': revoked.id,
            'account_note': note,
        })
        return True

    def _archive_scope_grants(self, employee):
        """Đợt I4: lưu trữ mọi dòng quyền theo phạm vi của tài khoản. Chạy SAU bước khóa tài khoản, trong savepoint riêng:
        lỗi ở đây chỉ để lại log (không ghi nội dung ngoại lệ) và không làm hỏng việc khóa hay quyết định."""
        self.ensure_one()
        try:
            with self.env.cr.savepoint():
                self.env['edu.hr.scope.auto']._archive_for_departure(employee, self)
        except Exception as exc:  # noqa: BLE001
            _logger.error('Departure decision %s: không lưu trữ được quyền theo phạm vi (%s)', self.id, type(exc).__name__)

    def _report_skipped_account_lock(self, employee, note):
        """Báo cho Phụ trách: nhật ký hồ sơ, ghi chú trên hồ sơ (chatter, không gửi email) và log máy chủ."""
        self.ensure_one()
        _logger.warning('Departure decision %s applied without locking account of employee %s: %s',
                        self.id, employee.id, note)
        self.env['edu.hr.audit.log'].sudo().create({
            'employee_id': employee.id, 'employee_name': employee.name, 'staff_code': employee.staff_code,
            'action': 'write', 'source': 'departure', 'user_id': self.env.user.id,
            'field_name': 'user.edu_hr_account_state', 'field_label': _('Trạng thái tài khoản'),
            'old_value': '', 'new_value': note, 'effective_date': self.effective_date,
        })
        employee.sudo().message_post(
            body=note, subtype_xmlid='mail.mt_note', message_type='comment',
        )

    @api.model
    def _cron_apply_due_departures(self):
        """Áp dụng các quyết định nghỉ việc/hưu đã đến hạn; một quyết định lỗi không chặn các quyết định khác.

        Mỗi quyết định chạy trong savepoint riêng và bắt MỌI ngoại lệ (không chỉ UserError): quyết định lỗi giữ
        "Chờ hiệu lực", thay đổi dở dang của nó bị hoàn lại, các quyết định sau vẫn được xử lý.
        Chống lặp vô hạn: lỗi được ghi vào nhật ký hồ sơ kèm dấu `departure.apply_error:<mã>:<ngày Bangkok>`;
        cùng ngày cron bỏ qua quyết định đã có dấu (không thử lại, không ghi thêm), sang ngày sau thử lại một lần.
        Nút "Áp dụng" thủ công không xét dấu nên luôn thử ngay, và hủy quyết định thì không còn trong danh sách.
        """
        today = self._today()
        due = self.sudo().search([
            ('state', '=', 'confirmed'), ('effective_date', '<=', today),
        ], order='effective_date, id')
        markers = {decision.id: self._apply_error_marker(decision.id, today) for decision in due}
        failed_today = set(self.env['edu.hr.audit.log'].sudo().search([
            ('field_name', 'in', list(markers.values()))]).mapped('field_name'))
        applied = 0
        for decision in due:
            if markers[decision.id] in failed_today:
                continue
            try:
                with self.env.cr.savepoint():
                    decision.lock_for_update()
                    applied += decision._apply_due(today)
            except LockError:
                continue
            except Exception as error:  # noqa: BLE001 - cố ý: không để một quyết định chặn cả cron
                self._report_apply_failure(decision, error, markers[decision.id])
        return applied

    @api.model
    def _apply_error_marker(self, decision_id, day):
        return 'departure.apply_error:%s:%s' % (decision_id, day)

    def _report_apply_failure(self, decision, error, marker):
        """Ghi lỗi cho Admin (nhật ký hồ sơ, không thêm trường) và log máy chủ không chứa dữ liệu cá nhân.

        Log máy chủ chỉ có mã quyết định, tên lớp ngoại lệ và các dòng gọi hàm; không ghi nội dung ngoại lệ vì lỗi
        cơ sở dữ liệu có thể kèm giá trị (ví dụ mã nhân sự), và không dùng `_logger.exception` vì nó in cả nội dung đó.
        Nhật ký hồ sơ chỉ chép lại thông báo khi đó là thông báo nghiệp vụ (UserError) do hệ thống tự viết.
        """
        error_class = type(error).__name__
        frames = ' <- '.join('%s:%s %s' % (os.path.basename(frame.filename), frame.lineno, frame.name)
                             for frame in reversed(traceback.extract_tb(error.__traceback__)))
        _logger.error('Departure decision id=%s could not be applied (%s); frames: %s',
                      decision.id, error_class, frames)
        if isinstance(error, UserError):
            cause = '%s: %s' % (error_class, error)
        else:
            cause = _('%s (xem log máy chủ, tìm "Departure decision id=%s")', error_class, decision.id)
        note = _('Hệ thống chưa áp dụng được quyết định nghỉ việc/hưu #%(id)s lúc đến hạn: %(cause)s. '
                 'Quyết định vẫn ở trạng thái Chờ hiệu lực; hệ thống thử lại vào ngày kế tiếp, '
                 'hoặc bấm "Áp dụng" để thử ngay, hoặc hủy quyết định.', id=decision.id, cause=cause)
        employee = decision.employee_id.sudo()
        try:
            with self.env.cr.savepoint():
                self.env['edu.hr.audit.log'].sudo().create({
                    'employee_id': employee.id, 'employee_name': employee.name, 'staff_code': employee.staff_code,
                    'action': 'write', 'source': 'departure', 'user_id': self.env.user.id,
                    'field_name': marker, 'field_label': _('Lỗi áp dụng quyết định nghỉ việc'),
                    'old_value': '', 'new_value': note, 'effective_date': decision.effective_date,
                })
        except Exception as log_error:  # noqa: BLE001 - ghi nhật ký lỗi cũng không được làm hỏng cron
            _logger.error('Departure decision id=%s: could not write the failure marker (%s)',
                          decision.id, type(log_error).__name__)
