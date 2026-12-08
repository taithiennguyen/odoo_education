# -*- coding: utf-8 -*-
"""Wizard cấp/liên kết tài khoản cho nhân sự."""
from markupsafe import Markup
from psycopg2.errors import UniqueViolation

from odoo import _, api, fields, models, Command
from odoo.exceptions import AccessError, UserError

from ..models.hr_employee import EDU_HR_MANAGER
from ..models.status_log import WORK_STATUS

INELIGIBLE_STATUSES = ('resigned', 'retired', 'on_leave')


class GrantUserLine(models.TransientModel):
    _name = 'edu.hr.grant.user.line'
    _description = 'Dòng cấp tài khoản nhân sự'

    wizard_id = fields.Many2one('edu.hr.grant.user.wizard', ondelete='cascade')
    employee_id = fields.Many2one('hr.employee', 'Nhân sự', required=True)
    name = fields.Char('Họ và tên', related='employee_id.name', readonly=True)
    work_email = fields.Char('Email', related='employee_id.work_email', readonly=True)
    staff_role = fields.Selection(
        related='employee_id.staff_role', readonly=True)
    action = fields.Selection([
        ('create', 'Tạo tài khoản mới'),
        ('link', 'Liên kết tài khoản có sẵn'),
        ('skip', 'Bỏ qua'),
    ], 'Hành động', required=True, default='create')
    link_user_id = fields.Many2one('res.users', 'Liên kết với tài khoản')
    status = fields.Char('Trạng thái hiện tại', compute='_compute_status')
    result = fields.Char('Kết quả', readonly=True)

    @api.depends('employee_id.user_id', 'employee_id.active', 'employee_id.work_status')
    def _compute_status(self):
        for line in self:
            emp = line.employee_id
            if emp.user_id:
                line.status = 'Đã có: %s' % emp.user_id.login
            elif emp.work_status in INELIGIBLE_STATUSES:
                line.status = _('Không được cấp (%s)', dict(WORK_STATUS)[emp.work_status])
            elif not emp.active:
                line.status = _('Không được cấp (hồ sơ đã lưu trữ)')
            else:
                line.status = 'Chưa có tài khoản'

    def _can_grant(self):
        """Kiểm tra lại hồ sơ tại thời điểm tạo hoặc liên kết."""
        self.ensure_one()
        emp = self.employee_id
        emp.check_access('write')
        emp.lock_for_update()
        if emp.user_id:
            raise UserError(_('Nhân sự %s đã có tài khoản: %s.', emp.name, emp.user_id.login))
        if emp.work_status in INELIGIBLE_STATUSES:
            raise UserError(_(
                'Không thể cấp tài khoản cho nhân sự %s vì trạng thái: %s.',
                emp.name, dict(WORK_STATUS)[emp.work_status]))
        if not emp.active or not emp.staff_code:
            raise UserError(_('Chỉ cấp tài khoản cho hồ sơ đang sử dụng và có mã nhân sự.'))
        email = (emp.work_email or '').strip().lower()
        if not email:
            raise UserError(_('Nhân sự %s chưa có email công việc.', emp.name))
        return email


class GrantUserWizard(models.TransientModel):
    _name = 'edu.hr.grant.user.wizard'
    _description = 'Wizard cấp tài khoản nhân sự'

    state = fields.Selection(
        [('select', 'Chọn nhân sự'), ('done', 'Hoàn tất')],
        default='select')
    # Không đặt domain ở trường: Many2many.read áp domain của trường nên một nhân sự
    # vừa được gán tài khoản sẽ biến khỏi danh sách và kiểm tra thành viên ở action_grant
    # báo sai thông báo. Bộ lọc gợi ý nằm ở view; kiểm tra thật do _can_grant() làm.
    employee_ids = fields.Many2many(
        'hr.employee', string='Nhân sự cần cấp tài khoản',
        help='Chỉ nên chọn nhân sự chưa có tài khoản và có mã nhân sự '
             '(bộ lọc ở màn hình chọn; máy chủ kiểm tra lại khi cấp).')
    line_ids = fields.One2many('edu.hr.grant.user.line', 'wizard_id', 'Chi tiết')
    result_summary = fields.Html('Kết quả', readonly=True)

    def _check_manager(self):
        if not self.env.user.has_group(EDU_HR_MANAGER):
            raise AccessError(_('Chỉ người phụ trách nhân sự được cấp tài khoản.'))

    def action_prepare(self):
        """Tạo lines từ danh sách nhân sự đã chọn."""
        self._check_manager()
        self.ensure_one()
        self.check_access('write')
        if not self.employee_ids:
            raise UserError(_('Vui lòng chọn ít nhất một nhân sự.'))
        self.employee_ids.check_access('read')
        lines = [Command.clear()]
        for emp in self.employee_ids:
            skip = emp.user_id or not emp.active or emp.work_status in INELIGIBLE_STATUSES
            lines.append(Command.create({
                'employee_id': emp.id,
                'action': 'skip' if skip else 'create',
            }))
        self.line_ids = lines
        return {'type': 'ir.actions.act_window', 'res_model': self._name,
                'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

    def action_grant(self):
        """Thực thi cấp tài khoản cho các dòng được chọn."""
        self._check_manager()
        self.ensure_one()
        self.check_access('write')
        created, linked, skipped, failed = [], [], [], []

        for line in self.line_ids:
            emp = line.employee_id
            try:
                with self.env.cr.savepoint():
                    if emp not in self.employee_ids:
                        raise UserError(_('Hồ sơ không có trong danh sách nhân sự đã chọn.'))
                    if line.action == 'skip':
                        skipped.append(emp.name)
                        line.result = _('Bỏ qua')
                        continue
                    email = line._can_grant()
                    matches = self._users_by_email(email)
                    if line.action == 'link':
                        user = self._link_user(
                            emp, line.link_user_id.with_context({}).sudo(), email, matches,
                        )
                        line.result = _('Liên kết → %s', user.login)
                    else:
                        if matches:
                            raise UserError(_('Email công việc đã được dùng cho một tài khoản Odoo.'))
                        user = self._create_user(emp, email)
                        line.result = _('Tạo → %s (%s)', user.login, self._queue_invitation(user))
            except (UserError, UniqueViolation) as exc:
                message = (str(exc) if isinstance(exc, UserError)
                           else _('Tài khoản hoặc liên kết đã tồn tại.'))
                line.result = _('Lỗi: %s', message)
                failed.append(line.result)
            else:
                if line.action == 'link':
                    linked.append(line.result)
                else:
                    created.append(line.result)

        sections = [
            Markup('<li><b>%s (%d):</b> %s</li>') % (label, len(items), ', '.join(items))
            for label, items in (
                (_('Tạo mới'), created), (_('Liên kết'), linked),
                (_('Bỏ qua'), skipped), (_('Lỗi'), failed),
            ) if items
        ]
        self.result_summary = Markup('<ul>%s</ul>') % Markup('').join(sections)
        self.state = 'done'
        return {'type': 'ir.actions.act_window', 'res_model': self._name,
                'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

    def _employee_groups(self, emp):
        """Chỉ trả về hai nhóm nghiệp vụ mà wizard được cấp."""
        groups = []
        if emp.is_lecturer:
            groups.append(self.env.ref('edu_hr.group_edu_hr_lecturer').id)
        if emp.is_staff:
            groups.append(self.env.ref('edu_hr.group_edu_hr_staff').id)
        return groups

    def _users_by_email(self, email):
        users = self.env['res.users'].sudo().with_context(active_test=False)
        # =ilike phân biệt chuỗi đầy đủ, nhưng vẫn hiểu % và _ là ký tự đại diện.
        pattern = email.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        return users.search(['|', ('login', '=ilike', pattern), ('email', '=ilike', pattern)])

    def _create_user(self, emp, email):
        """Tạo tài khoản mới cho nhân sự, gán nhóm theo loại nhân sự."""
        users = self.env['res.users'].with_context({}).sudo()
        partner = emp.work_contact_id
        if partner:
            partner.lock_for_update()
            if users.with_context(active_test=False).search_count([
                ('partner_id', '=', partner.id),
            ], limit=1):
                raise UserError(_('Liên hệ công việc đã thuộc một tài khoản Odoo.'))
        groups = [self.env.ref('base.group_user').id, *self._employee_groups(emp)]
        new_user = users.with_context(no_reset_password=True).create({
            'name': emp.name,
            'login': email,
            'email': email,
            'partner_id': partner.id,
            'company_id': emp.company_id.id,
            'company_ids': [Command.set(emp.company_id.ids)],
            'group_ids': [Command.set(groups)],
        })
        emp.write({'user_id': new_user.id})
        return new_user

    def _queue_invitation(self, user):
        """Đưa thư mời vào hàng đợi cùng giao dịch tạo tài khoản."""
        try:
            with self.env.cr.savepoint():
                user.partner_id.signup_prepare()
                template = user.env.ref('auth_signup.set_password_email')
                mail_id = template.send_mail(user.id, force_send=False, email_values={
                    'email_to': user.email, 'email_cc': False, 'recipient_ids': [],
                })
                if not mail_id:
                    raise UserError(_('Không tạo được email mời.'))
        except (UserError, ValueError):
            return _('chưa xếp được thư mời')
        return _('đã xếp thư mời')

    def _link_user(self, emp, user, email, matches):
        """Liên kết nhân sự với tài khoản có sẵn sau khi xác nhận thủ công."""
        if not user:
            raise UserError(_('Vui lòng chọn tài khoản cần liên kết.'))
        user.lock_for_update()
        if not user.active or not user._is_internal() or user._is_admin():
            raise UserError(_('Chỉ liên kết tài khoản nội bộ đang hoạt động và không có quyền quản trị.'))
        if emp.company_id not in user.company_ids:
            raise UserError(_('Tài khoản không có quyền truy cập công ty của hồ sơ.'))
        if matches != user or (user.email or '').strip().lower() != email:
            raise UserError(_('Email công việc phải khớp duy nhất với tài khoản đã chọn.'))
        if self.env['hr.employee'].sudo().with_context(active_test=False).search_count([
            ('user_id', '=', user.id),
        ], limit=1):
            raise UserError(_('Tài khoản đã liên kết với nhân sự khác.'))
        user.write({'group_ids': [Command.link(group_id) for group_id in self._employee_groups(emp)]})
        emp.write({'user_id': user.id})
        return user
