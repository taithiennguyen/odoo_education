# -*- coding: utf-8 -*-
"""Kiêm nhiệm: công tác chính nằm ở hr.version, kiêm nhiệm lưu riêng ở đây.

Đợt E: trạng thái lưu thật (Chờ hiệu lực / Đang kiêm nhiệm / Đã kết thúc) do cron và hàm
`_edu_sync_state` cập nhật theo ngày Bangkok; mọi kiêm nhiệm là kiêm nhiệm chuyên viên của giảng viên (RD).
Quyết định Q2: khi bắt đầu hiệu lực, nếu nhân sự chưa là chuyên viên thì bật cờ `is_staff` (và thêm đúng
nhóm Chuyên viên cho tài khoản chưa có, trừ tài khoản được bảo vệ); khi kết thúc chỉ thu hồi đúng phần
kiêm nhiệm này đã cấp và chỉ khi không còn kiêm nhiệm nào khác đang chạy. Kiêm nhiệm cũ không có dấu cấp
nên không bao giờ bị tự thu hồi.
"""
import logging

from odoo import Command, _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from ..dates import bangkok_today
from .hr_employee import DEPARTURE_STATES, EDU_HR_MANAGER
from .process import in_system_operation, system_operation

_logger = logging.getLogger(__name__)

STAFF_GROUP = 'edu_hr.group_edu_hr_staff'
SERVER_FIELDS = ('state', 'staff_role_granted', 'staff_group_granted', 'legacy_post')


class EduHrConcurrentPost(models.Model):
    _name = 'edu.hr.concurrent.post'
    _inherit = ['edu.hr.decision.mixin', 'edu.hr.attachment.mixin']
    _description = 'Kiêm nhiệm'
    _order = 'date_from desc, id desc'

    employee_id = fields.Many2one(
        'hr.employee', 'Nhân sự', required=True, index=True, ondelete='cascade')
    staff_code = fields.Char('Mã nhân sự', related='employee_id.staff_code', store=True)
    department_id = fields.Many2one('hr.department', 'Đơn vị kiêm nhiệm', required=True)
    job_id = fields.Many2one('hr.job', 'Chức danh kiêm nhiệm')
    position_id = fields.Many2one('edu.hr.position', 'Chức vụ kiêm nhiệm', index=True)
    position_title = fields.Char(
        'Chức vụ kiêm nhiệm (chữ, cũ)', help='Trường chữ cũ; đồng bộ theo danh mục Chức vụ.')
    date_from = fields.Date('Từ ngày', required=True, default=lambda self: bangkok_today(self.env))
    date_to = fields.Date('Đến ngày')
    ended_by_scope = fields.Boolean('Đã kết thúc tại đơn vị', readonly=True, copy=False)
    decision_date = fields.Date('Ngày quyết định')
    note = fields.Text('Ghi chú')
    state = fields.Selection(
        [('pending', 'Chờ hiệu lực'), ('running', 'Đang kiêm nhiệm'), ('ended', 'Đã kết thúc')],
        'Trạng thái', readonly=True, copy=False, index=True,
        help='Do hệ thống cập nhật theo ngày (giờ Bangkok): chờ hiệu lực tới ngày bắt đầu, đang kiêm nhiệm '
             'đến hết ngày kết thúc, sau đó đã kết thúc.')
    staff_role_granted = fields.Boolean(
        'Kiêm nhiệm đã bật loại Chuyên viên', readonly=True, copy=False,
        help='Có khi chính kiêm nhiệm này đã bật cờ Chuyên viên trên hồ sơ. Chỉ khi đó mới được thu hồi lúc kết thúc.')
    staff_group_granted = fields.Boolean(
        'Kiêm nhiệm đã thêm nhóm Chuyên viên', readonly=True, copy=False,
        help='Có khi chính kiêm nhiệm này đã thêm nhóm Chuyên viên cho tài khoản. Chỉ khi đó mới được gỡ lúc kết thúc.')

    legacy_post = fields.Boolean(
        'Kiêm nhiệm có từ trước Đợt E', readonly=True, copy=False,
        help='Migration 2.12.0 đặt cho mọi kiêm nhiệm có sẵn. Kiêm nhiệm cũ không có dấu cấp, không nhận dấu cấp '
             'chuyển giao và không giữ vai trò chuyên viên "còn sống" cho kiêm nhiệm mới: vai trò do kiêm nhiệm '
             'mới bật được thu hồi khi chính nó (hoặc kiêm nhiệm mới cuối cùng) kết thúc.')

    # ------------------------------------------------------------------
    # Ghi dữ liệu: trường do máy chủ quản lý không nhận từ người dùng
    # ------------------------------------------------------------------
    @api.model
    def _edu_user_vals(self, vals):
        if not in_system_operation(self.env):
            for key in SERVER_FIELDS:
                vals.pop(key, None)
        return vals

    @api.depends('employee_id.name', 'department_id.name')
    def _compute_display_name(self):
        """Tên hiển thị "Tên nhân sự – Đơn vị kiêm nhiệm" (tiêu đề form, breadcrumb, danh sách), thay cho
        `edu.hr.concurrent.post,<id>`. Chỉ là cách hiển thị: không thêm cột, không đổi dữ liệu."""
        for rec in self:
            rec.display_name = ' – '.join(
                part for part in (rec.employee_id.name, rec.department_id.name) if part)

    @api.model
    def _edu_new_post_vals(self, vals):
        """Kiêm nhiệm tạo từ Đợt E trở đi luôn có cờ legacy_post = False (kiêm nhiệm cũ do migration đặt True)."""
        vals.setdefault('legacy_post', False)
        return vals

    def _edu_require_position(self):
        if in_system_operation(self.env):
            return
        for rec in self:
            if not rec.position_id:
                raise ValidationError(_(
                    'Kiêm nhiệm của nhân sự %s: bắt buộc chọn chức vụ trong danh mục.',
                    rec.staff_code or rec.employee_id.name or ''))

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [self._edu_new_post_vals(self._edu_user_vals(dict(vals))) for vals in vals_list]
        for vals in vals_list:
            self.env['edu.hr.position']._edu_sync_title(vals)
        posts = super().create(vals_list)
        posts._edu_require_position()
        posts._edu_sync_state()
        return posts

    def write(self, vals):
        vals = self.env['edu.hr.position']._edu_sync_title(self._edu_user_vals(dict(vals)))
        result = super().write(vals)
        self._edu_require_position()
        if vals.keys() & {'date_from', 'date_to', 'ended_by_scope'}:
            self._edu_sync_state()
        return result

    def unlink(self):
        with system_operation(self.env):
            self.filtered(lambda post: post.state == 'running')._edu_release()
        return super().unlink()

    def _edu_server_write(self, vals):
        """Ghi trường do máy chủ quản lý (trạng thái, dấu cấp) mà không bị lọc/kiểm tra như thao tác người dùng."""
        with system_operation(self.env):
            return self.sudo().write(vals)

    # ------------------------------------------------------------------
    # Ràng buộc
    # ------------------------------------------------------------------
    @api.constrains('date_from', 'date_to', 'ended_by_scope')
    def _check_dates(self):
        for rec in self:
            if rec.ended_by_scope and not rec.date_to:
                raise ValidationError(_('Kiêm nhiệm đã kết thúc phải có ngày kết thúc.'))
            if rec.date_to and rec.date_from and rec.date_to < rec.date_from:
                raise ValidationError(_(
                    'Kiêm nhiệm: ngày kết thúc phải sau ngày bắt đầu (nhân sự %s).', rec.staff_code or ''))

    @api.constrains('employee_id')
    def _check_lecturer(self):
        """RD: giảng viên được kiêm nhiệm chuyên viên; chuyên viên không được kiêm nhiệm giảng viên.

        Chỉ kiểm khi tạo/đổi nhân sự của dòng: dòng cũ của hồ sơ khác loại không bị quét lại.
        """
        if in_system_operation(self.env):
            return
        for rec in self:
            if not rec.employee_id.sudo().is_lecturer:
                raise ValidationError(_(
                    'Nhân sự %s không phải giảng viên: chỉ giảng viên mới được kiêm nhiệm chuyên viên.',
                    rec.staff_code or rec.employee_id.name or ''))

    @api.constrains('employee_id')
    def _check_employee_working(self):
        """Không tạo (hoặc chuyển) kiêm nhiệm cho nhân sự đã nghỉ việc/nghỉ hưu hoặc hồ sơ đã lưu trữ – giống dòng Kiêm nhiệm
        của Excel (Đợt 2.21). Chỉ kiểm khi tạo/đổi nhân sự của dòng: kiêm nhiệm có từ trước khi nghỉ việc vẫn sửa được."""
        if in_system_operation(self.env):
            return
        for rec in self:
            emp = rec.employee_id.sudo()
            if not emp.active or emp.work_status in DEPARTURE_STATES:
                raise ValidationError(_(
                    'Nhân sự %s đã nghỉ việc/nghỉ hưu hoặc hồ sơ đã lưu trữ: không tạo kiêm nhiệm mới.',
                    rec.staff_code or emp.name or ''))

    @api.constrains('position_id')
    def _check_position_not_management(self):
        """Đợt 2.21 (P4b): kiêm nhiệm là kiêm nhiệm CHUYÊN VIÊN, chỉ nhận chức vụ không quản lý (ví dụ "Chuyên viên"). Chức vụ
        quản lý (có mã QL hoặc gợi ý quyền khác "Khác") chỉ ghi nhận qua vai: Ma trận phân quyền, điều chuyển "Lên chức vụ" hoặc
        dòng Vai của Excel, nên không nhập ở đây (giống dòng Kiêm nhiệm của Excel, K04). Chỉ kiểm khi tạo hoặc đổi chức vụ của
        dòng; kiêm nhiệm có từ trước (ghi bằng thao tác hệ thống/migration) không bị quét lại."""
        if in_system_operation(self.env):
            return
        for rec in self:
            position = rec.position_id
            if position and position._edu_is_management():
                raise ValidationError(_(
                    'Kiêm nhiệm của nhân sự %(code)s: "%(position)s" là chức vụ quản lý. Kiêm nhiệm chỉ nhận chức vụ không '
                    'quản lý (ví dụ "Chuyên viên"); chức vụ quản lý được cấp ở Ma trận phân quyền (menu Vai trò) hoặc bằng '
                    'quyết định "Lên chức vụ".',
                    code=rec.staff_code or rec.employee_id.name or '', position=position.name))

    @api.constrains('employee_id', 'department_id', 'date_from', 'date_to')
    def _check_no_overlap(self):
        """Không được trùng đơn vị chính và không chồng lấn cùng đơn vị."""
        for rec in self:
            emp = rec.employee_id.sudo()
            if rec.department_id == emp.department_id:
                # Cho phép bộ môn trùng khoa, nhưng không trùng đúng đơn vị công tác chính.
                raise ValidationError(_(
                    'Nhân sự %(code)s: đơn vị kiêm nhiệm trùng đơn vị công tác chính (%(unit)s).',
                    code=rec.staff_code, unit=rec.department_id.display_name))
            # Hai khoảng [từ, đến] giao nhau khi bên này bắt đầu trước hoặc đúng lúc bên kia
            # kết thúc VÀ bên này kết thúc sau hoặc đúng lúc bên kia bắt đầu (ngày cuối tính cả
            # ngày). "Chưa có ngày đến" nghĩa là mở không giới hạn, nên chỉ thay vế so sánh ngày
            # tương ứng, không loại cả bản ghi ra khỏi phép so.
            domain = [
                ('id', '!=', rec.id),
                ('employee_id', '=', rec.employee_id.id),
                ('department_id', '=', rec.department_id.id),
                '|', ('date_to', '=', False), ('date_to', '>=', rec.date_from),
            ]
            if rec.date_to:
                domain.append(('date_from', '<=', rec.date_to))
            others = self.search(domain, limit=1)
            if others:
                raise ValidationError(_(
                    'Nhân sự %(code)s: đã có kiêm nhiệm ở đơn vị "%(unit)s" trong khoảng thời gian này.',
                    code=rec.staff_code, unit=rec.department_id.display_name))

    @api.constrains('employee_id', 'department_id', 'date_from', 'date_to')
    def _check_pending_transfer(self):
        """Không kiêm nhiệm tại đơn vị mà nhân sự sắp được điều chuyển tới (quyết định đã xác nhận)."""
        if in_system_operation(self.env):
            return
        for rec in self:
            transfers = self.env['edu.hr.transfer'].sudo().search([
                ('employee_id', '=', rec.employee_id.id), ('state', '=', 'confirmed'),
                ('department_to', '=', rec.department_id.id),
            ])
            for transfer in transfers:
                if not rec.date_to or rec.date_to >= transfer.effective_date:
                    raise ValidationError(_(
                        'Nhân sự %(code)s đã có quyết định điều chuyển tới "%(unit)s" (hiệu lực %(date)s): '
                        'không thể kiêm nhiệm tại đơn vị đó cùng thời gian.',
                        code=rec.staff_code, unit=rec.department_id.display_name,
                        date=transfer.effective_date))

    # ------------------------------------------------------------------
    # Trạng thái
    # ------------------------------------------------------------------
    def _edu_target_state(self, today):
        self.ensure_one()
        if self.ended_by_scope or (self.date_to and self.date_to < today):
            return 'ended'
        if self.date_from and self.date_from > today:
            return 'pending'
        return 'running'

    def _edu_sync_state(self):
        """Đưa trạng thái về đúng theo ngày Bangkok; chuyển sang đang chạy thì kích hoạt, rời đi thì thu hồi."""
        today = bangkok_today(self.env)
        changed = 0
        for rec in self:
            old, new = rec.state, rec._edu_target_state(today)
            if new == old:
                continue
            rec._edu_server_write({'state': new})
            changed += 1
            with system_operation(self.env):
                if new == 'running':
                    rec._edu_activate()
                elif old == 'running':
                    rec._edu_release()
        return changed

    @api.model
    def _cron_sync_states(self):
        """Cron mỗi 5 phút: đưa kiêm nhiệm tới hạn sang trạng thái mới. Mỗi bản ghi một savepoint."""
        today = bangkok_today(self.env)
        candidates = self.sudo().search([
            '|', ('state', '=', False),
            '|', '&', ('state', '=', 'pending'), ('date_from', '<=', today),
            '&', ('state', '=', 'running'), '|', ('ended_by_scope', '=', True), ('date_to', '<', today),
        ], order='date_from, id')
        changed = 0
        for rec in candidates:
            try:
                with self.env.cr.savepoint():
                    changed += rec._edu_sync_state()
            except Exception as exc:  # noqa: BLE001 - một kiêm nhiệm lỗi không được chặn cả lô
                _logger.warning('Kiêm nhiệm id=%s (%s): không cập nhật được trạng thái: %s',
                                rec.id, rec.staff_code, exc)
        if changed:
            _logger.info('Cron kiêm nhiệm: cập nhật %s bản ghi.', changed)
        return changed

    def _edu_close(self, date_to=None, by_scope=False):
        """Hàm dùng chung kết thúc kiêm nhiệm (nút Admin, Trưởng/phó đơn vị): rồi áp dụng Q2 qua đồng bộ."""
        vals = {}
        if date_to is not None:
            vals['date_to'] = date_to
        if by_scope:
            vals['ended_by_scope'] = True
        for rec in self:
            rec._edu_server_write(dict(vals))
        return True

    def action_close(self):
        """Nút "Kết thúc kiêm nhiệm": đặt ngày kết thúc là hôm nay; hết ngày hôm nay thì chuyển Đã kết thúc."""
        self.check_access('write')
        today = bangkok_today(self.env)
        for rec in self:
            if rec.state == 'ended':
                continue
            if rec.state == 'pending':
                raise UserError(_('Kiêm nhiệm chưa bắt đầu: hãy sửa ngày bắt đầu hoặc xóa bản ghi.'))
            rec._edu_close(date_to=min(rec.date_to or today, today))
        return True

    # ------------------------------------------------------------------
    # Q2: bật / thu hồi vai trò chuyên viên
    # ------------------------------------------------------------------
    @api.model
    def _edu_protected_user(self, user):
        return bool(user) and (user._is_superuser() or user._is_admin() or user._is_system()
                               or user.has_group(EDU_HR_MANAGER))

    def _edu_audit(self, emp, field_name, label, old, new):
        self.ensure_one()
        self.env['edu.hr.audit.log'].sudo().create({
            'employee_id': emp.id, 'employee_name': emp.name, 'staff_code': emp.staff_code,
            'action': 'write', 'source': 'concurrent', 'user_id': self.env.user.id,
            'field_name': field_name, 'field_label': label, 'old_value': old, 'new_value': new,
            'effective_date': self.date_from,
        })

    def _edu_activate(self):
        """Kiêm nhiệm bắt đầu hiệu lực: bật cờ Chuyên viên và thêm đúng nhóm Chuyên viên nếu chưa có."""
        for rec in self:
            emp = rec.employee_id.sudo()
            if not emp.active or emp.work_status in DEPARTURE_STATES:
                continue
            if not emp.is_staff:
                emp.with_context(edu_hr_source='concurrent').write({'is_staff': True})
                rec._edu_server_write({'staff_role_granted': True})
            user = emp.user_id
            group = self.env.ref(STAFF_GROUP)
            if user and not user.has_group(STAFF_GROUP):
                if self._edu_protected_user(user):
                    rec._edu_audit(emp, 'user.group_ids', _('Nhóm Chuyên viên của tài khoản'), '',
                                   _('Tài khoản được bảo vệ: không đổi nhóm.'))
                    continue
                user.sudo().write({'group_ids': [Command.link(group.id)]})
                rec._edu_server_write({'staff_group_granted': True})
                rec._edu_audit(emp, 'user.group_ids', _('Nhóm Chuyên viên của tài khoản'),
                               _('Không có'), _('Đã thêm (kiêm nhiệm bắt đầu hiệu lực)'))

    def _edu_release(self):
        """Kiêm nhiệm rời trạng thái đang chạy: thu hồi phần đã cấp nếu là kiêm nhiệm chạy cuối cùng."""
        for rec in self:
            role, group_granted = rec.staff_role_granted, rec.staff_group_granted
            if not (role or group_granted):
                continue
            emp = rec.employee_id.sudo()
            # Kiêm nhiệm cũ (legacy_post) không giữ vai trò "còn sống" và không nhận dấu cấp chuyển giao.
            others = self.sudo().search([
                ('employee_id', '=', emp.id), ('id', '!=', rec.id), ('state', '=', 'running'),
                ('legacy_post', '!=', True)])
            if others:
                heir = others.sorted(lambda post: (post.date_from, post.id))[:1]
                heir._edu_server_write({
                    'staff_role_granted': heir.staff_role_granted or role,
                    'staff_group_granted': heir.staff_group_granted or group_granted,
                })
                rec._edu_server_write({'staff_role_granted': False, 'staff_group_granted': False})
                rec._edu_audit(emp, 'is_staff', _('Chuyển dấu cấp vai trò Chuyên viên'), '',
                               _('Sang kiêm nhiệm tại "%s" (còn đang chạy).', heir.department_id.display_name))
                continue
            rec._edu_server_write({'staff_role_granted': False, 'staff_group_granted': False})
            if role and emp.is_staff:
                if emp.is_lecturer:
                    emp.with_context(edu_hr_source='concurrent').write({'is_staff': False})
                else:
                    rec._edu_audit(emp, 'is_staff', _('Loại Chuyên viên'), _('Có'), _(
                        'Không tắt: hồ sơ sẽ không còn loại nhân sự nào.'))
            user = emp.user_id
            if group_granted and user and user.has_group(STAFF_GROUP):
                if self._edu_protected_user(user):
                    rec._edu_audit(emp, 'user.group_ids', _('Nhóm Chuyên viên của tài khoản'), '',
                                   _('Tài khoản được bảo vệ: không đổi nhóm.'))
                else:
                    user.sudo().write({'group_ids': [Command.unlink(self.env.ref(STAFF_GROUP).id)]})
                    rec._edu_audit(emp, 'user.group_ids', _('Nhóm Chuyên viên của tài khoản'),
                                   _('Có'), _('Đã gỡ (kiêm nhiệm kết thúc)'))
