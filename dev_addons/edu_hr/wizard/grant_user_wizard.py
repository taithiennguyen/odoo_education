# -*- coding: utf-8 -*-
"""Wizard cấp/liên kết tài khoản cho nhân sự."""
import secrets
import string

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

ALLOWED_GROUPS = {
    'edu_hr.group_edu_hr_lecturer',
    'edu_hr.group_edu_hr_staff',
}


def _random_password(length=20):
    alphabet = string.ascii_letters + string.digits + '!@#$%'
    return ''.join(secrets.choice(alphabet) for _ in range(length))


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

    @api.depends('employee_id')
    def _compute_status(self):
        for line in self:
            emp = line.employee_id.sudo()
            if emp.user_id:
                line.status = 'Đã có: %s' % emp.user_id.login
            elif emp.work_status in ('terminated', 'retired'):
                line.status = 'Không được cấp (đã nghỉ)'
            elif emp.work_status == 'on_leave':
                line.status = 'Không được cấp (tạm nghỉ)'
            else:
                line.status = 'Chưa có tài khoản'

    def _can_grant(self):
        """Kiểm tra nhân sự có được phép cấp tài khoản không."""
        self.ensure_one()
        emp = self.employee_id.sudo()
        if emp.user_id:
            raise UserError(_('Nhân sự %s đã có tài khoản: %s.', emp.name, emp.user_id.login))
        if emp.work_status in ('terminated', 'retired', 'on_leave'):
            status_label = dict(emp._fields['work_status'].selection).get(emp.work_status, emp.work_status)
            raise UserError(_(
                'Không thể cấp tài khoản cho nhân sự %s vì trạng thái: %s.',
                emp.name, status_label))
        if not emp.work_email:
            raise UserError(_('Nhân sự %s chưa có email công việc.', emp.name))


class GrantUserWizard(models.TransientModel):
    _name = 'edu.hr.grant.user.wizard'
    _description = 'Wizard cấp tài khoản nhân sự'

    state = fields.Selection(
        [('select', 'Chọn nhân sự'), ('done', 'Hoàn tất')],
        default='select')
    employee_ids = fields.Many2many(
        'hr.employee', string='Nhân sự cần cấp tài khoản',
        domain=[('user_id', '=', False), ('staff_code', '!=', False)],
        help='Chỉ hiển thị nhân sự chưa có tài khoản và có mã nhân sự.')
    line_ids = fields.One2many('edu.hr.grant.user.line', 'wizard_id', 'Chi tiết')
    result_summary = fields.Html('Kết quả', readonly=True)

    def _check_manager(self):
        if not self.env.user.has_group('edu_hr.group_edu_hr_manager'):
            raise AccessError(_('Chỉ người phụ trách nhân sự được cấp tài khoản.'))

    def action_prepare(self):
        """Tạo lines từ danh sách nhân sự đã chọn."""
        self._check_manager()
        self.ensure_one()
        if not self.employee_ids:
            raise UserError(_('Vui lòng chọn ít nhất một nhân sự.'))
        lines = []
        for emp in self.employee_ids.sudo():
            status = emp.work_status
            if status in ('terminated', 'retired', 'on_leave'):
                action = 'skip'
            elif emp.user_id:
                action = 'skip'
            else:
                action = 'create'
            lines.append((0, 0, {
                'employee_id': emp.id,
                'action': action,
            }))
        self.line_ids = lines
        return {'type': 'ir.actions.act_window', 'res_model': self._name,
                'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

    def action_grant(self):
        """Thực thi cấp tài khoản cho các dòng được chọn."""
        self._check_manager()
        self.ensure_one()
        created, linked, skipped, failed = [], [], [], []

        for line in self.line_ids:
            if line.action == 'skip':
                skipped.append(line.employee_id.name)
                line.result = 'Bỏ qua'
                continue

            emp_sudo = line.employee_id.sudo()
            try:
                with self.env.cr.savepoint():
                    if line.action == 'link':
                        self._link_user(emp_sudo, line.link_user_id.sudo())
                        linked.append(emp_sudo.name)
                        line.result = 'Liên kết → %s' % line.link_user_id.login
                    else:
                        new_user = self._create_user(emp_sudo)
                        created.append('%s (%s)' % (emp_sudo.name, new_user.login))
                        line.result = 'Tạo → %s' % new_user.login
            except Exception as exc:  # noqa: BLE001
                failed.append('%s: %s' % (emp_sudo.name, exc))
                line.result = 'Lỗi: %s' % str(exc)[:60]

        summary = '<ul>'
        if created:
            summary += '<li><b>Tạo mới (%d):</b> %s</li>' % (len(created), ', '.join(created))
        if linked:
            summary += '<li><b>Liên kết (%d):</b> %s</li>' % (len(linked), ', '.join(linked))
        if skipped:
            summary += '<li><b>Bỏ qua (%d):</b> %s</li>' % (len(skipped), ', '.join(skipped))
        if failed:
            summary += '<li><b>Lỗi (%d):</b> %s</li>' % (len(failed), ', '.join(failed))
        summary += '</ul>'
        self.result_summary = summary
        self.state = 'done'
        return {'type': 'ir.actions.act_window', 'res_model': self._name,
                'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

    def _build_groups(self, emp):
        """Tạo danh sách group_ids theo loại nhân sự, chỉ từ whitelist."""
        groups = []
        base_user = self.env.ref('base.group_user')
        groups.append(base_user.id)
        if emp.is_lecturer:
            groups.append(self.env.ref('edu_hr.group_edu_hr_lecturer').id)
        if emp.is_staff:
            groups.append(self.env.ref('edu_hr.group_edu_hr_staff').id)
        return [(6, 0, groups)]

    def _create_user(self, emp):
        """Tạo tài khoản mới cho nhân sự, gán nhóm theo loại nhân sự."""
        email = (emp.work_email or '').strip().lower()
        if not email:
            raise UserError(_('Nhân sự %s chưa có email công việc.', emp.name))
        if emp.work_status in ('terminated', 'retired', 'on_leave'):
            raise UserError(_('Không cấp tài khoản cho nhân sự đã nghỉ/tạm nghỉ.'))

        # Kiểm tra login trùng
        existing = self.env['res.users'].with_context(active_test=False).sudo().search(
            [('login', '=', email)], limit=1)
        if existing:
            raise UserError(_('Email %s đã là tên đăng nhập của tài khoản "%s".', email, existing.name))

        new_user = self.env['res.users'].with_context(no_reset_password=True).sudo().create({
            'name': emp.name,
            'login': email,
            'email': email,
            'partner_id': emp.work_contact_id.id if emp.work_contact_id else False,
            'group_ids': self._build_groups(emp),
        })
        # Liên kết employee ↔ user
        emp.write({'user_id': new_user.id})
        # Gửi email mời đặt mật khẩu (không bắt lỗi nếu SMTP chưa cấu hình)
        try:
            new_user.with_context(create_user=True).sudo().action_reset_password()
        except Exception:  # noqa: BLE001
            pass  # Log ở Đợt sau khi cấu hình SMTP
        return new_user

    def _link_user(self, emp, user):
        """Liên kết nhân sự với tài khoản có sẵn sau khi xác nhận thủ công."""
        if not user:
            raise UserError(_('Vui lòng chọn tài khoản cần liên kết.'))
        if user.employee_ids:
            raise UserError(_(
                'Tài khoản %s đã liên kết với nhân sự khác.', user.login))
        # Chỉ cập nhật nhóm quyền theo whitelist, không đụng nhóm khác
        current_groups = set(user.group_ids.ids)
        if emp.is_lecturer:
            current_groups.add(self.env.ref('edu_hr.group_edu_hr_lecturer').id)
        if emp.is_staff:
            current_groups.add(self.env.ref('edu_hr.group_edu_hr_staff').id)
        user.write({'group_ids': [(6, 0, list(current_groups))]})
        emp.write({'user_id': user.id})
