from odoo import _, api, Command, fields, models
from odoo.exceptions import ValidationError

from ..dates import bangkok_today


SCHOOL_ROLES = [('rector', 'Hiệu trưởng'), ('vice_rector', 'Phó Hiệu trưởng')]
UNIT_ROLES = {
    'faculty': ('khoa', 'Trưởng khoa', 'Phó Trưởng khoa'),
    'subject': ('bo_mon', 'Trưởng bộ môn', 'Phó Trưởng bộ môn'),
    'institute': ('vien', 'Viện trưởng', 'Phó Viện trưởng'),
    'office': ('phong', 'Trưởng phòng', 'Phó Trưởng phòng'),
    'board': ('ban', 'Trưởng ban', 'Phó Trưởng ban'),
    'center': ('trung_tam', 'Giám đốc Trung tâm', 'Phó Giám đốc Trung tâm'),
    # Phụ lục I (dự thảo) 12/12/2026. Phạm vi của ba vai này CHỈ là chính đơn vị được cấp (không gồm đơn vị con),
    # xem `scoped_profile._unit_ids`; chỉ Khoa/Viện gồm thêm các Bộ môn trực thuộc.
    'campus': ('phan_hieu', 'Giám đốc Phân hiệu', 'Phó Giám đốc Phân hiệu'),
    'journal': ('tap_chi', 'Tổng biên tập Tạp chí khoa học', 'Phó Tổng biên tập Tạp chí khoa học'),
    'clinic': ('tram_y_te', 'Trưởng trạm Y tế', 'Phó Trưởng trạm Y tế'),
}
SECRETARY_ROLE = 'secretary_faculty'
ROLE_SELECTION = SCHOOL_ROLES + [
    (f'{rank}_{unit}', label)
    for unit, (_, head, deputy) in UNIT_ROLES.items()
    for rank, label in (('head', head), ('deputy', deputy))
] + [(SECRETARY_ROLE, 'Thư ký khoa')]
ROLE_UNIT_TYPES = {
    f'{rank}_{unit}': xmlid
    for unit, (xmlid, _, _) in UNIT_ROLES.items()
    for rank in ('head', 'deputy')
}
# Thư ký khoa: chỉ gắn với đơn vị loại Khoa (không Viện, không Bộ môn); phạm vi gồm các Bộ môn trực thuộc.
ROLE_UNIT_TYPES[SECRETARY_ROLE] = 'khoa'
SCHOOL_ROLE_KEYS = frozenset(key for key, _label in SCHOOL_ROLES)


def grant_kind(role):
    """'school' (BGH, chỉ đọc + nhập quyết định) / 'secretary' (như Trưởng/phó, không xóa) / 'head'."""
    if role in SCHOOL_ROLE_KEYS:
        return 'school'
    return 'secretary' if role == SECRETARY_ROLE else 'head'


SCOPED_GROUP = 'edu_hr.group_edu_hr_scoped_user'


class EduHrScopeGrant(models.Model):
    _name = 'edu.hr.scope.grant'
    _description = 'Quyền truy cập hồ sơ nhân sự'
    _rec_name = 'user_id'
    _order = 'user_id, date_from desc, id desc'
    _check_company_auto = True

    user_id = fields.Many2one('res.users', 'Tài khoản', required=True, index=True,
                             check_company=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', 'Công ty', required=True, index=True,
                                default=lambda self: self.env.company)
    role = fields.Selection(ROLE_SELECTION, 'Vai trò', required=True)
    scope = fields.Selection([('school', 'Toàn trường'), ('unit', 'Đơn vị')],
                             'Phạm vi', compute='_compute_scope', store=True)
    department_id = fields.Many2one('hr.department', 'Đơn vị', check_company=True,
                                   ondelete='restrict', index=True)
    date_from = fields.Date('Hiệu lực từ', default=lambda self: self._scope_today(),
                            required=True, index=True)
    date_to = fields.Date('Hiệu lực đến')
    active = fields.Boolean('Đang sử dụng', default=True)
    effective_state = fields.Selection([
        ('pending', 'Chờ hiệu lực'), ('effective', 'Còn hiệu lực'),
        ('suspended', 'Tạm treo'), ('expired', 'Hết hiệu lực'), ('archived', 'Đã lưu trữ'),
    ], 'Hiệu lực', compute='_compute_effective_state')
    account_warning = fields.Char('Cảnh báo tài khoản', compute='_compute_warnings')
    unit_warning = fields.Char('Cảnh báo đơn vị', compute='_compute_warnings')

    @api.model
    def _scope_today(self):
        return bangkok_today(self.env)

    @api.depends('role')
    def _compute_scope(self):
        for grant in self:
            grant.scope = 'unit' if grant.role in ROLE_UNIT_TYPES else 'school'

    @api.model
    def _wide_rights(self, user):
        """Tài khoản có quyền quản trị/HR rộng (hoặc không còn là tài khoản nội bộ) không dùng quyền phạm vi."""
        user = user.sudo()
        return (not user._is_internal() or user._is_admin()
                or user.has_group('hr.group_hr_user'))

    @api.depends('active', 'date_from', 'date_to', 'user_id.group_ids', 'user_id.active')
    def _compute_effective_state(self):
        today = self._scope_today()
        for grant in self:
            if not grant.active:
                grant.effective_state = 'archived'
            elif grant.date_from and grant.date_from > today:
                grant.effective_state = 'pending'
            elif grant.date_to and grant.date_to < today:
                grant.effective_state = 'expired'
            elif grant.user_id and self._wide_rights(grant.user_id):
                grant.effective_state = 'suspended'      # có quyền HR rộng sau khi được cấp: quyền phạm vi tạm treo
            else:
                grant.effective_state = 'effective'

    @api.depends('active', 'user_id', 'user_id.login', 'user_id.group_ids', 'role', 'department_id',
                 'company_id')
    def _compute_warnings(self):
        """Cảnh báo (không chặn): đăng nhập Google (K1), quyền bị treo (K3), người đã chuyển đơn vị (L6)."""
        profiles = self.env['edu.hr.scoped.profile']
        for grant in self:
            grant.account_warning = grant.unit_warning = False
            if not grant.active or not grant.user_id:
                continue
            user = grant.user_id.sudo()
            account = []
            if self._wide_rights(user):
                account.append(_(
                    'Tài khoản này đang có quyền quản trị hoặc quyền HR rộng nên quyền theo phạm vi bị TẠM TREO '
                    '(không dùng được cho tới khi gỡ quyền rộng).'))
            employees = self.env['hr.employee'].sudo().with_context({}).search(
                [('user_id', '=', user.id)], order='id')
            login = (user.login or '').strip().lower()
            fit = employees.filtered(lambda emp: (
                emp.staff_code and emp.work_status in ('active', 'on_leave')
                and (emp.work_email or '').strip().lower() == login))
            if not fit:
                account.append(_(
                    'Tài khoản chưa liên kết hồ sơ nhân sự đang công tác có email công việc trùng tên đăng nhập. '
                    'Khi bật đăng nhập Google bắt buộc, người này sẽ không đăng nhập được.'))
            grant.account_warning = ' '.join(account) or False
            if grant.scope != 'unit' or not grant.department_id or not employees:
                continue
            employee = (fit or employees)[:1]
            units = profiles._unit_ids(grant, grant.company_id.id)
            main = employee.department_id
            if main.id not in units:
                grant.unit_warning = _(
                    'Đơn vị công tác chính hiện tại của người này (%(main)s) nằm ngoài đơn vị được cấp quyền '
                    '(%(unit)s). Quyền chỉ tự kết thúc khi đơn vị đổi bằng quyết định điều chuyển; dòng này còn hiệu lực '
                    'vì được cấp tay, cấp từ trước, hoặc đơn vị được ghi thẳng vào hồ sơ: hãy xem lại hoặc lưu trữ quyền này.',
                    main=main.name or _('chưa có đơn vị chính'), unit=grant.department_id.name)

    @api.onchange('role')
    def _onchange_role(self):
        if self.role not in ROLE_UNIT_TYPES:
            self.department_id = False

    @api.constrains('user_id', 'company_id', 'role', 'department_id', 'date_from',
                    'date_to', 'active')
    def _check_scope_grant(self):
        for grant in self:
            if not self.env.su and grant.company_id not in self.env.companies:
                raise ValidationError(_('Công ty của quyền phải nằm trong các công ty đang được phép.'))
            if grant.date_to and grant.date_to < grant.date_from:
                raise ValidationError(_('Ngày hết hiệu lực phải từ ngày bắt đầu trở đi.'))
            if not grant.active:
                continue
            user = grant.user_id
            if not user.active or not user._is_internal() or user._is_admin() or user.has_group('hr.group_hr_user'):
                raise ValidationError(_('Chỉ cấp phạm vi cho tài khoản nội bộ đang hoạt động và chưa có quyền quản trị hoặc quyền HR rộng.'))
            if grant.company_id not in user.company_ids:
                raise ValidationError(_('Tài khoản chưa có quyền vào công ty đã chọn.'))
            if grant.scope == 'school':
                if grant.department_id:
                    raise ValidationError(_('Vai trò toàn trường chỉ đọc và không gắn với một đơn vị.'))
            else:
                unit_type = self.env.ref('edu_hr.unit_type_' + ROLE_UNIT_TYPES[grant.role])
                if (not grant.department_id or not grant.department_id.active
                        or grant.department_id.unit_type_id != unit_type
                        or grant.department_id.company_id != grant.company_id):
                    raise ValidationError(_('Chọn đơn vị đang hoạt động, đúng loại vai trò và đúng công ty.'))

    @api.model
    def _sync_menu_group(self, users):
        group = self.env.ref(SCOPED_GROUP)
        grants = self.sudo().with_context({}, active_test=False).search([
            ('user_id', 'in', users.ids), ('active', '=', True),
        ])
        users_with_grants = grants.user_id
        for user in users.sudo().with_context({}):
            command = Command.link if user in users_with_grants else Command.unlink
            user.write({'group_ids': [command(group.id)]})

    @api.model_create_multi
    def create(self, vals_list):
        grants = super().create(vals_list)
        self._sync_menu_group(grants.user_id)
        return grants

    def write(self, vals):
        previous_users = self.user_id
        result = super().write(vals)
        if 'active' in vals or 'user_id' in vals:
            self._sync_menu_group(previous_users | self.user_id)
        return result

    def unlink(self):
        users = self.user_id
        result = super().unlink()
        self._sync_menu_group(users)
        return result
