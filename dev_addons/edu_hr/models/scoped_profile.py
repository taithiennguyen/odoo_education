import datetime

from psycopg2 import IntegrityError

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.fields import Domain

from .attachment import MAX_FILES_PER_RECORD, SCOPED_FILE_MODELS, visible_attachments
from .hr_employee import HR_GROUP, soft_delete_approved
from .scope_grant import ROLE_UNIT_TYPES, SCOPED_GROUP, grant_kind

# Trường hồ sơ Trưởng/phó/Thư ký được sửa. KHÔNG có `position_title`: chức vụ chỉ đổi qua Bổ nhiệm hoặc
# Điều chuyển có số quyết định (quyết định 8, Đợt F).
PROFILE_TEXT_FIELDS = {
    'name': 200, 'staff_code': 64, 'civil_servant_no': 120, 'alias_name': 120,
    'work_email': 254, 'work_phone': 64,
}
PROFILE_ROLE_FIELDS = ('is_lecturer', 'is_staff')

# Whitelist trường của từng loại quá trình (đóng: khóa nào ngoài danh sách bị từ chối). Không có
# employee_id/company_id/state/attachment_ids/cột năm cũ. Kiểu: date | bool | (char, tối đa) | (text, tối đa)
# | float | (m2o, model).
_NOTE = ('text', 4000)
PROCESS_SPECS = {
    'edu.hr.personal.history': ('Lịch sử bản thân', {
        'date_from': 'date', 'date_to': 'date', 'date_approx': 'bool', 'content': ('text', 4000),
        'note': _NOTE}),
    'edu.hr.work.history': ('Công tác trước khi vào trường', {
        'date_from': 'date', 'date_to': 'date', 'content': ('text', 4000), 'note': _NOTE}),
    'edu.hr.training': ('Đào tạo', {
        'date_start': 'date', 'date_end': 'date', 'date_approx': 'bool',
        'training_level': ('char', 200), 'note': _NOTE}),
    'edu.hr.refresher': ('Bồi dưỡng', {
        'date_from': 'date', 'date_to': 'date', 'content': ('char', 500), 'place': ('char', 500),
        'certificate': ('char', 500), 'note': _NOTE}),
    'edu.hr.appointment': ('Bổ nhiệm', {
        'date': 'date', 'date_from': 'date', 'date_to': 'date', 'department_id': ('m2o', 'hr.department'),
        'position_id': ('m2o', 'edu.hr.position'), 'allowance_coefficient': 'float',
        'date_enjoyed': 'date', 'decision_no': ('char', 120), 'note': _NOTE}),
    'edu.hr.reward': ('Khen thưởng', {
        'date': 'date', 'reward_type': ('char', 200), 'reason': ('text', 4000),
        'decision_no': ('char', 120), 'note': _NOTE}),
    'edu.hr.discipline': ('Kỷ luật', {
        'date': 'date', 'discipline_type': ('char', 200), 'reason': ('text', 4000),
        'decision_no': ('char', 120), 'note': _NOTE}),
}
# Trưởng/phó/Thư ký: 6 quá trình, KHÔNG Kỷ luật, KHÔNG Diễn biến lương (quyết định 2).
UNIT_PROCESS = tuple(model for model in PROCESS_SPECS if model != 'edu.hr.discipline')
# Ban Giám hiệu: chỉ 3 loại quyết định (quyết định 3).
SCHOOL_PROCESS = ('edu.hr.appointment', 'edu.hr.reward', 'edu.hr.discipline')
APPOINTMENT = 'edu.hr.appointment'
LEAVE_STATES = ('active', 'on_leave')
MAX_ROWS = 200


class _Caps:
    """Tập khả năng của người gọi đối với MỘT nhân sự (gộp mọi quyền phạm vi đang chọn)."""

    def __init__(self):
        self.summary = False
        self.edit_profile = self.set_leave = self.delete_profile = self.end_concurrent = False
        self.read, self.create, self.update_any = set(), set(), set()
        self.update_own, self.delete_own = set(), set()
        self.scoped_units = set()       # Bổ nhiệm chỉ-đọc theo đơn vị (người chỉ có kiêm nhiệm tại đơn vị)

    def merge(self, other):
        self.summary |= other.summary
        self.edit_profile |= other.edit_profile
        self.set_leave |= other.set_leave
        self.delete_profile |= other.delete_profile
        self.end_concurrent |= other.end_concurrent
        for name in ('read', 'create', 'update_any', 'update_own', 'delete_own', 'scoped_units'):
            getattr(self, name).update(getattr(other, name))

    @classmethod
    def for_grant(cls, kind, coverage, units):
        caps = cls()
        caps.summary = True
        if coverage == 'school':
            caps.read.update(SCHOOL_PROCESS)
            caps.create.update(SCHOOL_PROCESS)
            caps.update_own.update(SCHOOL_PROCESS)
        elif coverage == 'main':
            caps.edit_profile = caps.set_leave = True
            if kind == 'head':
                caps.delete_profile = caps.end_concurrent = True
            for model in UNIT_PROCESS:
                caps.read.add(model)
                caps.create.add(model)
                caps.update_any.add(model)
                caps.delete_own.add(model)
        else:   # 'post': chỉ có kiêm nhiệm tại đơn vị
            caps.end_concurrent = kind == 'head'
            caps.scoped_units.update(units)
        return caps


class _Access:
    """Kết quả kiểm quyền cho một nhân sự: hồ sơ, quyền đang chọn, khả năng đọc và ghi."""

    def __init__(self, employee, grants, company_id, today, entries, read, write, protection):
        self.employee, self.grants, self.company_id, self.today = employee, grants, company_id, today
        self.entries, self.read, self.write, self.protection = entries, read, write, protection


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
    def _main_versions(self, company_id, today, employee_ids=None, department_ids=None):
        """{employee_id: phiên bản công tác hiện hành}. `department_ids`: chỉ giữ người có phiên bản HIỆN HÀNH thuộc các
        đơn vị đó (Đợt H7: sơ đồ mở một đơn vị không phải đọc phiên bản của cả công ty; phiên bản mới nhất vẫn được
        chọn trên TOÀN BỘ lịch sử của người đó rồi mới lọc, nên người đã chuyển đi không bị tính nhầm)."""
        if department_ids is not None:
            self.env.flush_all()
            self.env.cr.execute("""
                SELECT cur.id FROM (
                    SELECT DISTINCT ON (v.employee_id) v.id, v.department_id
                      FROM hr_version v JOIN hr_employee e ON e.id = v.employee_id
                     WHERE e.company_id = %(company)s AND e.active AND v.active AND v.date_version <= %(today)s
                       AND (%(employees)s::int[] IS NULL OR v.employee_id = ANY(%(employees)s::int[]))
                     ORDER BY v.employee_id, v.date_version DESC, v.id DESC) cur
                 WHERE cur.department_id = ANY(%(departments)s::int[])
            """, {'company': company_id, 'today': today, 'departments': sorted(department_ids),
                  'employees': None if employee_ids is None else sorted(employee_ids)})
            versions = self.env['hr.version'].sudo().with_context({}).browse([row[0] for row in self.env.cr.fetchall()])
            versions.fetch(['employee_id', 'department_id'])
            return {version.employee_id.id: version for version in versions}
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
        user = self.env.user
        if user._edu_is_hr_admin():
            # Phụ trách nhân sự (quản trị kiêm nhóm Phụ trách, Đợt I3) chỉ có dashboard toàn trường; danh sách hồ sơ
            # vẫn do các màn hình quản trị của Odoo đảm nhiệm (các RPC theo phạm vi vẫn từ chối họ). Tài khoản chỉ
            # có nhóm Phụ trách không phải quản trị không còn vai này (đi tiếp theo quyền phạm vi, nếu có).
            return [{'id': 0, 'role': _('Phụ trách nhân sự'), 'scope': 'manager', 'department': '',
                     'units': [], 'department_id': False}]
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

    # ------------------------------------------------------------------
    # Khả năng theo vai + bảo vệ (Đợt F1). Mặc định từ chối: mọi thao tác phải qua _access().
    # ------------------------------------------------------------------
    @api.model
    def _protection(self, employee, company_id, today):
        """Ba lý do cấm GHI (đọc vẫn được): chính mình, tài khoản quản trị/HR, người đang giữ vai phạm vi."""
        user = employee.sudo().user_id
        holder = False
        if user:
            holder = bool(self.env['edu.hr.scope.grant'].sudo().with_context({}).search_count([
                ('user_id', '=', user.id), ('company_id', '=', company_id), ('active', '=', True),
                ('date_from', '<=', today), '|', ('date_to', '=', False), ('date_to', '>=', today),
            ], limit=1))
        return {
            'self': bool(user) and user.id == self.env.uid,
            'locked': self._is_protected_profile(employee),
            'holder': holder,
        }

    @api.model
    def _access(self, employee_id, grant_id=False):
        employee, grants, company_id, today = self._read_target(employee_id, grant_id)
        unit_grants = grants.filtered(lambda grant: grant.scope == 'unit')
        main = self._main_departments(company_id, today, employee.ids).get(employee.id)
        posts = self._active_posts(
            company_id, today, self._unit_ids(unit_grants, company_id), employee.ids,
        ) if unit_grants else self.env['edu.hr.concurrent.post']
        post_units = set(posts.department_id.ids)
        entries = []
        for grant in grants:
            kind = grant_kind(grant.role)
            if grant.scope == 'school':
                entries.append((grant, kind, 'school', set()))
                continue
            units = self._unit_ids(grant, company_id)
            if main and main.id in units:
                entries.append((grant, kind, 'main', units))
            elif post_units & units:
                entries.append((grant, kind, 'post', units))
        protection = self._protection(employee, company_id, today)
        read, write = _Caps(), _Caps()
        for grant, kind, coverage, units in entries:
            caps = _Caps.for_grant(kind, coverage, units)
            read.merge(caps)
            blocked = (protection['self'] or protection['locked']
                       or (protection['holder'] and kind != 'school'))
            if not blocked:
                write.merge(caps)
        return _Access(employee, grants, company_id, today, entries, read, write, protection)

    @api.model
    def _require(self, allowed, message=None):
        if not allowed:
            raise AccessError(message or _('Bạn không có quyền thực hiện thao tác này.'))

    @api.model
    def _process_spec(self, model):
        if type(model) is not str or model not in PROCESS_SPECS:
            raise AccessError(_('Loại quá trình không hợp lệ hoặc không được phép.'))
        return PROCESS_SPECS[model]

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
    def _process_capabilities(self, access):
        return [
            {'model': model, 'label': spec[0],
             'read': model in access.read.read or (model == APPOINTMENT and bool(access.read.scoped_units)),
             'create': model in access.write.create}
            for model, spec in PROCESS_SPECS.items()
            if model in access.read.read or model in access.write.create
            or (model == APPOINTMENT and access.read.scoped_units)
        ]

    @api.model
    def read_profile(self, employee_id, grant_id=False):
        access = self._access(employee_id, grant_id)
        employee, company_id, today = access.employee, access.company_id, access.today
        departments = self._main_departments(company_id, today, employee.ids)
        main_department = departments.get(employee.id, self.env['hr.department'])
        result = self._summary(employee, main_department)
        # Hồ sơ nào có thể bị xóa/kết thúc kiêm nhiệm: chỉ ở đơn vị của vai Trưởng/phó (không Thư ký)
        head_grants = access.grants.filtered(
            lambda grant: grant.scope == 'unit' and grant_kind(grant.role) == 'head')
        targets = []
        if (access.write.delete_profile or access.write.end_concurrent) and head_grants:
            targets = self._removable_assignments(
                employee, self._unit_ids(head_grants, company_id), company_id, today, main_department)
            targets = [
                item for item in targets
                if (item['kind'] == 'main' and access.write.delete_profile)
                or (item['kind'] == 'concurrent' and access.write.end_concurrent)]
        allowed = self._allowed_profile_fields(employee) if access.write.edit_profile else set()
        status_labels = dict(employee._fields['work_status']._description_selection(self.env))
        result.update(
            editable_fields=sorted(allowed), removal_targets=targets,
            can_edit_alias='alias_name' in allowed,
            work_status=employee.work_status,
            work_status_label=status_labels.get(employee.work_status, ''),
            capabilities={
                'edit_profile': access.write.edit_profile, 'set_leave': access.write.set_leave,
                'delete_profile': access.write.delete_profile,
                'end_concurrent': access.write.end_concurrent,
                'processes': self._process_capabilities(access),
            },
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
    def _lock_access(self, employee_id, grant_id):
        """Khóa quyền và hồ sơ rồi kiểm lại (tránh đổi quyền/đơn vị giữa lúc kiểm và lúc ghi)."""
        access = self._access(employee_id, grant_id)
        access.grants.filtered(lambda grant: grant.scope == 'unit').lock_for_update()
        access.employee.lock_for_update(allow_referencing=True)
        return self._access(employee_id, grant_id)

    @api.model
    def update_profile(self, employee_id, changes, grant_id=False):
        access = self._lock_access(employee_id, grant_id)
        self._require(access.write.edit_profile, _('Không có quyền sửa hồ sơ này.'))
        vals = self._profile_values(changes, self._allowed_profile_fields(access.employee))
        access.employee.with_context(edu_hr_source='scoped_profile').write(vals)
        return self.read_profile(employee_id, grant_id)

    @api.model
    def remove_profile(self, employee_id, department_id, grant_id=False):
        access = self._lock_access(employee_id, grant_id)
        employee, company_id, today = access.employee, access.company_id, access.today
        head_grants = access.grants.filtered(
            lambda grant: grant.scope == 'unit' and grant_kind(grant.role) == 'head')
        units = self._unit_ids(head_grants, company_id) if head_grants else set()
        if type(department_id) is not int or department_id not in units:
            raise AccessError(_('Không có quyền quản lý phân công tại đơn vị này.'))
        main_version = self._main_versions(company_id, today, employee.ids).get(employee.id)
        if main_version and main_version.department_id.id == department_id:
            self._require(access.write.delete_profile, _('Không có quyền xóa hồ sơ này.'))
            # Xóa mềm (không phải nghỉ việc): quyền Trưởng/phó trong đơn vị đã được kiểm tra ở trên
            # (_lock_access + đơn vị thuộc phạm vi); cổng này chỉ mở cho đúng lệnh ghi này.
            with soft_delete_approved(self.env):
                employee.with_context(edu_hr_source='scoped_profile').write({'active': False})
            return 'archived'
        self._require(access.write.end_concurrent, _('Không có quyền kết thúc kiêm nhiệm này.'))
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

    # ------------------------------------------------------------------
    # Tạm nghỉ <-> Đang công tác
    # ------------------------------------------------------------------
    @api.model
    def set_work_status(self, employee_id, status, effective_date, reason, grant_id=False):
        access = self._lock_access(employee_id, grant_id)
        self._require(access.write.set_leave, _('Không có quyền đổi trạng thái công tác của hồ sơ này.'))
        employee = access.employee
        if type(status) is not str or status not in LEAVE_STATES or employee.work_status not in LEAVE_STATES:
            raise AccessError(_('Chỉ được đổi giữa Đang công tác và Tạm nghỉ. Nghỉ việc/nghỉ hưu do Admin quyết định.'))
        if employee.work_status == status:
            raise ValidationError(_('Hồ sơ đã ở trạng thái này.'))
        date = self._parse_date(effective_date, _('Ngày hiệu lực'))
        if not date:
            raise ValidationError(_('Cần nhập ngày hiệu lực.'))
        if date > access.today:
            raise ValidationError(_('Ngày hiệu lực không được sau hôm nay.'))
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 500:
            raise ValidationError(_('Cần nhập lý do (tối đa 500 ký tự).'))
        employee.with_context(edu_hr_source='scoped_profile').write({
            'work_status': status, 'work_status_date': date, 'work_status_reason': reason.strip(),
        })
        return self.read_profile(employee_id, grant_id)

    # ------------------------------------------------------------------
    # Quá trình (7 loại, whitelist đóng)
    # ------------------------------------------------------------------
    @api.model
    def _parse_date(self, value, label):
        if value in (None, False, ''):
            return False
        if type(value) is not str or len(value) != 10:
            raise ValidationError(_('%s không hợp lệ (định dạng YYYY-MM-DD).', label))
        try:
            parsed = datetime.date.fromisoformat(value)
        except ValueError:
            raise ValidationError(_('%s không hợp lệ (định dạng YYYY-MM-DD).', label)) from None
        if not 1900 <= parsed.year <= 2100:
            raise ValidationError(_('%s nằm ngoài khoảng cho phép.', label))
        return parsed

    @api.model
    def _process_values(self, model, values, access, partial):
        """Kiểm kiểu và whitelist; trả giá trị đã chuẩn hóa. Khóa lạ -> AccessError, sai kiểu -> ValidationError."""
        spec = PROCESS_SPECS[model][1]
        if not isinstance(values, dict) or (partial and not values) or set(values) - set(spec):
            raise AccessError(_('Yêu cầu chứa trường không được phép nhập.'))
        vals = {}
        for key, value in values.items():
            kind = spec[key]
            label = key
            if kind == 'date':
                vals[key] = self._parse_date(value, label)
            elif kind == 'bool':
                if type(value) is not bool:
                    raise ValidationError(_('Trường %s phải là đúng/sai.', label))
                vals[key] = value
            elif kind == 'float':
                if value in (None, False, ''):
                    vals[key] = 0.0
                elif type(value) not in (int, float) or not 0 <= value <= 100:
                    raise ValidationError(_('Trường %s không hợp lệ.', label))
                else:
                    vals[key] = float(value)
            elif kind[0] in ('char', 'text'):
                if value in (None, False, ''):
                    vals[key] = False
                elif not isinstance(value, str) or len(value) > kind[1]:
                    raise ValidationError(_('Nội dung của trường %s không hợp lệ.', label))
                else:
                    vals[key] = value.strip() or False
            else:   # m2o
                if value in (None, False, ''):
                    vals[key] = False
                    continue
                if type(value) is not int or value < 1:
                    raise ValidationError(_('Trường %s không hợp lệ.', label))
                record = self.env[kind[1]].sudo().with_context({}).browse(value).exists()
                if not record or not record.active:
                    raise ValidationError(_('Giá trị đã chọn của trường %s không tồn tại.', label))
                if kind[1] == 'hr.department' and record.company_id.id not in (False, access.company_id):
                    raise ValidationError(_('Đơn vị không thuộc công ty hiện tại.'))
                vals[key] = record.id
        return vals

    @api.model
    def _check_appointment_department(self, model, vals, access, required):
        """Bổ nhiệm của Trưởng/phó/Thư ký phải gắn với đơn vị thuộc phạm vi của họ (Hiệu trưởng: đơn vị bất kỳ)."""
        if model != APPOINTMENT or not (required or 'department_id' in vals):
            return
        unit_grants = access.grants.filtered(lambda grant: grant.scope == 'unit')
        if not unit_grants:
            return
        if vals.get('department_id') not in self._unit_ids(unit_grants, access.company_id):
            raise AccessError(_('Bổ nhiệm phải gắn với đơn vị thuộc phạm vi của bạn.'))

    @api.model
    def _process_row(self, model, record, access):
        spec = PROCESS_SPECS[model][1]
        values, display = {}, {}
        for key, kind in spec.items():
            value = record[key]
            if kind == 'date':
                values[key] = fields.Date.to_string(value) if value else ''
            elif isinstance(kind, tuple) and kind[0] == 'm2o':
                values[key] = value.id or False
                display[key] = value.display_name or ''
            else:
                values[key] = value or ('' if isinstance(kind, tuple) else value)
        own = record.create_uid.id == self.env.uid
        full_read = model in access.read.read
        can_edit = full_read and (model in access.write.update_any or (model in access.write.update_own and own))
        can_delete = full_read and model in access.write.delete_own and own
        files = []
        if model in SCOPED_FILE_MODELS:
            files = [{'id': att.id, 'name': att.name} for att in visible_attachments(record)]
        # Tải lên theo đúng quyền sửa của F1 (và chưa đủ trần số tệp); tải xuống đi qua route riêng kiểm lại quyền.
        can_upload = bool(can_edit) and model in SCOPED_FILE_MODELS and len(files) < MAX_FILES_PER_RECORD
        return {
            'id': record.id, 'values': values, 'display': display,
            'can_edit': bool(can_edit), 'can_delete': bool(can_delete), 'own': own,
            'attachments': files, 'can_upload': can_upload,
        }

    @api.model
    def _process_model(self, model):
        return self.env[model].sudo().with_context({}, edu_hr_source='scoped_profile')

    @api.model
    def _readable_rows(self, model, access):
        if model in access.read.read:
            domain = [('employee_id', '=', access.employee.id)]
        elif model == APPOINTMENT and access.read.scoped_units:
            domain = [('employee_id', '=', access.employee.id),
                      ('department_id', 'in', sorted(access.read.scoped_units))]
        else:
            raise AccessError(_('Không có quyền xem quá trình này.'))
        return self._process_model(model).search(domain, limit=MAX_ROWS)

    @api.model
    def get_process_options(self, grant_id=False):
        """Danh sách lựa chọn (chỉ id + tên) cho form quá trình: đơn vị theo phạm vi, chức vụ đang dùng."""
        grants, company_id, _today = self._workspace_context(grant_id)
        unit_grants = grants.filtered(lambda grant: grant.scope == 'unit')
        domain = [('company_id', 'in', [False, company_id])]
        if unit_grants:
            domain = [('id', 'in', sorted(self._unit_ids(unit_grants, company_id)))]
        departments = self.env['hr.department'].sudo().with_context({}).search(domain, order='name, id')
        positions = self.env['edu.hr.position'].sudo().with_context({}).search([('active', '=', True)])
        return {
            'departments': [{'id': unit.id, 'name': unit.name} for unit in departments],
            'positions': [{'id': position.id, 'name': position.name} for position in positions],
        }

    @api.model
    def list_processes(self, employee_id, model, grant_id=False):
        self._process_spec(model)
        access = self._access(employee_id, grant_id)
        records = self._readable_rows(model, access)
        return {
            'label': PROCESS_SPECS[model][0],
            'can_create': model in access.write.create,
            'rows': [self._process_row(model, record, access) for record in records],
        }

    @api.model
    def _audit_process(self, access, model, action_label, old, new):
        employee = access.employee
        self.env['edu.hr.audit.log'].sudo().with_context({}).create({
            'employee_id': employee.id, 'employee_name': employee.name, 'staff_code': employee.staff_code,
            'action': 'write', 'source': 'scoped_profile', 'user_id': self.env.uid,
            'field_name': 'process.' + model,
            'field_label': '%s – %s' % (PROCESS_SPECS[model][0], action_label),
            'old_value': (old or '')[:1000], 'new_value': (new or '')[:1000],
        })

    @api.model
    def _summary_text(self, values):
        return '; '.join('%s=%s' % (key, value) for key, value in values.items() if value not in (False, '', None))

    @api.model
    def create_process(self, employee_id, model, values, grant_id=False):
        self._process_spec(model)
        access = self._lock_access(employee_id, grant_id)
        self._require(model in access.write.create, _('Không có quyền nhập quá trình này cho hồ sơ này.'))
        vals = self._process_values(model, values, access, partial=False)
        self._check_appointment_department(model, vals, access, required=True)
        try:
            with self.env.cr.savepoint():
                record = self._process_model(model).create({
                    **vals, 'employee_id': access.employee.id, 'company_id': access.employee.company_id.id,
                })
        except IntegrityError:
            raise ValidationError(_('Bản ghi bị trùng với bản ghi đã có.')) from None
        self._audit_process(access, model, _('Tạo'), '', self._summary_text(vals))
        return self._process_row(model, record, access)

    @api.model
    def _process_target(self, model, record_id, grant_id):
        self._process_spec(model)
        self._scope_context()     # kiểm vai trước khi chạm tới bản ghi (không tiết lộ bản ghi có tồn tại hay không)
        if type(record_id) is not int or record_id < 1:
            raise AccessError(_('Không có quyền truy cập bản ghi này.'))
        record = self._process_model(model).browse(record_id).exists()
        if not record:
            raise AccessError(_('Không có quyền truy cập bản ghi này.'))
        access = self._lock_access(record.employee_id.id, grant_id)
        return record, access

    @api.model
    def update_process(self, model, record_id, values, grant_id=False):
        record, access = self._process_target(model, record_id, grant_id)
        own = record.create_uid.id == self.env.uid
        self._require(
            model in access.read.read and (model in access.write.update_any
                                           or (model in access.write.update_own and own)),
            _('Không có quyền sửa bản ghi này.'))
        vals = self._process_values(model, values, access, partial=True)
        self._check_appointment_department(model, vals, access, required=False)
        old = {key: record[key] for key in vals}
        old_text = self._summary_text({
            key: (value.display_name if hasattr(value, 'display_name') and not isinstance(value, str) else value)
            for key, value in old.items()})
        try:
            with self.env.cr.savepoint():
                record.write(vals)
        except IntegrityError:
            raise ValidationError(_('Bản ghi bị trùng với bản ghi đã có.')) from None
        self._audit_process(access, model, _('Sửa'), old_text, self._summary_text(vals))
        return self._process_row(model, record, access)

    @api.model
    def delete_process(self, model, record_id, grant_id=False):
        record, access = self._process_target(model, record_id, grant_id)
        own = record.create_uid.id == self.env.uid
        self._require(model in access.read.read and model in access.write.delete_own and own,
                      _('Chỉ được xóa bản ghi do chính bạn nhập.'))
        spec = PROCESS_SPECS[model][1]
        old_text = self._summary_text({
            key: (record[key].display_name if isinstance(kind, tuple) and kind[0] == 'm2o' else record[key])
            for key, kind in spec.items()})
        record.unlink()
        self._audit_process(access, model, _('Xóa'), old_text, '')
        return True
