"""Dịch vụ RPC NCKH cho Trang cá nhân (tiến trình 7.2, 7.3, 7.5).

Nguyên tắc (giống `edu.hr.scoped.profile` của edu_hr):
* Người dùng luôn lấy từ `env.user`, không tin `employee_id` hay vai do máy khách gửi.
* Mọi tham số được kiểm kiểu; trường ghi theo danh sách cho phép (whitelist) đóng.
* Quyền theo bản ghi tính ở máy chủ (`_caps`); ghi thật bằng sudo trong cổng `research_operation` sau khi kiểm quyền.
* Phạm vi đơn vị dùng lại `edu.hr.scoped.profile` (`_scope_context`, `_main_departments`, `_unit_ids`) và `grant_kind`.
"""
import math

from odoo import Command, _, api, fields, models
from odoo.exceptions import AccessError, ValidationError

from odoo.addons.edu_hr.models.scope_grant import grant_kind

from .research_gate import research_operation
from .research_participant import ROLES
from .research_record import MAX_REASON, RECORD_STATES

PAGE_SIZE = 25
MAX_PARTICIPANTS = 60
MAX_HOURS = 100000.0
# Khóa được phép gửi lên khi kê khai (đóng: khóa khác bị từ chối) và kiểu dữ liệu.
RECORD_KEYS = {
    'year_id': int, 'activity_id': int, 'name': str, 'quantity': (int, float), 'total_people': int,
    'hcmute_affiliated': bool, 'publication_info': str, 'declarant_id': int, 'participants': list,
}
STATE_BADGE = {'draft': 'gone', 'submitted': 'wait', 'returned': 'stop', 'approved': 'ok'}


class _Actor:
    """Vai của người gọi: Admin kiêm Phụ trách, hoặc người giữ quyền đơn vị (Trưởng/Phó, Thư ký khoa), và hồ sơ của họ."""

    def __init__(self, service):
        env = service.env
        user = env.user
        if not user.active or not user._is_internal():
            raise AccessError(_('Tài khoản không có quyền dùng chức năng NCKH.'))
        self.service = service
        self.user = user
        self.admin = bool(user._edu_is_hr_admin())
        self.me = user.employee_id.sudo()
        if self.me and not self.me.active:
            self.me = self.me.browse()
        self.today = env['edu.hr.scope.grant']._scope_today()
        self.company_id = env.company.id
        self.grants = env['edu.hr.scope.grant']
        self.scope_ids = set()        # nhân sự có đơn vị chính nằm trong phạm vi (cho phép nhập hộ, duyệt)
        self.delete_ids = set()       # phạm vi được xóa (Trưởng/Phó, không gồm Thư ký khoa)
        self.unit_ids = set()         # đơn vị trong phạm vi (cho thống kê năm đã khóa, đọc theo đơn vị đã chụp)
        self.school_view = False      # Hiệu trưởng, Phó Hiệu trưởng: chỉ xem thống kê tổng hợp, không xem chi tiết
        if not self.admin:
            self._load_scope()
        if not (self.admin or self.me or self.grants or self.school_view):
            raise AccessError(_('Tài khoản chưa được liên kết với hồ sơ nhân sự.'))

    def _load_scope(self):
        scoped = self.service.env['edu.hr.scoped.profile']
        try:
            grants, company_id, today = scoped._scope_context()
        except AccessError:
            return
        self.school_view = any(grant_kind(grant.role) == 'school' for grant in grants)
        self.grants = grants.filtered(lambda grant: grant.scope == 'unit')
        if not self.grants:
            return
        self.unit_ids = set(scoped._unit_ids(self.grants, company_id))
        departments = scoped._main_departments(company_id, today)
        for kind_filter, target in (
                (lambda grant: True, self.scope_ids),
                (lambda grant: grant_kind(grant.role) == 'head', self.delete_ids)):
            units = scoped._unit_ids(self.grants.filtered(kind_filter), company_id)
            target.update(emp for emp, dept in departments.items() if dept.id in units)

    @property
    def is_approver(self):
        return self.admin or bool(self.scope_ids)

    @property
    def can_report(self):
        """Xem thống kê: Admin, người giữ quyền đơn vị, và Hiệu trưởng/Phó Hiệu trưởng (chỉ số liệu tổng hợp)."""
        return self.admin or bool(self.scope_ids) or self.school_view


class EduHrResearchService(models.AbstractModel):
    _name = 'edu.hr.research.service'
    _description = 'Dịch vụ NCKH'

    # ------------------------------------------------------------------
    # Kiểm tra tham số
    # ------------------------------------------------------------------
    @api.model
    def _int(self, value, label):
        if type(value) is not int or value < 1:
            raise ValidationError(_('%s không hợp lệ.', label))
        return value

    @api.model
    def _text(self, value, label, maximum, required=False):
        if value is None or value is False:
            value = ''
        if not isinstance(value, str):
            raise ValidationError(_('%s không hợp lệ.', label))
        value = value.strip()
        if required and not value:
            raise ValidationError(_('Cần nhập %s.', label))
        if len(value) > maximum:
            raise ValidationError(_('%(label)s dài tối đa %(max)s ký tự.', label=label, max=maximum))
        return value

    @api.model
    def _number(self, value, label, minimum, maximum):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValidationError(_('%s không hợp lệ.', label))
        if value < minimum or value > maximum:
            raise ValidationError(_('%(label)s phải từ %(min)s đến %(max)s.', label=label, min=minimum, max=maximum))
        return float(value)

    # ------------------------------------------------------------------
    # Quyền theo bản ghi
    # ------------------------------------------------------------------
    @api.model
    def _holder_ids(self, employees):
        """Nhân sự (trong `employees`) đang giữ vai quyền theo phạm vi: bản ghi của họ chỉ Admin duyệt."""
        users = employees.user_id
        if not users:
            return set()
        today = self.env['edu.hr.scope.grant']._scope_today()
        grants = self.env['edu.hr.scope.grant'].sudo().with_context({}).search([
            ('user_id', 'in', users.ids), ('active', '=', True), ('date_from', '<=', today),
            '|', ('date_to', '=', False), ('date_to', '>=', today),
        ])
        holder_users = grants.user_id
        return {emp.id for emp in employees if emp.user_id in holder_users}

    @api.model
    def _caps(self, actor, record):
        """Khả năng của người gọi đối với MỘT bản ghi."""
        parts = record.participant_ids.employee_id
        mine = bool(actor.me) and record.declarant_id == actor.me
        participating = bool(actor.me) and actor.me in parts
        named = mine or participating
        in_scope = record.declarant_id.id in actor.scope_ids
        parts_in_scope = bool(actor.scope_ids & set(parts.ids))
        year_open = record.year_id.state == 'open'
        editable = record.state in ('draft', 'returned')
        manager = actor.admin or in_scope
        holder = record.declarant_id.id in self._holder_ids(record.declarant_id)
        approver = (
            record.state == 'submitted' and year_open and (
                actor.admin or (in_scope and not named and not holder)))
        delete_unapproved = actor.admin or record.declarant_id.id in actor.delete_ids
        return {
            'view': actor.admin or named or in_scope or parts_in_scope,
            'edit': year_open and editable and (mine or manager),
            'delete': year_open and record.state != 'approved' and ((mine and editable) or delete_unapproved),
            'approve': approver,
            'return': approver,
            'adjust': approver or (actor.admin and year_open and record.state in ('draft', 'returned', 'submitted')),
            'named': named,
            'admin_only': holder and not actor.admin,
        }

    @api.model
    def _load(self, actor, record_id, need=None):
        """Đọc bản ghi bằng sudo và kiểm quyền; không phân biệt "không có" với "không được xem"."""
        record_id = self._int(record_id, _('Mã bản ghi'))
        record = self.env['edu.hr.research.record'].sudo().search([
            ('id', '=', record_id), ('company_id', 'in', [False, actor.company_id])], limit=1)
        caps = self._caps(actor, record) if record else {}
        if not record or not caps.get('view'):
            raise AccessError(_('Không có quyền truy cập bản ghi NCKH này.'))
        if need and not caps.get(need):
            raise AccessError(_('Bạn không có quyền thực hiện thao tác này trên bản ghi NCKH.'))
        return record, caps

    # ------------------------------------------------------------------
    # Dữ liệu trả về
    # ------------------------------------------------------------------
    @api.model
    def _record_row(self, actor, record, caps=None):
        caps = caps or self._caps(actor, record)
        mine = record.participant_ids.filtered(lambda p: actor.me and p.employee_id == actor.me)
        entered_by = record.create_uid
        on_behalf = bool(entered_by and entered_by != record.declarant_id.user_id)
        return {
            'id': record.id, 'name': record.name, 'year_id': record.year_id.id, 'year': record.year_id.name,
            'activity_id': record.activity_id.id, 'activity': record.activity_id.name,
            'group': record.group_id.name, 'state': record.state,
            'state_label': dict(RECORD_STATES)[record.state], 'badge': STATE_BADGE[record.state],
            'quantity': record.quantity, 'total_people': record.total_people,
            'declarant': {'id': record.declarant_id.id, 'name': record.declarant_id.name},
            'my_role': mine[:1].role or ('declarant' if actor.me and record.declarant_id == actor.me else ''),
            'my_hours': round(sum(mine.mapped('counted_hours')), 2),
            'total_hours': round(record.counted_total, 2),
            'hcmute_affiliated': record.hcmute_affiliated,
            'on_behalf': on_behalf, 'entered_by': entered_by.name if on_behalf else '',
            'approved_by': record.approved_by.name or '',
            'approved_at': fields.Datetime.to_string(record.approved_at) if record.approved_at else '',
            'caps': {key: bool(value) for key, value in caps.items()},
        }

    @api.model
    def _detail(self, actor, record, caps):
        data = self._record_row(actor, record, caps)
        roles = dict(ROLES)
        data.update({
            'publication_info': record.publication_info or '',
            'return_reason': record.return_reason or '',
            'duplicate_warning': record.duplicate_warning or '',
            'problems': record._problems(approval=True) if record.state != 'approved' else [],
            'activity_info': self._activity_info(record.activity_id),
            'participants': [{
                'id': part.id, 'employee_id': part.employee_id.id, 'name': part.employee_id.name,
                'role': part.role, 'role_label': roles[part.role],
                'computed_hours': round(part.computed_hours, 2),
                'adjusted_hours': round(part.adjusted_hours, 2) if (part.adjust_reason or '').strip() else False,
                'adjust_reason': part.adjust_reason or '', 'counted_hours': round(part.counted_hours, 2),
                'needs_adjustment': part.needs_adjustment,
            } for part in record.participant_ids.sorted(lambda p: (p.role != 'main', p.id))],
        })
        return data

    @api.model
    def _activity_info(self, activity):
        selections = {
            name: dict(activity._fields[name]._description_selection(activity.env))
            for name in ('unit', 'split_method', 'main_label', 'member_label')
        }
        return {
            'id': activity.id, 'name': activity.name, 'group': activity.group_id.name,
            'standard_hours': activity.standard_hours, 'main_ratio': activity.main_ratio,
            'unit': activity.unit, 'unit_label': selections['unit'].get(activity.unit, ''),
            'split_method': activity.split_method,
            'split_label': selections['split_method'].get(activity.split_method, ''),
            'main_label': selections['main_label'].get(activity.main_label, '') if activity.main_label else '',
            'member_label': selections['member_label'].get(activity.member_label, '') if activity.member_label else '',
            'configured': activity.is_configured,
        }

    @api.model
    def _year(self, year_id=None):
        years = self.env['edu.hr.academic.year'].sudo().search(
            [('company_id', 'in', [False, self.env.company.id])], order='date_start desc')
        if year_id in (None, False):
            today = self.env['edu.hr.scope.grant']._scope_today()
            current = years.filtered(lambda y: y.date_start <= today <= y.date_end)
            return years, (current or years)[:1]
        year_id = self._int(year_id, _('Năm học'))
        year = years.filtered(lambda y: y.id == year_id)
        if not year:
            raise AccessError(_('Không tìm thấy năm học.'))
        return years, year

    # ------------------------------------------------------------------
    # RPC: tổng quan, danh sách, chi tiết
    # ------------------------------------------------------------------
    @api.model
    def get_overview(self, year_id=False):
        actor = _Actor(self)
        years, year = self._year(year_id)
        Record = self.env['edu.hr.research.record'].sudo()
        result = {
            'years': [{'id': y.id, 'name': y.name, 'state': y.state} for y in years],
            'year_id': year.id or False, 'year_state': year.state or '',
            'me': {'id': actor.me.id, 'name': actor.me.name} if actor.me else False,
            'is_admin': actor.admin, 'is_approver': actor.is_approver,
            'can_declare': bool(actor.me or actor.is_approver) and year.state == 'open',
            'summary': {'approved_hours': 0.0, 'pending_hours': 0.0, 'record_count': 0},
            'pending_count': 0, 'my_summary': None, 'can_report': actor.can_report,
        }
        if year and actor.me:
            row = self.env['edu.hr.research.summary'].sudo().search([
                ('employee_id', '=', actor.me.id), ('year_id', '=', year.id),
                ('company_id', 'in', [False, actor.company_id])], limit=1)
            if row:
                result['my_summary'] = {
                    'quota': row.quota, 'reduction_rate': row.reduction_rate, 'reduction_reason': row.reduction_reason or '',
                    'concurrent_rate': row.concurrent_rate, 'effective_quota': round(row.effective_quota, 2),
                    'total_hours': round(row.total_hours, 2), 'balance': round(row.balance, 2),
                    'surplus_hours': round(row.surplus_hours, 2), 'result': row.result,
                }
            parts = self.env['edu.hr.research.participant'].sudo().search([
                ('employee_id', '=', actor.me.id), ('year_id', '=', year.id),
                ('company_id', 'in', [False, actor.company_id])])
            counted = parts.filtered(lambda p: p.record_id.hcmute_affiliated)
            result['summary'] = {
                'approved_hours': round(sum(counted.filtered(
                    lambda p: p.record_state == 'approved').mapped('counted_hours')), 2),
                'pending_hours': round(sum(counted.filtered(
                    lambda p: p.record_state == 'submitted').mapped('counted_hours')), 2),
                'record_count': Record.search_count(self._my_domain(actor, year)),
            }
        if year and actor.is_approver:
            result['pending_count'] = Record.search_count(self._pending_domain(actor, year))
        return result

    @api.model
    def _my_domain(self, actor, year):
        if not actor.me:
            return [('id', '=', 0)]
        return [('year_id', '=', year.id), ('company_id', 'in', [False, actor.company_id]),
                '|', ('declarant_id', '=', actor.me.id), ('participant_ids.employee_id', '=', actor.me.id)]

    @api.model
    def _pending_domain(self, actor, year):
        domain = [('year_id', '=', year.id), ('company_id', 'in', [False, actor.company_id]),
                  ('state', '=', 'submitted')]
        if not actor.admin:
            domain.append(('declarant_id', 'in', sorted(actor.scope_ids)))
        return domain

    @api.model
    def list_records(self, year_id, view='mine', offset=0):
        """view: `mine` (của tôi), `pending` (chờ tôi duyệt), `unit` (mọi bản ghi trong phạm vi)."""
        actor = _Actor(self)
        if view not in ('mine', 'pending', 'unit') or type(offset) is not int or offset < 0:
            raise ValidationError(_('Tham số danh sách không hợp lệ.'))
        _years, year = self._year(year_id)
        if not year:
            return {'rows': [], 'has_next': False}
        if view == 'mine':
            domain = self._my_domain(actor, year)
        else:
            if not actor.is_approver:
                raise AccessError(_('Bạn không có quyền xem bản ghi NCKH của đơn vị.'))
            if view == 'pending':
                domain = self._pending_domain(actor, year)
            else:
                domain = [('year_id', '=', year.id), ('company_id', 'in', [False, actor.company_id])]
                if not actor.admin:
                    scope = sorted(actor.scope_ids)
                    domain += ['|', ('declarant_id', 'in', scope), ('participant_ids.employee_id', 'in', scope)]
        page = self.env['edu.hr.research.record'].sudo().search(
            domain, offset=offset, limit=PAGE_SIZE + 1, order='id desc')
        return {
            'rows': [self._record_row(actor, rec) for rec in page[:PAGE_SIZE]],
            'has_next': len(page) > PAGE_SIZE,
        }

    @api.model
    def get_record(self, record_id):
        actor = _Actor(self)
        record, caps = self._load(actor, record_id)
        return self._detail(actor, record, caps)

    @api.model
    def get_options(self, year_id):
        """Loại hoạt động dùng được trong năm học (còn dùng, còn hiệu lực), gom theo nhóm."""
        _Actor(self)
        _years, year = self._year(year_id)
        Record = self.env['edu.hr.research.record']
        activities = self.env['edu.hr.research.activity'].sudo().search([
            ('company_id', 'in', [False, self.env.company.id])], order='group_id, id')
        groups = {}
        for activity in activities:
            if year and Record._activity_valid_for_year(activity, year):
                groups.setdefault(activity.group_id, []).append(self._activity_info(activity))
        ordered = sorted(groups, key=lambda g: (g.sequence, g.id))
        return [{'id': group.id, 'name': group.name, 'activities': groups[group]} for group in ordered]

    @api.model
    def search_employees(self, term, on_behalf=False):
        """Gợi ý nhân sự để thêm vào bản ghi (chỉ tên và đơn vị) hoặc để nhập hộ (chỉ trong phạm vi)."""
        actor = _Actor(self)
        term = self._text(term, _('Từ khóa'), 100)
        if type(on_behalf) is not bool:
            raise ValidationError(_('Tham số tìm kiếm không hợp lệ.'))
        if len(term) < 2:
            return []
        domain = [('company_id', '=', actor.company_id), ('active', '=', True)]
        if on_behalf and not actor.admin:
            domain.append(('id', 'in', sorted(actor.scope_ids)))
        domain += ['|', ('name', 'ilike', term), ('staff_code', 'ilike', term)] if actor.admin else [
            ('name', 'ilike', term)]
        employees = self.env['hr.employee'].sudo().with_context({}).search(domain, limit=20, order='name, id')
        departments = self.env['edu.hr.scoped.profile']._main_departments(
            actor.company_id, actor.today, employees.ids)
        return [{
            'id': emp.id, 'name': emp.name,
            'staff_code': (emp.staff_code or '') if actor.admin else '',
            'department': departments[emp.id].name if departments.get(emp.id) else '',
        } for emp in employees]

    # ------------------------------------------------------------------
    # RPC: kê khai
    # ------------------------------------------------------------------
    @api.model
    def _check_values(self, values):
        if not isinstance(values, dict) or set(values) - set(RECORD_KEYS):
            raise ValidationError(_('Dữ liệu kê khai không hợp lệ.'))
        for key, value in values.items():
            kind = RECORD_KEYS[key]
            if value is None:
                continue
            if kind is bool:
                valid = type(value) is bool
            elif kind is int:
                valid = type(value) is int
            else:
                valid = isinstance(value, kind) and not isinstance(value, bool)
            if not valid:
                raise ValidationError(_('Giá trị "%s" không hợp lệ.', key))
        return values

    @api.model
    def _participant_commands(self, actor, record, participants):
        if not isinstance(participants, list) or len(participants) > MAX_PARTICIPANTS:
            raise ValidationError(_('Danh sách người tham gia không hợp lệ (tối đa %s người).', MAX_PARTICIPANTS))
        wanted = {}
        for item in participants:
            if not isinstance(item, dict) or set(item) - {'employee_id', 'role'}:
                raise ValidationError(_('Dòng người tham gia không hợp lệ.'))
            employee_id = self._int(item.get('employee_id'), _('Mã nhân sự'))
            role = item.get('role', 'member')
            if role not in dict(ROLES):
                raise ValidationError(_('Vai trò người tham gia không hợp lệ.'))
            if employee_id in wanted:
                raise ValidationError(_('Mỗi nhân sự chỉ xuất hiện một lần trong danh sách.'))
            wanted[employee_id] = role
        existing = {part.employee_id.id: part for part in record.participant_ids} if record else {}
        new_ids = sorted(set(wanted) - set(existing))
        found = self.env['hr.employee'].sudo().with_context({}).search([
            ('id', 'in', new_ids), ('company_id', '=', actor.company_id), ('active', '=', True)])
        if set(new_ids) - set(found.ids):
            raise ValidationError(_('Có nhân sự không tồn tại hoặc đã nghỉ, không thêm được vào bản ghi.'))
        commands = []
        for employee_id, part in existing.items():
            if employee_id not in wanted:
                commands.append(Command.delete(part.id))
            elif part.role != wanted[employee_id]:
                commands.append(Command.update(part.id, {'role': wanted[employee_id]}))
        commands += [Command.create({'employee_id': emp, 'role': wanted[emp]}) for emp in new_ids]
        return commands

    @api.model
    def save_record(self, values, record_id=False):
        actor = _Actor(self)
        values = self._check_values(values)
        Record = self.env['edu.hr.research.record'].sudo()
        record = Record
        if record_id:
            record, _caps = self._load(actor, record_id, need='edit')
        year_id = values.get('year_id') or (record.year_id.id if record else None)
        activity_id = values.get('activity_id') or (record.activity_id.id if record else None)
        _years, year = self._year(year_id)
        activity = self.env['edu.hr.research.activity'].sudo().search([
            ('id', '=', self._int(activity_id, _('Loại hoạt động'))),
            ('company_id', 'in', [False, actor.company_id])], limit=1)
        if not year or not activity or not (activity.active or activity == record.activity_id):
            raise ValidationError(_('Năm học hoặc loại hoạt động không hợp lệ.'))
        declarant_id = values.get('declarant_id')
        if record:
            if declarant_id not in (None, record.declarant_id.id):
                raise AccessError(_('Không đổi được nhân sự kê khai của bản ghi đã tạo.'))
            declarant = record.declarant_id
        else:
            declarant = self.env['hr.employee'].sudo().with_context({}).browse(
                self._int(declarant_id, _('Nhân sự kê khai')) if declarant_id else actor.me.id)
            if not declarant.exists() or declarant.company_id.id != actor.company_id or not declarant.active:
                raise AccessError(_('Không có quyền kê khai cho nhân sự này.'))
            if declarant != actor.me and not (actor.admin or declarant.id in actor.scope_ids):
                raise AccessError(_('Chỉ nhập hộ được cho nhân sự trong đơn vị của bạn.'))
        vals = {'year_id': year.id, 'activity_id': activity.id}
        if 'name' in values or not record:
            vals['name'] = self._text(values.get('name'), _('tên công trình'), 500, required=True)
        if 'quantity' in values:
            vals['quantity'] = self._number(values['quantity'], _('Số lượng'), 0.01, 100000)
        if 'total_people' in values:
            vals['total_people'] = int(self._number(values['total_people'], _('Tổng số người'), 1, 1000))
        if 'hcmute_affiliated' in values:
            vals['hcmute_affiliated'] = bool(values['hcmute_affiliated'])
        if 'publication_info' in values:
            vals['publication_info'] = self._text(values['publication_info'], _('thông tin xuất bản'), 500)
        if 'participants' in values:
            vals['participant_ids'] = self._participant_commands(actor, record, values['participants'])
        with research_operation(self.env):
            if record:
                record.write(vals)
            else:
                record = Record.create(dict(vals, declarant_id=declarant.id, company_id=actor.company_id))
        return self._detail(actor, record, self._caps(actor, record))

    @api.model
    def submit_record(self, record_id):
        actor = _Actor(self)
        record, _caps = self._load(actor, record_id, need='edit')
        with research_operation(self.env):
            record._do_submit()
        return self._detail(actor, record, self._caps(actor, record))

    @api.model
    def delete_record(self, record_id):
        actor = _Actor(self)
        record, _caps = self._load(actor, record_id, need='delete')
        with research_operation(self.env):
            record.unlink()
        return True

    @api.model
    def approve_record(self, record_id):
        actor = _Actor(self)
        record, _caps = self._load(actor, record_id, need='approve')
        with research_operation(self.env):
            record._do_approve(actor.user)
        return self._detail(actor, record, self._caps(actor, record))

    @api.model
    def return_record(self, record_id, reason):
        actor = _Actor(self)
        record, _caps = self._load(actor, record_id, need='return')
        with research_operation(self.env):
            record._do_return(self._text(reason, _('lý do'), MAX_REASON, required=True))
        return self._detail(actor, record, self._caps(actor, record))

    @api.model
    def adjust_hours(self, record_id, adjustments):
        """Người duyệt (hoặc Admin) điều chỉnh giờ từng người: `hours` và `reason` bắt buộc đi cùng nhau;
        `hours=None` kèm lý do rỗng = bỏ điều chỉnh."""
        actor = _Actor(self)
        record, _caps = self._load(actor, record_id, need='adjust')
        if not isinstance(adjustments, list) or not adjustments or len(adjustments) > MAX_PARTICIPANTS:
            raise ValidationError(_('Danh sách điều chỉnh không hợp lệ.'))
        by_id = {part.id: part for part in record.participant_ids}
        changes = []
        for item in adjustments:
            if not isinstance(item, dict) or set(item) - {'participant_id', 'hours', 'reason'}:
                raise ValidationError(_('Dòng điều chỉnh không hợp lệ.'))
            part = by_id.get(self._int(item.get('participant_id'), _('Mã người tham gia')))
            if not part:
                raise AccessError(_('Người tham gia không thuộc bản ghi này.'))
            reason = self._text(item.get('reason'), _('lý do điều chỉnh'), 200)
            hours = item.get('hours')
            if hours is None and not reason:
                changes.append((part, {'adjusted_hours': False, 'adjust_reason': False}))
                continue
            if not reason:
                raise ValidationError(_('Điều chỉnh giờ của "%s" cần có lý do.', part.employee_id.name))
            changes.append((part, {
                'adjusted_hours': self._number(hours, _('Giờ điều chỉnh'), 0, MAX_HOURS), 'adjust_reason': reason}))
        with research_operation(self.env, adjust=True):
            for part, vals in changes:
                old = part.counted_hours
                part.write(vals)
                record._audit(
                    _('NCKH: điều chỉnh giờ'), old='%.2f' % old,
                    new='%s: %.2f giờ (%s)' % (part.employee_id.name, part.counted_hours, vals['adjust_reason'] or '-'))
        return self._detail(actor, record, self._caps(actor, record))
