import re

from odoo import _, api, models
from odoo.exceptions import AccessError, ValidationError

from ..text_utils import norm_text
from .hr_employee import EDU_HR_MANAGER


UNIT_GROUPS = (
    ('academic', ('khoa', 'vien')),
    ('office', ('phong', 'ban')),
    ('center', ('trung tam',)),
    ('subject', ('bo mon',)),
)
HEAD_TITLE = re.compile(
    r'^(?:quyen )?(?:hieu truong|vien truong|khoa truong|giam doc|chanh van phong'
    r'|truong (?:khoa|bo mon|phong|ban|vien|trung tam)|chu nhiem bo mon)(?: |$)'
)
DEPUTY_TITLE = re.compile(
    r'^(?:vien pho|khoa pho|pho (?:truong )?(?:hieu truong|giam doc|chanh van phong'
    r'|khoa|bo mon|phong|ban|vien|trung tam))(?: |$)'
)


class EduHrOrganizationChart(models.AbstractModel):
    _name = 'edu.hr.organization.chart'
    _description = 'Sơ đồ tổ chức nhân sự'

    @api.model
    def _chart_context(self):
        user = self.env.user
        profiles = self.env['edu.hr.scoped.profile']
        is_admin = (user.active and user.has_group('base.group_system')
                    and user.has_group(EDU_HR_MANAGER))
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
        return versions, matches

    @api.model
    def _member_label(self, assignment):
        if assignment._name == 'hr.version':
            employee = assignment.employee_id
            roles = {'lecturer': _('Giảng viên'), 'staff': _('Chuyên viên'),
                     'both': _('Giảng viên kiêm chuyên viên')}
            return (employee.position_id.name or employee.position_title or assignment.job_id.name
                    or roles.get(employee.staff_role, ''))
        return assignment.position_id.name or assignment.position_title or assignment.job_id.name or ''

    @api.model
    def _member_position(self, assignment):
        if assignment._name == 'hr.version':
            return assignment.employee_id.position_id
        return assignment.position_id

    @api.model
    def _member_group(self, title, position=None):
        """Nhóm hiển thị. Ưu tiên nhóm quyền gợi ý của chức vụ trong danh mục; nhận dạng theo chữ là dự phòng."""
        key = norm_text(title)
        hint = position.permission_hint if position else 'khac'
        if hint == 'thu_ky':
            return 'secretary'
        # Trưởng và phó đơn vị được nhận như nhau: phân biệt trưởng/phó theo chữ như trước.
        if hint in ('ban_giam_hieu', 'truong_don_vi', 'pho_don_vi'):
            return 'deputy' if DEPUTY_TITLE.match(key) else 'head'
        if DEPUTY_TITLE.match(key):
            return 'deputy'
        if HEAD_TITLE.match(key):
            return 'head'
        if re.search(r'\bthu ky\b', key):
            return 'secretary'
        if re.search(r'\bgiang vien\b', key):
            return 'lecturer'
        return 'staff'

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
            _versions, matches = self._member_data(parent, company_id, today)
            for employee_id, assignment in matches.items():
                employee = assignment.employee_id
                title = self._member_label(assignment)
                members.append({
                    'id': employee_id, 'name': employee.name, 'staff_code': employee.staff_code or '',
                    'title': title,
                    'group': self._member_group(title, self._member_position(assignment)),
                    'concurrent': assignment._name != 'hr.version',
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
        versions, matches = self._member_data(unit, company_id, today, employee_id)
        assignment = matches.get(employee_id)
        if not assignment:
            raise AccessError(_('Hồ sơ không có phân công hiệu lực tại đơn vị này.'))
        employee = assignment.employee_id
        version = versions.get(employee_id)
        department = version.department_id if version else None
        # Một người kiêm nhiệm có thể có đơn vị chính ngoài cây người xem được phép mở.
        visible_department = department if department and department.id in units.ids else None
        result = self.env['edu.hr.scoped.profile']._summary(employee, visible_department)
        result['title'] = self._member_label(assignment)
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
