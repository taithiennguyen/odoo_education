from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.fields import Domain

from .hr_employee import HR_GROUP, soft_delete_approved
from .scope_grant import ROLE_UNIT_TYPES, SCOPED_GROUP

PROFILE_TEXT_FIELDS = {
    'name': 200, 'staff_code': 64, 'civil_servant_no': 120, 'alias_name': 120,
    'work_email': 254, 'work_phone': 64, 'position_title': 200,
}
PROFILE_ROLE_FIELDS = ('is_lecturer', 'is_staff')


class EduHrScopedProfile(models.AbstractModel):
    _name = 'edu.hr.scoped.profile'
    _description = 'Hồ sơ nhân sự theo phạm vi'

    @api.model
    def _scope_context(self):
        user = self.env.user
        company = self.env.company
        if (not user.active or not user._is_internal() or not user.has_group(SCOPED_GROUP)
                or user._is_admin() or user.has_group('hr.group_hr_user')):
            raise AccessError(_('Tài khoản không có quyền xem hồ sơ theo phạm vi.'))
        grants = self.env['edu.hr.scope.grant'].sudo().with_context({})
        today = grants._scope_today()
        grants = grants.search([
            ('user_id', '=', user.id), ('company_id', '=', company.id),
            ('date_from', '<=', today), '|', ('date_to', '=', False), ('date_to', '>=', today),
        ])
        unit_types = {
            key: self.env.ref('edu_hr.unit_type_' + key).id
            for key in set(ROLE_UNIT_TYPES.values())
        }
        grants = grants.filtered(lambda grant: grant.scope == 'school' or (
            grant.department_id.active and grant.department_id.company_id.id == company.id
            and grant.department_id.unit_type_id.id == unit_types.get(ROLE_UNIT_TYPES.get(grant.role))
        ))
        if not grants:
            raise AccessError(_('Công ty hiện tại không có quyền truy cập hồ sơ còn hiệu lực.'))
        return grants, company.id, today

    @api.model
    def _main_versions(self, company_id, today, employee_ids=None):
        domain = [
            ('employee_id.company_id', '=', company_id), ('employee_id.active', '=', True),
            ('date_version', '<=', today), ('active', '=', True),
        ]
        if employee_ids is not None:
            domain.append(('employee_id', 'in', employee_ids))
        versions = self.env['hr.version'].sudo().with_context({}).search_fetch(
            domain, ['employee_id', 'department_id'], order='employee_id, date_version desc, id desc',
        )
        current_versions = {}
        for version in versions:
            current_versions.setdefault(version.employee_id.id, version)
        return current_versions

    @api.model
    def _main_departments(self, company_id, today, employee_ids=None):
        return {
            employee_id: version.department_id
            for employee_id, version in self._main_versions(company_id, today, employee_ids).items()
        }

    @api.model
    def _unit_ids(self, grants, company_id):
        units = grants.department_id
        parent_units = grants.filtered(
            lambda grant: ROLE_UNIT_TYPES.get(grant.role) in ('khoa', 'vien'),
        ).department_id
        if parent_units:
            units |= self.env['hr.department'].sudo().with_context({}).search([
                ('parent_id', 'in', parent_units.ids), ('company_id', '=', company_id),
                ('unit_type_id', '=', self.env.ref('edu_hr.unit_type_bo_mon').id),
            ])
        return set(units.ids)

    @api.model
    def _unit_employee_ids(self, grants, company_id, today, employee_ids=None):
        units = self._unit_ids(grants, company_id)
        if not units:
            return set()
        departments = self._main_departments(company_id, today, employee_ids)
        matching = {
            employee_id for employee_id, department in departments.items()
            if department.id in units
        }
        posts = self._active_posts(company_id, today, units, employee_ids)
        matching.update(posts.employee_id.ids)
        return matching

    @api.model
    def _active_posts(self, company_id, today, unit_ids, employee_ids=None):
        domain = [
            ('employee_id.company_id', '=', company_id), ('employee_id.active', '=', True),
            ('department_id', 'in', sorted(unit_ids)), ('date_from', '<=', today),
            ('ended_by_scope', '=', False),
            '|', ('date_to', '=', False), ('date_to', '>=', today),
        ]
        if employee_ids is not None:
            domain.append(('employee_id', 'in', employee_ids))
        return self.env['edu.hr.concurrent.post'].sudo().with_context({}).search_fetch(
            domain, ['employee_id', 'department_id', 'date_to'],
        )

    @api.model
    def _employees(self, grants, company_id, today, employee_id=None):
        domain = Domain('company_id', '=', company_id) & Domain('active', '=', True)
        if employee_id is not None:
            domain &= Domain('id', '=', employee_id)
        if not any(grant.scope == 'school' for grant in grants):
            ids = self._unit_employee_ids(
                grants, company_id, today, [employee_id] if employee_id is not None else None,
            )
            domain &= Domain('id', 'in', sorted(ids))
        employees = self.env['hr.employee'].sudo().with_context({})
        return employees, domain

    @api.model
    def _summary(self, employee, department):
        return {
            'id': employee.id,
            'name': employee.name,
            'staff_code': employee.staff_code or '',
            'department': department.name if department else '',
            'work_email': employee.work_email or '',
        }

    @api.model
    def _workspace_context(self, grant_id=False):
        grants, company_id, today = self._scope_context()
        if grant_id is not False:
            if type(grant_id) is not int or grant_id not in grants.ids:
                raise AccessError(_('Vai trò này đã hết hiệu lực hoặc không thuộc tài khoản của bạn.'))
            grants = grants.browse(grant_id)
        return grants, company_id, today

    @api.model
    def get_workspace(self):
        grants, company_id, _today = self._scope_context()
        roles = dict(grants._fields['role']._description_selection(grants.env))
        return [
            {
                'id': grant.id, 'role': roles[grant.role], 'scope': grant.scope,
                'department': grant.department_id.name or '',
                'units': [
                    {'id': unit.id, 'name': unit.name}
                    for unit in self.env['hr.department'].sudo().with_context({}).search(
                        [('id', 'in', sorted(self._unit_ids(grant, company_id)))], order='name, id',
                    )
                ] if grant.scope == 'unit' else [],
                'department_id': grant.department_id.id,
            }
            for grant in grants.sorted(lambda grant: grant.scope != 'school')
        ]

    @api.model
    def school_dashboard(self, grant_id):
        grants, company_id, today = self._workspace_context(grant_id)
        if not any(grant.scope == 'school' for grant in grants):
            raise AccessError(_('Chỉ Ban Giám hiệu được xem dashboard toàn trường.'))
        employees, domain = self._employees(grants, company_id, today)
        return {
            'total': employees.search_count(domain),
            'lecturers': employees.search_count(domain & Domain('is_lecturer', '=', True)),
            'staff': employees.search_count(domain & Domain('is_staff', '=', True)),
            'both': employees.search_count(domain & Domain('staff_role', '=', 'both')),
        }

    @api.model
    def list_profiles(self, search='', offset=0, grant_id=False):
        grants, company_id, today = self._workspace_context(grant_id)
        if not isinstance(search, str) or len(search) > 100 or type(offset) is not int or offset < 0:
            raise ValidationError(_('Tham số tìm kiếm không hợp lệ.'))
        employees, domain = self._employees(grants, company_id, today)
        search = search.strip()
        if search:
            domain &= Domain('name', 'ilike', search) | Domain('staff_code', 'ilike', search)
        page = employees.search(domain, offset=offset, limit=26, order='name, id')
        records = page[:25]
        departments = self._main_departments(company_id, today, records.ids)
        return {
            'rows': [self._summary(record, departments.get(record.id)) for record in records],
            'has_next': len(page) > 25,
        }

    @api.model
    def _read_target(self, employee_id, grant_id=False):
        grants, company_id, today = self._workspace_context(grant_id)
        if type(employee_id) is not int or employee_id < 1:
            raise ValidationError(_('Mã hồ sơ không hợp lệ.'))
        employees, domain = self._employees(grants, company_id, today, employee_id)
        employee = employees.search(domain, limit=1)
        if not employee:
            raise AccessError(_('Không có quyền truy cập hồ sơ này.'))
        return employee, grants, company_id, today

    @api.model
    def _is_protected_profile(self, employee):
        user = employee.sudo().user_id
        return bool(user and (user._is_system() or user._is_admin() or user.has_group(HR_GROUP)))

    @api.model
    def _allowed_profile_fields(self, employee):
        allowed = set(PROFILE_TEXT_FIELDS) | set(PROFILE_ROLE_FIELDS)
        if employee:
            contact = employee.work_contact_id
            if employee.user_id or contact.with_context(active_test=False).user_ids:
                allowed.discard('work_email')
            if len(contact.with_context(active_test=False).employee_ids) > 1:
                allowed.difference_update(('work_email', 'work_phone'))
        return allowed

    @api.model
    def _removable_assignments(self, employee, units, company_id, today, main_department):
        posts = self._active_posts(company_id, today, units, employee.ids)
        targets = {
            post.department_id.id: {'id': post.department_id.id, 'name': post.department_id.name, 'kind': 'concurrent'}
            for post in posts
        }
        if main_department.id in units:
            targets[main_department.id] = {
                'id': main_department.id, 'name': main_department.name, 'kind': 'main',
            }
        return list(targets.values())

    @api.model
    def read_profile(self, employee_id, grant_id=False):
        employee, grants, company_id, today = self._read_target(employee_id, grant_id)
        departments = self._main_departments(company_id, today, employee.ids)
        main_department = departments.get(employee.id, self.env['hr.department'])
        result = self._summary(employee, main_department)
        units = self._unit_ids(grants, company_id)
        targets = [] if self._is_protected_profile(employee) else self._removable_assignments(
            employee, units, company_id, today, main_department,
        )
        allowed = self._allowed_profile_fields(employee) if targets else set()
        result.update(
            editable_fields=sorted(allowed), removal_targets=targets,
            can_edit_alias='alias_name' in allowed,
            **{key: employee[key] for key in allowed},
        )
        return result

    @api.model
    def _profile_values(self, changes, allowed):
        if not isinstance(changes, dict) or not changes or set(changes) - allowed:
            raise AccessError(_('Yêu cầu chứa trường không được phép sửa.'))
        vals = {}
        for key, value in changes.items():
            if key in PROFILE_ROLE_FIELDS:
                if type(value) is not bool:
                    raise ValidationError(_('Loại nhân sự không hợp lệ.'))
                vals[key] = value
                continue
            if not isinstance(value, str) or len(value) > PROFILE_TEXT_FIELDS[key]:
                raise ValidationError(_('Nội dung của trường %s không hợp lệ.', key))
            vals[key] = value.strip() or False
            if key in ('name', 'staff_code') and not vals[key]:
                raise ValidationError(_('Họ tên và mã nhân sự không được để trống.'))
        return vals

    @api.model
    def create_profile(self, department_id, values, grant_id=False):
        grants, company_id, today = self._workspace_context(grant_id)
        grants.filtered(lambda grant: grant.scope == 'unit').lock_for_update()
        if type(department_id) is not int or department_id not in self._unit_ids(grants, company_id):
            raise AccessError(_('Không có quyền thêm nhân sự vào đơn vị này.'))
        employee_model = self.env['hr.employee'].sudo().with_context({}, edu_hr_source='scoped_profile')
        vals = self._profile_values(values, self._allowed_profile_fields(employee_model))
        if not vals.get('name') or not vals.get('staff_code'):
            raise ValidationError(_('Cần nhập họ tên và mã nhân sự.'))
        employee = employee_model.create({
            **vals, 'department_id': department_id, 'company_id': company_id, 'date_version': today,
        })
        return self.read_profile(employee.id, grant_id)

    @api.model
    def _lock_managed_profile(self, employee_id, grant_id):
        employee, grants, company_id, today = self._read_target(employee_id, grant_id)
        grants.filtered(lambda grant: grant.scope == 'unit').lock_for_update()
        employee.lock_for_update(allow_referencing=True)
        if self._is_protected_profile(employee) or employee.id not in self._unit_employee_ids(
                grants, company_id, today, employee.ids):
            raise AccessError(_('Không có quyền sửa hồ sơ này.'))
        return employee, grants, company_id, today

    @api.model
    def update_profile(self, employee_id, changes, grant_id=False):
        employee, _grants, _company_id, _today = self._lock_managed_profile(employee_id, grant_id)
        vals = self._profile_values(changes, self._allowed_profile_fields(employee))
        employee.with_context(edu_hr_source='scoped_profile').write(vals)
        return self.read_profile(employee_id, grant_id)

    @api.model
    def remove_profile(self, employee_id, department_id, grant_id=False):
        employee, grants, company_id, today = self._lock_managed_profile(employee_id, grant_id)
        if type(department_id) is not int or department_id not in self._unit_ids(grants, company_id):
            raise AccessError(_('Không có quyền quản lý phân công tại đơn vị này.'))
        main_version = self._main_versions(company_id, today, employee.ids).get(employee.id)
        if main_version and main_version.department_id.id == department_id:
            # Preserve historical reporting links and avoid modifying other units' employees.
            # Xóa mềm (không phải nghỉ việc): quyền Trưởng/phó trong đơn vị đã được kiểm tra ở trên
            # (_lock_managed_profile + đơn vị thuộc phạm vi); cổng này chỉ mở cho đúng lệnh ghi này.
            with soft_delete_approved(self.env):
                employee.with_context(edu_hr_source='scoped_profile').write({'active': False})
            return 'archived'
        posts = self._active_posts(company_id, today, [department_id], employee.ids)
        if not posts:
            raise AccessError(_('Nhân sự không có kiêm nhiệm đang hiệu lực tại đơn vị này.'))
        posts.lock_for_update()
        for post in posts:
            previous = post.date_to
            # Hàm kết thúc dùng chung với cron/nút Admin: áp dụng luôn quy tắc thu hồi vai trò (Q2).
            post._edu_close(date_to=today, by_scope=True)
            self.env['edu.hr.audit.log'].sudo().with_context({}).create({
                'employee_id': employee.id, 'employee_name': employee.name, 'staff_code': employee.staff_code,
                'action': 'write', 'source': 'scoped_profile', 'user_id': self.env.uid,
                'field_name': 'concurrent.date_to',
                'field_label': _('Kết thúc kiêm nhiệm tại %s', post.department_id.name),
                'old_value': fields.Date.to_string(previous) if previous else '',
                'new_value': fields.Date.to_string(today),
                'effective_date': today,
            })
        return 'ended'
