# -*- coding: utf-8 -*-
"""Dashboard ma trận vai trò (B2): dịch vụ máy chủ cho màn hình lưới nhân sự x vai trò.

Mọi hàm công khai kiểm lại quyền Ở MÁY CHỦ: chỉ Admin kiêm Phụ trách (`res.users._edu_is_hr_admin()`) đọc được; mọi tham số
từ máy khách (đơn vị, vai, trạng thái, mã nhân sự, trang) được kiểm lại, giá trị lạ bị từ chối, không tin giá trị gửi lên.

Giai đoạn "lưới chỉ đọc": hàm đọc (`get_config`, `search_rows`, `get_positions`). Thao tác ghi (tick) ở phần sau, đều đi qua
`edu.hr.role.assignment` (nguồn duy nhất của vai) nên quy tắc xung đột, số QĐ và nhật ký không bị lặp lại ở đây.

Cột Mã VTVL/Bậc của hồ sơ lấy qua `_vtvl_info` (A2 sẽ cắm vào; trước đó trả rỗng).
"""
from odoo import _, api, models
from odoo.exceptions import AccessError, UserError

from ..dates import bangkok_today
from .role_assignment import STATES
from .scope_grant import ROLE_SELECTION

MAX_LIMIT = 100
DEFAULT_LIMIT = 50
MAX_QUERY = 100

# (khóa cột, nhãn, loại)
COLUMNS = (
    ('lecturer', 'Giảng viên', 'flag'),
    ('staff', 'Chuyên viên', 'flag'),
    ('rector', 'Hiệu trưởng', 'role'),
    ('vice_rector', 'Phó Hiệu trưởng', 'role'),
    ('head_unit', 'Trưởng đơn vị', 'role'),
    ('deputy_unit', 'Phó đơn vị', 'role'),
    ('head_subject', 'Trưởng bộ môn', 'role'),
    ('deputy_subject', 'Phó bộ môn', 'role'),
    ('secretary_faculty', 'Thư ký khoa', 'role'),
)
ROLE_KEYS = [key for key, _label in ROLE_SELECTION]
ROLE_LABELS = dict(ROLE_SELECTION)


def column_of(role):
    """Vai cụ thể (head_faculty, deputy_office...) thuộc cột nào của lưới."""
    if role in ('rector', 'vice_rector', 'head_subject', 'deputy_subject', 'secretary_faculty'):
        return role
    return 'head_unit' if role.startswith('head_') else 'deputy_unit'


COLUMN_ROLES = {}
for _role in ROLE_KEYS:
    COLUMN_ROLES.setdefault(column_of(_role), []).append(_role)
MANAGER_COLUMNS = tuple(key for key, _label, kind in COLUMNS if kind == 'role')
STATE_KEYS = [key for key, _label in STATES]


class EduHrRoleMatrix(models.AbstractModel):
    _name = 'edu.hr.role.matrix'
    _description = 'Dashboard ma trận vai trò'

    # ------------------------------------------------------------------
    # Kiểm tra quyền và tham số
    # ------------------------------------------------------------------
    @api.model
    def _edu_check_access(self):
        """Chỉ Admin kiêm Phụ trách. Gọi ở ĐẦU mọi hàm công khai; `env.su` (mã máy chủ, test nền) được bỏ qua."""
        if self.env.su:
            return
        if not self.env.user._edu_is_hr_admin():
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự được mở ma trận vai trò.'))

    @api.model
    def _edu_int(self, value, name, default=None, minimum=None, maximum=None):
        if value is None:
            return default
        if isinstance(value, bool) or not isinstance(value, int):
            raise UserError(_('Tham số "%s" không hợp lệ.', name))
        if minimum is not None and value < minimum:
            raise UserError(_('Tham số "%s" không hợp lệ.', name))
        return min(value, maximum) if maximum is not None else value

    @api.model
    def _edu_unit(self, unit_id):
        """Đơn vị do máy khách chọn: phải tồn tại, còn hoạt động, thuộc công ty đang làm việc."""
        if unit_id is None or unit_id is False:
            return self.env['hr.department']
        unit_id = self._edu_int(unit_id, 'unit_id', minimum=1)
        unit = self.env['hr.department'].sudo().with_context(active_test=False).browse(unit_id).exists()
        if not unit or unit.company_id.id not in self.env.companies.ids:
            raise UserError(_('Đơn vị không hợp lệ.'))
        return unit

    @api.model
    def _edu_filters(self, filters):
        filters = {} if filters is None else filters
        if not isinstance(filters, dict):
            raise UserError(_('Bộ lọc không hợp lệ.'))
        unknown = set(filters) - {'query', 'unit_id', 'role', 'state', 'group_by_unit'}
        if unknown:
            raise UserError(_('Bộ lọc không hợp lệ.'))
        query = filters.get('query') or ''
        if not isinstance(query, str):
            raise UserError(_('Bộ lọc không hợp lệ.'))
        role = filters.get('role') or ''
        if role and role not in {key for key, _label, _kind in COLUMNS} | set(ROLE_KEYS) | {'none'}:
            raise UserError(_('Vai trò lọc không hợp lệ.'))
        state = filters.get('state') or ''
        if state and state not in STATE_KEYS:
            raise UserError(_('Trạng thái lọc không hợp lệ.'))
        return {
            'query': query.strip()[:MAX_QUERY],
            'unit': self._edu_unit(filters.get('unit_id')),
            'role': role,
            'state': state,
            'group_by_unit': bool(filters.get('group_by_unit')),
        }

    # ------------------------------------------------------------------
    # Cấu hình và danh mục
    # ------------------------------------------------------------------
    @api.model
    def get_config(self):
        self._edu_check_access()
        units = self.env['hr.department'].sudo().search(
            [('company_id', 'in', self.env.companies.ids)], order='name, id')
        return {
            'columns': [{'key': key, 'label': label, 'kind': kind} for key, label, kind in COLUMNS],
            'states': [{'key': key, 'label': label} for key, label in STATES],
            'roles': [{'key': key, 'label': ROLE_LABELS[key]} for key in ROLE_KEYS],
            'units': [{'id': unit.id, 'name': unit.name, 'code': unit.unit_code or '',
                       'type': unit.unit_type_id.name or '', 'path': unit.complete_name or unit.name}
                      for unit in units],
            'limit': {'default': DEFAULT_LIMIT, 'max': MAX_LIMIT},
        }

    @api.model
    def get_positions(self):
        """Đủ 22 chức danh quản lý (kèm mã QL) và đơn vị áp dụng; Thư ký khoa không có mã QL nên ở cuối, không tự đặt mã."""
        self._edu_check_access()
        Position = self.env['edu.hr.position'].sudo()
        types = self.env['edu.hr.unit.type'].sudo().search([])
        departments = self.env['hr.department'].sudo().search([
            ('company_id', 'in', self.env.companies.ids),
            '|', ('head_position_id', '!=', False), ('deputy_position_id', '!=', False)])
        rows = []
        for position in Position.search([('vtvl_id', '!=', False)]).sorted(lambda pos: pos.vtvl_id.code):
            applies = [kind.name for kind in types if position in (kind.head_position_id | kind.deputy_position_id)]
            exceptions = [dep.name for dep in departments
                          if position in (dep.head_position_id | dep.deputy_position_id)
                          and position not in (dep.unit_type_id.head_position_id | dep.unit_type_id.deputy_position_id)]
            rows.append({'id': position.id, 'code': position.vtvl_id.code, 'name': position.name,
                         'vtvl_name': position.vtvl_id.title or position.vtvl_id.name,
                         'applies_to': applies, 'exceptions': exceptions})
        secretary = self.env.ref('edu_hr.position_thu_ky_khoa', raise_if_not_found=False)
        if secretary:
            rows.append({'id': secretary.id, 'code': '', 'name': secretary.name, 'vtvl_name': '',
                         'applies_to': ['Khoa'], 'exceptions': []})
        return rows

    # ------------------------------------------------------------------
    # Lưới
    # ------------------------------------------------------------------
    @api.model
    def _vtvl_info(self, employees):
        """{employee_id: {'code', 'grade'}}. A2 (VTVL và bậc trên hồ sơ) sẽ cắm vào đây; chưa có thì rỗng."""
        if 'vtvl_id' not in self.env['hr.employee']._fields:
            return {}
        info = {}
        for employee in employees:
            vtvl = employee.vtvl_id
            if vtvl:
                info[employee.id] = {'code': vtvl.code, 'grade': employee.grade_id.name if 'grade_id' in employee._fields
                                     and employee.grade_id else ''}
        return info

    @api.model
    def _edu_state_assignments(self, domain_extra, state):
        """Vai trò khớp bộ lọc vai/trạng thái. Trạng thái `waiting`/`suspended` phụ thuộc tài khoản nên lọc bằng Python
        trên tập vai đã thu hẹp (số vai nhỏ so với số hồ sơ)."""
        assignments = self.env['edu.hr.role.assignment'].sudo().search(domain_extra)
        if state:
            assignments = assignments.filtered(lambda rec: rec.state == state)
        return assignments

    @api.model
    def _edu_employee_domain(self, filters):
        today = bangkok_today(self.env)
        domain = [('active', '=', True), ('company_id', 'in', self.env.companies.ids)]
        query = filters['query']
        if query:
            domain += ['|', ('name', 'ilike', query), ('staff_code', 'ilike', query)]
        if filters['unit']:
            domain.append(('department_id', 'child_of', filters['unit'].id))
        role, state = filters['role'], filters['state']
        Assignment = self.env['edu.hr.role.assignment'].sudo()
        if role in ('lecturer', 'staff'):
            domain.append(('is_lecturer' if role == 'lecturer' else 'is_staff', '=', True))
        elif role == 'none':
            held = self._edu_state_assignments([('active', '=', True)], '').filtered(lambda rec: rec.state != 'ended')
            grants = self.env['edu.hr.scope.grant'].sudo().search([
                ('active', '=', True), '|', ('date_to', '=', False), ('date_to', '>=', today)])
            domain.append(('id', 'not in', held.employee_id.ids))
            domain.append(('user_id', 'not in', grants.user_id.ids))
        elif role or state:
            roles = COLUMN_ROLES.get(role) or ([role] if role else [])
            extra = [('role', 'in', roles)] if roles else []
            matched = self._edu_state_assignments(extra, state)
            domain.append(('id', 'in', matched.employee_id.ids))
        return domain

    @api.model
    def search_rows(self, filters=None, page=1, limit=DEFAULT_LIMIT):
        self._edu_check_access()
        filters = self._edu_filters(filters)
        page = self._edu_int(page, 'page', default=1, minimum=1)
        limit = self._edu_int(limit, 'limit', default=DEFAULT_LIMIT, minimum=1, maximum=MAX_LIMIT)
        Employee = self.env['hr.employee'].sudo().with_context(active_test=True)
        domain = self._edu_employee_domain(filters)
        total = Employee.search_count(domain)
        pages = max(1, -(-total // limit))
        page = min(page, pages)
        order = 'department_id, name, id' if filters['group_by_unit'] else 'name, id'
        employees = Employee.search(domain, order=order, offset=(page - 1) * limit, limit=limit)
        return {
            'rows': self._edu_build_rows(employees),
            'total': total, 'page': page, 'pages': pages, 'limit': limit,
            'group_by_unit': filters['group_by_unit'],
        }

    @api.model
    def _edu_build_rows(self, employees):
        today = bangkok_today(self.env)
        Assignment = self.env['edu.hr.role.assignment'].sudo()
        Grant = self.env['edu.hr.scope.grant'].sudo()
        # Đọc trước theo lô để số truy vấn không phụ thuộc số đơn vị khác nhau trên trang.
        employees.fetch(['name', 'staff_code', 'department_id', 'is_lecturer', 'is_staff', 'user_id'])
        (employees.department_id | employees.department_id.parent_id).fetch(['name', 'parent_id', 'unit_type_id'])
        assignments = Assignment.search([('employee_id', 'in', employees.ids), ('active', '=', True)])
        by_employee = {}
        for rec in assignments.sorted(lambda r: (r.date_from, r.id)):
            by_employee.setdefault(rec.employee_id.id, []).append(rec)
        taken = assignments.grant_id
        grants = Grant.search([
            ('user_id', 'in', employees.user_id.ids), ('active', '=', True),
            '|', ('date_to', '=', False), ('date_to', '>=', today)]) - taken
        grants_by_user = {}
        for grant in grants:
            grants_by_user.setdefault(grant.user_id.id, []).append(grant)
        posts = self.env['edu.hr.concurrent.post'].sudo().search([
            ('employee_id', 'in', employees.ids), ('state', 'in', ('pending', 'running'))])
        posts_by_employee = {}
        for post in posts:
            posts_by_employee.setdefault(post.employee_id.id, []).append(post)
        vtvl = self._vtvl_info(employees)
        rows = []
        for employee in employees:
            chips = [self._edu_chip(rec) for rec in by_employee.get(employee.id, [])]
            chips += [self._edu_grant_chip(grant) for grant in grants_by_user.get(employee.user_id.id, [])]
            unit, subject = self._edu_unit_names(employee.department_id)
            info = vtvl.get(employee.id) or {}
            rows.append({
                'id': employee.id, 'name': employee.name, 'staff_code': employee.staff_code or '',
                'unit_id': employee.department_id.id or False, 'unit': unit, 'subject': subject,
                'vtvl_code': info.get('code', ''), 'grade': info.get('grade', ''),
                'is_lecturer': bool(employee.is_lecturer), 'is_staff': bool(employee.is_staff),
                'has_account': bool(employee.user_id),
                'chips': chips,
                'concurrent': [{'id': post.id, 'unit': post.department_id.name,
                                'title': post.position_id.name or post.position_title or '',
                                'state': post.state, 'date_from': str(post.date_from),
                                'date_to': str(post.date_to) if post.date_to else ''}
                               for post in posts_by_employee.get(employee.id, [])],
            })
        return rows

    @api.model
    def _edu_unit_names(self, department):
        """(đơn vị, bộ môn): Bộ môn thì đơn vị là khoa/viện cha, bộ môn là chính nó."""
        if not department:
            return '', ''
        if department.unit_type_id == self.env.ref('edu_hr.unit_type_bo_mon') and department.parent_id:
            return department.parent_id.name, department.name
        return department.name, ''

    @api.model
    def _edu_title(self, role, unit, position):
        code = position.vtvl_id.code if position and position.vtvl_id else ''
        name = position.name if position else ROLE_LABELS.get(role, '')
        return '%s · %s' % (name, code) if code else name

    @api.model
    def _edu_chip(self, rec):
        return {
            'kind': 'assignment', 'id': rec.id, 'role': rec.role, 'column': column_of(rec.role),
            'unit_id': rec.department_id.id or False, 'unit': rec.department_id.name or '',
            'title': self._edu_title(rec.role, rec.department_id, rec.position_id),
            'code': rec.vtvl_code or '', 'state': rec.state, 'source': rec.source,
            'date_from': str(rec.date_from), 'date_to': str(rec.date_to) if rec.date_to else '',
            'decision_no': rec.decision_no or '', 'warning': rec.warning or '',
        }

    @api.model
    def _edu_grant_chip(self, grant):
        """Quyền cấp tay (không qua Vai trò nhân sự): chỉ đọc, hiện để Admin thấy đủ và xử lý ở màn "Quyền truy cập hồ sơ"."""
        assignment = self.env['edu.hr.role.assignment']
        position = assignment._position_for(grant.role, grant.department_id)
        state = {'effective': 'effective', 'pending': 'pending', 'suspended': 'suspended'}.get(
            grant.effective_state, 'ended')
        return {
            'kind': 'grant', 'id': grant.id, 'role': grant.role, 'column': column_of(grant.role),
            'unit_id': grant.department_id.id or False, 'unit': grant.department_id.name or '',
            'title': self._edu_title(grant.role, grant.department_id, position),
            'code': position.vtvl_id.code if position and position.vtvl_id else '',
            'state': state, 'source': 'grant', 'date_from': str(grant.date_from),
            'date_to': str(grant.date_to) if grant.date_to else '', 'decision_no': '', 'warning': '',
        }
