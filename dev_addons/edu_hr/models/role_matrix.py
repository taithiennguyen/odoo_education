# -*- coding: utf-8 -*-
"""Dashboard ma trận phân quyền (B2): dịch vụ máy chủ cho màn hình lưới nhân sự x vai trò.

Mọi hàm công khai kiểm lại quyền Ở MÁY CHỦ: chỉ Admin kiêm Phụ trách (`res.users._edu_is_hr_admin()`) đọc được; mọi tham số
từ máy khách (đơn vị, vai, trạng thái, mã nhân sự, trang) được kiểm lại, giá trị lạ bị từ chối, không tin giá trị gửi lên.

Hàm đọc: `get_config`, `search_rows`, `get_positions`. Hàm ghi (tick): `prepare_assign`/`confirm_assign`,
`prepare_end`/`confirm_end`. (`set_flag` luôn từ chối từ đợt 2.21: hai cột Giảng viên/Chuyên viên chỉ đọc.) Mọi thao tác ghi vai đi qua `edu.hr.role.assignment` (nguồn duy nhất của vai) nên quy tắc
xung đột, số QĐ, nhật ký không bị lặp lại ở đây; máy chủ tự suy ra vai từ (cột, đơn vị), không nhận khóa `role` từ máy khách.

Cột Mã VTVL/Bậc của hồ sơ lấy qua `_vtvl_info` (A2 sẽ cắm vào; trước đó trả rỗng).
"""
from datetime import datetime

from odoo import _, api, models
from odoo.exceptions import AccessError, UserError

from ..dates import bangkok_today
from .hr_employee import DEPARTURE_STATES
from .role_assignment import STATES, WARN_MORE_THAN, is_single_holder
from .role_capabilities import capability_table
from .scope_grant import ROLE_SELECTION, ROLE_UNIT_TYPES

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
    _description = 'Dashboard ma trận phân quyền'

    # ------------------------------------------------------------------
    # Kiểm tra quyền và tham số
    # ------------------------------------------------------------------
    @api.model
    def _edu_check_access(self):
        """Chỉ Admin kiêm Phụ trách. Gọi ở ĐẦU mọi hàm công khai; `env.su` (mã máy chủ, test nền) được bỏ qua."""
        if self.env.su:
            return
        if not self.env.user._edu_is_hr_admin():
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự được mở ma trận phân quyền.'))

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

    @api.model
    def get_capabilities(self):
        """Bảng quyền theo vai (chức năng × vai trò). Các ô tính từ đúng hàm máy chủ dùng để phân quyền, xem `role_capabilities`."""
        self._edu_check_access()
        return capability_table()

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
    def _edu_revocation_items(self, assignments, grants):
        """Danh sách vai sẽ bị thu hồi để HIỆN TRƯỚC trên form xác nhận (và báo lại sau khi lưu)."""
        items = []
        for rec in assignments:
            name = rec.position_id.name or ROLE_LABELS.get(rec.role, rec.role)
            source = {'transfer': _('điều chuyển'), 'import': _('nhập Excel')}.get(rec.source, _('ma trận'))
            items.append({'kind': 'assignment', 'id': rec.id, 'role': rec.role, 'source': rec.source,
                          'unit': rec.department_id.name or '', 'title': name,
                          'text': '%s · %s' % (name, rec.department_id.name or _('toàn trường')),
                          'source_label': source, 'date_from': str(rec.date_from)})
        for grant in grants:
            position = self.env['edu.hr.role.assignment']._position_for(grant.role, grant.department_id)
            name = position.name or ROLE_LABELS.get(grant.role, grant.role)
            items.append({'kind': 'grant', 'id': grant.id, 'role': grant.role, 'source': 'grant',
                          'unit': grant.department_id.name or '', 'title': name,
                          'text': '%s · %s' % (name, grant.department_id.name or _('toàn trường')),
                          'source_label': _('cấp tay'), 'date_from': str(grant.date_from)})
        return items

    @api.model
    def _edu_chip(self, rec):
        return {
            'kind': 'assignment', 'id': rec.id, 'role': rec.role, 'column': column_of(rec.role),
            'unit_id': rec.department_id.id or False, 'unit': rec.department_id.name or '',
            'title': self._edu_title(rec.role, rec.department_id, rec.position_id),
            'code': rec.vtvl_code or '', 'state': rec.state, 'source': rec.source,
            'date_from': str(rec.date_from), 'date_to': str(rec.date_to) if rec.date_to else '',
            'decision_no': rec.decision_no or '', 'warning': rec.warning or '',
            'can_cancel': not rec._edu_cancel_problem(),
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
            'date_to': str(grant.date_to) if grant.date_to else '', 'decision_no': '', 'warning': '', 'can_cancel': False,
        }


    # ------------------------------------------------------------------
    # Thao tác ghi (tick). Mỗi hàm: kiểm quyền -> kiểm lại mọi tham số -> gọi `edu.hr.role.assignment`.
    # ------------------------------------------------------------------
    UNIT_COLUMNS = ('head_unit', 'deputy_unit', 'head_subject', 'deputy_subject', 'secretary_faculty')
    SCHOOL_COLUMNS = ('rector', 'vice_rector')
    ASSIGN_KEYS = frozenset({'employee_id', 'column', 'unit_id', 'decision_no', 'date_from', 'date_to', 'end_decision_no',
                             'replace', 'replace_end_decision_no'})

    @api.model
    def _edu_employee(self, employee_id):
        """Nhân sự do máy khách chỉ định: phải tồn tại, còn đang công tác, thuộc công ty đang làm việc."""
        employee_id = self._edu_int(employee_id, 'employee_id', minimum=1)
        employee = self.env['hr.employee'].sudo().browse(employee_id or 0).exists()
        if not employee or employee.company_id.id not in self.env.companies.ids or not employee.active:
            raise UserError(_('Nhân sự không hợp lệ.'))
        if employee.work_status in DEPARTURE_STATES:
            raise UserError(_('Không cấp vai cho nhân sự đã nghỉ việc/nghỉ hưu.'))
        return employee

    @api.model
    def _edu_date(self, value, name, required=False):
        if value in (None, False, ''):
            if required:
                raise UserError(_('Cần nhập "%s".', name))
            return False
        if not isinstance(value, str):
            raise UserError(_('Ngày "%s" không hợp lệ.', name))
        try:
            return datetime.strptime(value, '%Y-%m-%d').date()
        except ValueError:
            raise UserError(_('Ngày "%s" không hợp lệ.', name)) from None

    @api.model
    def _edu_text(self, value, name):
        if value in (None, False):
            return ''
        if not isinstance(value, str) or len(value) > 200:
            raise UserError(_('Giá trị "%s" không hợp lệ.', name))
        return value.strip()

    @api.model
    def _edu_column(self, column):
        if column not in self.UNIT_COLUMNS + self.SCHOOL_COLUMNS:
            raise UserError(_('Cột vai trò không hợp lệ.'))
        return column

    @api.model
    def _edu_units_for(self, column):
        """Đơn vị chọn được cho cột: đúng loại đơn vị của các vai trong cột, còn hoạt động, đúng công ty."""
        if column in self.SCHOOL_COLUMNS:
            return self.env['hr.department']
        kinds = {ROLE_UNIT_TYPES[role] for role in COLUMN_ROLES[column]}
        types = self.env['edu.hr.unit.type'].browse([self.env.ref('edu_hr.unit_type_' + kind).id for kind in kinds])
        return self.env['hr.department'].sudo().search([
            ('company_id', 'in', self.env.companies.ids), ('unit_type_id', 'in', types.ids)], order='name, id')

    @api.model
    def _edu_role_for_column(self, column, unit):
        """Vai cụ thể từ (cột, đơn vị); máy khách KHÔNG được gửi khóa vai. Lệch loại đơn vị thì từ chối."""
        if column in self.SCHOOL_COLUMNS:
            if unit:
                raise UserError(_('Vai Hiệu trưởng/Phó Hiệu trưởng là toàn trường, không chọn đơn vị.'))
            return column
        if not unit:
            raise UserError(_('Chọn đơn vị áp dụng cho vai này.'))
        if not unit.active or unit.company_id.id not in self.env.companies.ids:
            raise UserError(_('Đơn vị không hợp lệ.'))
        for role in COLUMN_ROLES[column]:
            if self.env.ref('edu_hr.unit_type_' + ROLE_UNIT_TYPES[role]) == unit.unit_type_id:
                return role
        raise UserError(_('Đơn vị "%(unit)s" (loại %(type)s) không dùng được cho cột này.',
                          unit=unit.name, type=unit.unit_type_id.name or '-'))

    @api.model
    def _edu_suggest_unit(self, employee, column):
        """Đơn vị gợi ý theo đơn vị công tác chính: Bộ môn thì Trưởng/Phó đơn vị là khoa cha, Trưởng/Phó bộ môn là chính nó."""
        department = employee.department_id
        candidates = self._edu_units_for(column)
        if column == 'head_unit' or column == 'deputy_unit' or column == 'secretary_faculty':
            for option in (department, department.parent_id):
                if option and option in candidates:
                    return option
            return self.env['hr.department']
        return department if department in candidates else self.env['hr.department']

    @api.model
    def _edu_holder_info(self, rec):
        return {'assignment_id': rec.id, 'name': rec.employee_id.name, 'staff_code': rec.employee_id.staff_code or '',
                'date_from': str(rec.date_from), 'date_to': str(rec.date_to) if rec.date_to else '',
                'decision_no': rec.decision_no or '', 'state': rec.state}

    @api.model
    def prepare_assign(self, employee_id, column, unit_id=None, date_from=None):
        """Dữ liệu cho form xác nhận khi tick một vai: đơn vị chọn được, chức danh + mã QL, người đang giữ chức vụ một người."""
        self._edu_check_access()
        employee = self._edu_employee(employee_id)
        column = self._edu_column(column)
        units = self._edu_units_for(column)
        unit = self._edu_unit(unit_id) if unit_id else self._edu_suggest_unit(employee, column)
        if unit and unit not in units and column not in self.SCHOOL_COLUMNS:
            raise UserError(_('Đơn vị "%s" không dùng được cho cột này.', unit.name))
        today = bangkok_today(self.env)
        day = self._edu_date(date_from, 'Ngày hiệu lực') or today
        Assignment = self.env['edu.hr.role.assignment']
        role = self._edu_role_for_column(column, unit if column in self.UNIT_COLUMNS else self.env['hr.department']) \
            if (unit or column in self.SCHOOL_COLUMNS) else False
        position = Assignment._position_for(role, unit) if role else self.env['edu.hr.position']
        holders = Assignment._edu_current_holders(role, unit.id if unit else False, today) if role and is_single_holder(role) \
            else Assignment.browse()
        revoked = self._edu_revocation_items(*Assignment._edu_revocations(
            employee, role, unit.id if unit else False, day)) if role else []
        # Cảnh báo (không chặn) ngay ở form, trước khi lưu: vai nhiều người (Phó, Thư ký khoa) sẽ vượt mức khuyến nghị.
        warning = ''
        if role and not is_single_holder(role):
            others = Assignment._edu_current_holders(role, unit.id if unit else False, day).filtered(
                lambda rec: rec.employee_id != employee)
            if len(others) + 1 > WARN_MORE_THAN:
                warning = _('Sau khi lưu, đơn vị sẽ có %(count)s người cùng giữ vai này (khuyến nghị tối đa %(max)s). '
                            'Vẫn lưu được; hãy kiểm tra lại cho chắc.', count=len(others) + 1, max=WARN_MORE_THAN)
        return {
            'employee': {'id': employee.id, 'name': employee.name, 'staff_code': employee.staff_code or ''},
            'column': column, 'label': dict((key, label) for key, label, _kind in COLUMNS)[column],
            'needs_unit': column in self.UNIT_COLUMNS,
            'units': [{'id': item.id, 'name': item.name, 'type': item.unit_type_id.name or ''} for item in units],
            'unit_id': unit.id if unit else False,
            'role': role or '', 'single_holder': bool(role and is_single_holder(role)),
            'title': self._edu_title(role, unit, position) if role else '',
            'code': position.vtvl_id.code if position and position.vtvl_id else '',
            'holders': [self._edu_holder_info(rec) for rec in holders],
            'revocations': revoked,
            'warning': warning,
            'date_from': str(day),
        }

    @api.model
    def confirm_assign(self, values):
        """Ghi vai sau khi Admin xác nhận. Chức vụ một người đã có người giữ: trả `conflict` (KHÔNG ghi) cho tới khi máy khách
        gửi lại `replace=True`; khi đó thay người trong MỘT transaction."""
        self._edu_check_access()
        if not isinstance(values, dict) or set(values) - self.ASSIGN_KEYS:
            raise UserError(_('Dữ liệu cấp vai không hợp lệ.'))
        employee = self._edu_employee(values.get('employee_id'))
        column = self._edu_column(values.get('column'))
        unit = self._edu_unit(values.get('unit_id')) if values.get('unit_id') else self.env['hr.department']
        role = self._edu_role_for_column(column, unit)
        decision_no = self._edu_text(values.get('decision_no'), 'Số quyết định')
        if not decision_no:
            raise UserError(_('Số quyết định là bắt buộc khi cấp vai quản lý.'))
        date_from = self._edu_date(values.get('date_from'), 'Ngày hiệu lực', required=True)
        date_to = self._edu_date(values.get('date_to'), 'Ngày kết thúc')
        end_no = self._edu_text(values.get('end_decision_no'), 'Số quyết định miễn nhiệm')
        if date_to and not end_no:
            raise UserError(_('Có ngày kết thúc thì phải có số quyết định miễn nhiệm.'))
        if end_no and not date_to:
            raise UserError(_('Có số quyết định miễn nhiệm thì phải có ngày kết thúc.'))
        replace = values.get('replace', False)
        if not isinstance(replace, bool):
            raise UserError(_('Dữ liệu cấp vai không hợp lệ.'))
        Assignment = self.env['edu.hr.role.assignment']
        create_vals = {
            'employee_id': employee.id, 'role': role, 'department_id': unit.id or False, 'decision_no': decision_no,
            'date_from': date_from, 'date_to': date_to or False, 'end_decision_no': end_no or False,
        }
        holders = Assignment._edu_current_holders(role, unit.id, date_from) if is_single_holder(role) else Assignment.browse()
        if holders and not replace:
            return {'status': 'conflict', 'holders': [self._edu_holder_info(rec) for rec in holders]}
        replaced = self.env['hr.employee']
        revoked = self._edu_revocation_items(*Assignment._edu_revocations(employee, role, unit.id, date_from))
        replace_no = None
        if holders:
            replaced = holders.mapped('employee_id') - employee
            replace_no = self._edu_text(values.get('replace_end_decision_no'), 'Số quyết định miễn nhiệm người cũ') or None
        record = Assignment._edu_assign(create_vals, replace=bool(holders), end_decision_no=replace_no)
        return {
            'status': 'ok', 'assignment_id': record.id, 'revoked': revoked, 'row': self._edu_row(employee), 'warning': record.warning or '',
            'other_rows': [self._edu_row(other) for other in replaced],
        }

    @api.model
    def _edu_assignment(self, assignment_id):
        assignment_id = self._edu_int(assignment_id, 'assignment_id', minimum=1)
        record = self.env['edu.hr.role.assignment'].sudo().browse(assignment_id or 0).exists()
        if not record or not record.active or record.company_id.id not in self.env.companies.ids:
            raise UserError(_('Vai trò không hợp lệ.'))
        if record.state == 'ended':
            raise UserError(_('Vai này đã kết thúc.'))
        return record

    @api.model
    def prepare_end(self, assignment_id):
        self._edu_check_access()
        record = self._edu_assignment(assignment_id)
        return {'assignment': self._edu_chip(record),
                'employee': {'id': record.employee_id.id, 'name': record.employee_id.name,
                             'staff_code': record.employee_id.staff_code or ''},
                'date_to': str(max(bangkok_today(self.env), record.date_from))}

    @api.model
    def confirm_end(self, assignment_id, date_to, end_decision_no):
        """Bỏ tick = kết thúc vai: bắt buộc ngày kết thúc và số quyết định miễn nhiệm; không xóa lịch sử, không đụng VTVL/bậc."""
        self._edu_check_access()
        record = self._edu_assignment(assignment_id)
        day = self._edu_date(date_to, 'Ngày kết thúc', required=True)
        number = self._edu_text(end_decision_no, 'Số quyết định miễn nhiệm')
        if not number:
            raise UserError(_('Số quyết định miễn nhiệm là bắt buộc khi kết thúc vai.'))
        self.env['edu.hr.role.assignment'].browse(record.id).action_end(day, number)
        return {'status': 'ok', 'row': self._edu_row(record.employee_id)}

    @api.model
    def prepare_cancel(self, assignment_id):
        """Form "Hủy vai nhập nhầm": chỉ mở được khi vai còn trong 24 giờ và chưa bị sửa gì khác."""
        self._edu_check_access()
        record = self._edu_assignment(assignment_id)
        problem = record._edu_cancel_problem()
        if problem:
            raise UserError(problem)
        return {'assignment': self._edu_chip(record),
                'employee': {'id': record.employee_id.id, 'name': record.employee_id.name,
                             'staff_code': record.employee_id.staff_code or ''}}

    @api.model
    def confirm_cancel(self, assignment_id, reason):
        """Hủy vai nhập nhầm: lý do bắt buộc; máy chủ kiểm lại quyền, vai và cửa sổ 24 giờ (không tin máy khách)."""
        self._edu_check_access()
        record = self._edu_assignment(assignment_id)
        text = self._edu_text(reason, 'Lý do')
        if not text:
            raise UserError(_('Lý do hủy là bắt buộc.'))
        self.env['edu.hr.role.assignment'].browse(record.id).action_cancel_mistaken(text)
        return {'status': 'ok', 'row': self._edu_row(record.employee_id)}

    # ------------------------------------------------------------------
    # Lịch sử vai trò của một người (chỉ đọc)
    # ------------------------------------------------------------------
    HISTORY_LIMIT = 200

    @api.model
    def _edu_history_outcome(self, rec, events):
        """Kết cục của một vai để hiện trên lịch sử: lý do lấy từ chính nhật ký (không suy đoán)."""
        cancel, revoke = _('Vai trò nhân sự (hủy nhập nhầm)'), _('Vai trò nhân sự (thu hồi do cấp vai quản lý mới cùng đơn vị)')
        for event in reversed(events):
            if event['label'] == cancel:
                return 'cancelled', event['new']
            if event['label'] == revoke:
                return 'revoked', _('Thu hồi khi cấp vai quản lý mới cùng đơn vị: kết thúc ngày %(day)s, QĐ %(decision)s',
                                    day=rec.date_to or '', decision=rec.end_decision_no or '')
        if not rec.active:
            return 'cancelled', ''
        if rec.date_to:                                                   # đã có ngày kết thúc (có thể là hôm nay hoặc sau này)
            return 'ended', ''
        return 'running', ''

    @api.model
    def _edu_history_events(self, employee, field_names):
        logs = self.env['edu.hr.audit.log'].sudo().search([
            ('employee_id', '=', employee.id), ('source', '=', 'role_assignment'),
            ('field_name', 'in', list(field_names))], order='id')
        by_name = {}
        for log in logs:
            by_name.setdefault(log.field_name, []).append({
                'label': log.field_label or '', 'old': log.old_value or '', 'new': log.new_value or '',
                'user': log.user_id.name or '', 'at': str(log.create_date or '')[:16],
                'effective_date': str(log.effective_date) if log.effective_date else ''})
        return by_name

    @api.model
    def get_history(self, employee_id):
        """Mọi vai quản lý của một người, kể cả đã kết thúc, đã lưu trữ (hủy nhập nhầm), bị thu hồi do quy tắc một vai quản lý
        mỗi đơn vị, và vai cấp tay. Chỉ đọc; mỗi vai kèm các dòng nhật ký (ai, khi nào, trước/sau, lý do)."""
        self._edu_check_access()
        employee = self._edu_employee(employee_id)
        assignments = self.env['edu.hr.role.assignment'].sudo().with_context(active_test=False).search([
            ('employee_id', '=', employee.id), ('company_id', 'in', self.env.companies.ids)])
        grants = self.env['edu.hr.scope.grant'].sudo().with_context(active_test=False)
        if employee.user_id:
            grants = grants.search([('user_id', '=', employee.user_id.id)]) - assignments.grant_id
        names = ['role_assignment:%d' % rec.id for rec in assignments]
        names += ['role_assignment:revoke:grant:%d' % grant.id for grant in grants]
        events = self._edu_history_events(employee, names)
        source_labels = {'matrix': _('Ma trận phân quyền'), 'transfer': _('Điều chuyển'), 'import': _('Nhập Excel'),
                         'grant': _('Cấp tay')}
        items = []
        for rec in assignments:
            evs = events.get('role_assignment:%d' % rec.id, [])
            outcome, reason = self._edu_history_outcome(rec, evs)
            chip = self._edu_chip(rec)
            items.append({
                'kind': 'assignment', 'id': rec.id, 'role': rec.role, 'column': chip['column'],
                'title': chip['title'], 'unit': rec.department_id.name or _('Toàn trường'), 'code': rec.vtvl_code or '',
                'date_from': str(rec.date_from), 'date_to': str(rec.date_to) if rec.date_to else '',
                'decision_no': rec.decision_no or '', 'end_decision_no': rec.end_decision_no or '',
                'source': rec.source, 'source_label': source_labels.get(rec.source, rec.source),
                'state': rec.state, 'archived': not rec.active, 'outcome': outcome, 'reason': reason, 'events': evs})
        for grant in grants:
            evs = events.get('role_assignment:revoke:grant:%d' % grant.id, [])
            chip = self._edu_grant_chip(grant)
            revoked = bool(evs)
            items.append({
                'kind': 'grant', 'id': grant.id, 'role': grant.role, 'column': chip['column'],
                'title': chip['title'], 'unit': grant.department_id.name or _('Toàn trường'), 'code': chip['code'],
                'date_from': chip['date_from'], 'date_to': chip['date_to'], 'decision_no': '', 'end_decision_no': '',
                'source': 'grant', 'source_label': source_labels['grant'], 'state': chip['state'],
                'archived': not grant.active, 'outcome': 'revoked' if revoked else ('running' if grant.active and chip['state'] != 'ended' else 'ended'),
                'reason': evs[-1]['new'] if revoked else '', 'events': evs})
        items.sort(key=lambda item: (item['date_from'], item['kind'] == 'assignment', item['id']), reverse=True)
        return {'employee': {'id': employee.id, 'name': employee.name, 'staff_code': employee.staff_code or ''},
                'items': items[:self.HISTORY_LIMIT], 'total': len(items)}

    @api.model
    def set_flag(self, employee_id, flag, value):
        """Từ đợt 2.21 (P2) hai cột Giảng viên/Chuyên viên của Ma trận CHỈ ĐỌC: hàm này luôn từ chối.

        Vẫn kiểm quyền trước (người không đủ quyền nhận AccessError như mọi hàm khác của dịch vụ), rồi từ chối kèm hướng dẫn,
        không đọc và không ghi hồ sơ nào. Giữ hàm (thay vì xóa) để máy khách cũ chưa tải lại trang nhận lời giải thích.
        Loại nhân sự gốc sửa ở form hồ sơ hoặc nhập Excel; chuyên viên kiêm nhiệm tạo ở menu Kiêm nhiệm hoặc sheet "Vai và kiêm nhiệm".
        """
        self._edu_check_access()
        raise UserError(_(
            'Loại nhân sự (Giảng viên/Chuyên viên) không sửa được trên Ma trận. Hãy sửa ở form hồ sơ nhân sự hoặc nhập Excel; '
            'muốn một giảng viên kiêm nhiệm chuyên viên thì tạo ở menu Kiêm nhiệm hoặc ở sheet "Vai và kiêm nhiệm" của tệp nhập.'))

    @api.model
    def _edu_row(self, employee):
        employee = employee.sudo()
        employee.invalidate_recordset()
        return self._edu_build_rows(employee)[0]
