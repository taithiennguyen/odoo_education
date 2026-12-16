from odoo import _, api, models
from odoo.exceptions import AccessError, ValidationError

from ..text_utils import norm_text
from .scope_grant import ROLE_SELECTION, SECRETARY_ROLE


UNIT_GROUPS = (
    ('academic', ('khoa', 'vien')),
    ('office', ('phong', 'ban')),
    ('center', ('trung tam',)),
    ('subject', ('bo mon',)),
)
# Nhóm hiển thị của người giữ vai (Vai trò nhân sự đang hiệu lực): người đứng đầu, cấp phó, thư ký. Từ Đợt 2.21 (T8) chức vụ trong
# danh mục không còn quyết định nhóm; người không có vai thì theo Loại nhân sự (Giảng viên / Chuyên viên).
GROUP_RANK = {'head': 0, 'deputy': 1, 'secretary': 2}
ROLE_LABELS = dict(ROLE_SELECTION)


class EduHrOrganizationChart(models.AbstractModel):
    _name = 'edu.hr.organization.chart'
    _description = 'Sơ đồ tổ chức nhân sự'

    @api.model
    def _chart_context(self):
        user = self.env.user
        profiles = self.env['edu.hr.scoped.profile']
        is_admin = user._edu_is_hr_admin()
        if is_admin:
            company_id = self.env.company.id
            today = self.env['edu.hr.scope.grant']._scope_today()
            domain = [('company_id', 'in', [False, company_id])]
        else:
            grants, company_id, today = profiles._scope_context()
            if any(grant.scope == 'school' for grant in grants):
                domain = [('company_id', 'in', [False, company_id])]
            else:
                domain = [('id', 'in', sorted(profiles._unit_ids(grants, company_id)))]
        units = self.env['hr.department'].sudo().with_context({}).search_fetch(
            domain, ['name', 'parent_id', 'unit_type_id', 'unit_code'], order='name, id',
        )
        return units, company_id, today, is_admin

    @api.model
    def _member_data(self, unit, company_id, today, employee_id=None):
        """`(versions, matches, role_groups)`. `matches` = {mã nhân sự: phân công tại đơn vị}: công tác chính (hr.version), kiêm
        nhiệm đang hiệu lực, và (P3b) người giữ vai tại chính đơn vị này dù đơn vị công tác chính ở nơi khác (khi đó phân công là
        bản ghi vai). Vai quản lý đọc đúng MỘT truy vấn cho cả lô, không theo số người."""
        profiles = self.env['edu.hr.scoped.profile']
        employee_ids = [employee_id] if employee_id is not None else None
        # Mở cả đơn vị: chỉ cần phiên bản của người đang thuộc đơn vị này (không đọc cả công ty). Mở một hồ sơ: đã giới
        # hạn theo employee_id, cần phiên bản đó để biết đơn vị chính của người ấy (có thể ở đơn vị khác).
        versions = profiles._main_versions(
            company_id, today, employee_ids, department_ids=unit.ids if employee_id is None else None)
        posts = profiles._active_posts(company_id, today, unit.ids, employee_ids)
        # Ưu tiên công tác chính nếu dữ liệu cũ có cả hai phân công cùng đơn vị.
        matches = {post.employee_id.id: post for post in posts}
        matches.update({
            key: version for key, version in versions.items() if version.department_id == unit
        })
        roles = self._unit_roles(unit, company_id, today, employee_id, list(matches))
        role_groups = self._role_groups(roles, unit)
        for rec in roles:
            holder = rec.employee_id
            if rec.department_id == unit and holder.id not in matches and holder.sudo().active:
                matches[holder.id] = rec
        return versions, matches, role_groups

    @api.model
    def _member_label(self, assignment, role=None):
        """Nhãn dưới tên: theo vai tại đơn vị (chức danh của vai) nếu có; không có vai thì theo công việc/chức vụ kiêm nhiệm, rồi
        Loại nhân sự. Chức vụ ghi trên hồ sơ không dùng làm nhãn: nó có thể là của vai ở đơn vị khác."""
        if role:
            return role.position_id.name or ROLE_LABELS.get(role.role, '')
        if assignment._name == 'hr.version':
            roles = {'lecturer': _('Giảng viên'), 'staff': _('Chuyên viên'),
                     'both': _('Giảng viên kiêm chuyên viên')}
            return assignment.job_id.name or roles.get(assignment.employee_id.staff_role, '')
        if assignment._name == 'edu.hr.role.assignment':
            return assignment.position_id.name or ROLE_LABELS.get(assignment.role, '')
        return assignment.position_id.name or assignment.position_title or assignment.job_id.name or ''

    @api.model
    def _unit_roles(self, unit, company_id, today, employee_id, member_ids):
        """Vai quản lý đang hiệu lực, MỘT truy vấn: của các thành viên đã biết (ở mọi đơn vị, để biết ai chỉ giữ vai ở nơi khác)
        và của chính đơn vị này (người giữ vai có thể không thuộc đơn vị). Mở một hồ sơ: chỉ vai của người đó.
        Nguồn duy nhất của vai quản lý; không cần có tài khoản (chờ tài khoản hoặc tạm treo vẫn là người đang giữ vai)."""
        domain = [('active', '=', True), ('company_id', '=', company_id),
                  ('date_from', '<=', today), '|', ('date_to', '=', False), ('date_to', '>=', today)]
        if employee_id is not None:
            domain.append(('employee_id', '=', employee_id))
        elif member_ids:
            domain += ['|', ('employee_id', 'in', member_ids), ('department_id', '=', unit.id)]
        else:
            domain.append(('department_id', '=', unit.id))
        return self.env['edu.hr.role.assignment'].sudo().search(domain)

    @api.model
    def _role_group(self, rec):
        if rec.role == SECRETARY_ROLE:
            return 'secretary'
        if rec.role == 'rector' or rec.role.startswith('head_'):
            return 'head'
        if rec.role == 'vice_rector' or rec.role.startswith('deputy_'):
            return 'deputy'
        return None

    @api.model
    def _role_groups(self, roles, unit):
        """`(here, elsewhere)`: `here` = {mã nhân sự: nhóm} theo vai tại `unit` (đơn vị đúng, hoặc vai toàn trường như Hiệu trưởng);
        `elsewhere` = tập nhân sự chỉ giữ vai ở đơn vị KHÁC (không áp cho đơn vị này). Vai cao nhất thắng khi có nhiều vai."""
        here, anywhere = {}, set()
        for rec in roles:
            group = self._role_group(rec)
            if not group:
                continue
            key = rec.employee_id.id
            anywhere.add(key)
            if rec.department_id and rec.department_id != unit:
                continue
            if key not in here or GROUP_RANK[group] < GROUP_RANK[here[key][0]]:
                here[key] = (group, rec)
        return here, anywhere - set(here)

    @api.model
    def _member_group(self, employee, role_groups=None):
        """Nhóm hiển thị, theo thứ tự: 1) Vai trò nhân sự đang hiệu lực tại đơn vị (hoặc vai toàn trường); 2) cờ Giảng viên /
        Chuyên viên. Không nhận dạng theo chữ của tên chức vụ, mã QL hay gợi ý quyền của chức vụ."""
        here, _elsewhere = role_groups or ({}, set())
        held = here.get(employee.id)
        if held:
            return held[0]
        return 'lecturer' if employee.sudo().is_lecturer else 'staff'

    @api.model
    def _unit_node(self, unit):
        return {
            'id': unit.id, 'name': unit.name, 'code': unit.unit_code or '',
            'type': unit.unit_type_id.name or '',
        }

    @api.model
    def _overview(self, roots, units):
        # Mở lớp đơn vị trường trong tổng quan nếu có đúng một đơn vị gốc loại Trường.
        parents = set(units.parent_id.ids)
        school = roots.filtered(lambda unit: unit.id in parents and norm_text(unit.unit_type_id.name) == 'truong')
        top_units = roots
        if len(school) == 1:
            top_units = (top_units - school) | units.filtered(lambda unit: unit.parent_id == school)
        else:
            school = units.browse()
        board = top_units.filtered(lambda unit: (
            norm_text(unit.unit_type_id.name) in {'bgh', 'ban giam hieu'}
            or (norm_text(unit.name) + ' ').startswith('ban giam hieu ')
        ))
        if len(board) == 1:
            top_units = (top_units - board) | units.filtered(lambda unit: unit.parent_id == board)
        else:
            board = units.browse()
        groups = {key: [] for key, _types in UNIT_GROUPS}
        groups['other'] = []
        types_to_group = {unit_type: key for key, types in UNIT_GROUPS for unit_type in types}
        for unit in top_units.sorted(lambda unit: (unit.name.casefold(), unit.id)):
            key = types_to_group.get(norm_text(unit.unit_type_id.name), 'other')
            groups[key].append(self._unit_node(unit))
        labels = {
            'academic': _('Khoa / Viện'), 'office': _('Phòng / Ban'), 'center': _('Trung tâm'),
            'subject': _('Bộ môn'), 'other': _('Đơn vị khác'),
        }
        return {
            'school': self._unit_node(school) if school else False,
            'board': self._unit_node(board) if board else False,
            'groups': [
                {'key': key, 'label': labels[key], 'units': nodes}
                for key, nodes in groups.items() if nodes
            ],
        }

    @api.model
    def get_branch(self, unit_id=False):
        units, company_id, today, is_admin = self._chart_context()
        if unit_id is not False and (type(unit_id) is not int or unit_id < 1):
            raise ValidationError(_('Mã đơn vị không hợp lệ.'))
        by_id = {unit.id: unit for unit in units}
        if unit_id is not False and unit_id not in by_id:
            raise AccessError(_('Không có quyền truy cập đơn vị này.'))
        parent = by_id.get(unit_id)
        breadcrumbs = []
        current = parent
        while current and len(breadcrumbs) < len(by_id):
            breadcrumbs.append({'id': current.id, 'name': current.name})
            current = by_id.get(current.parent_id.id)
        child_units = units.filtered(
            lambda unit: (unit.parent_id.id if unit.parent_id.id in by_id else False) == unit_id,
        )
        members = []
        if parent:
            _versions, matches, role_groups = self._member_data(parent, company_id, today)
            for employee_id, assignment in matches.items():
                employee = assignment.employee_id
                held = role_groups[0].get(employee_id)
                members.append({
                    'id': employee_id, 'name': employee.name, 'staff_code': employee.staff_code or '',
                    'title': self._member_label(assignment, held[1] if held else None),
                    'group': self._member_group(employee, role_groups),
                    'concurrent': assignment._name == 'edu.hr.concurrent.post',
                })
            members.sort(key=lambda member: (member['name'].casefold(), member['id']))
        return {
            'breadcrumbs': list(reversed(breadcrumbs)),
            'unit': self._unit_node(parent) if parent else False,
            'overview': self._overview(child_units, units) if not parent else False,
            'children': [self._unit_node(unit) for unit in child_units],
            'members': members, 'can_manage': is_admin,
        }

    @api.model
    def get_member_profile(self, unit_id, employee_id):
        units, company_id, today, is_admin = self._chart_context()
        if any(type(value) is not int or value < 1 for value in (unit_id, employee_id)):
            raise ValidationError(_('Mã đơn vị hoặc mã hồ sơ không hợp lệ.'))
        if unit_id not in units.ids:
            raise AccessError(_('Không có quyền truy cập đơn vị này.'))
        unit = units.browse(unit_id)
        versions, matches, role_groups = self._member_data(unit, company_id, today, employee_id)
        assignment = matches.get(employee_id)
        if not assignment:
            raise AccessError(_('Hồ sơ không có phân công hiệu lực tại đơn vị này.'))
        employee = assignment.employee_id
        version = versions.get(employee_id)
        department = version.department_id if version else None
        # Một người kiêm nhiệm có thể có đơn vị chính ngoài cây người xem được phép mở.
        visible_department = department if department and department.id in units.ids else None
        result = self.env['edu.hr.scoped.profile']._summary(employee, visible_department)
        held = role_groups[0].get(employee_id)
        result['title'] = self._member_label(assignment, held[1] if held else None)
        if is_admin:
            employee.with_user(self.env.user).check_access('read')
            result['management_action'] = {
                'type': 'ir.actions.act_window',
                'name': _('Hồ sơ nhân sự'),
                'res_model': 'hr.employee',
                'res_id': employee_id,
                'views': [(self.env.ref('hr.view_employee_form').id, 'form')],
                'target': 'new',
            }
        return result
