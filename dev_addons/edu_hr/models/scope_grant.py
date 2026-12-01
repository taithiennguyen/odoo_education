from odoo import _, api, Command, fields, models
from odoo.exceptions import ValidationError


SCHOOL_ROLES = [('rector', 'Hiệu trưởng'), ('vice_rector', 'Phó Hiệu trưởng')]
UNIT_ROLES = {
    'faculty': ('khoa', 'Trưởng khoa', 'Phó trưởng khoa'),
    'subject': ('bo_mon', 'Trưởng bộ môn', 'Phó trưởng bộ môn'),
    'institute': ('vien', 'Viện trưởng', 'Phó viện trưởng'),
    'office': ('phong', 'Trưởng phòng', 'Phó trưởng phòng'),
    'board': ('ban', 'Trưởng ban', 'Phó trưởng ban'),
    'center': ('trung_tam', 'Giám đốc trung tâm', 'Phó giám đốc trung tâm'),
}
ROLE_SELECTION = SCHOOL_ROLES + [
    (f'{rank}_{unit}', label)
    for unit, (_, head, deputy) in UNIT_ROLES.items()
    for rank, label in (('head', head), ('deputy', deputy))
]
ROLE_UNIT_TYPES = {
    f'{rank}_{unit}': xmlid
    for unit, (xmlid, _, _) in UNIT_ROLES.items()
    for rank in ('head', 'deputy')
}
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
        ('expired', 'Hết hiệu lực'), ('archived', 'Đã lưu trữ'),
    ], 'Hiệu lực', compute='_compute_effective_state')
    @api.model
    def _scope_today(self):
        return fields.Date.context_today(self.with_context(tz='Asia/Bangkok'))

    @api.depends('role')
    def _compute_scope(self):
        for grant in self:
            grant.scope = 'unit' if grant.role in ROLE_UNIT_TYPES else 'school'

    @api.depends('active', 'date_from', 'date_to')
    def _compute_effective_state(self):
        today = self._scope_today()
        for grant in self:
            if not grant.active:
                grant.effective_state = 'archived'
            elif grant.date_from and grant.date_from > today:
                grant.effective_state = 'pending'
            elif grant.date_to and grant.date_to < today:
                grant.effective_state = 'expired'
            else:
                grant.effective_state = 'effective'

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
