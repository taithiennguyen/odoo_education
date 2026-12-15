# -*- coding: utf-8 -*-
"""Dashboard nhân sự (Đợt G). Chỉ mã: không bảng, không ACL, không dữ liệu.

Ai xem (kiểm ở máy chủ trong từng lần gọi, mặc định từ chối):
- Phụ trách nhân sự (quản trị hệ thống kiêm nhóm Phụ trách, Đợt I3; nhóm đứng riêng không đủ) và Ban Giám hiệu: toàn trường.
- Trưởng/phó đơn vị: chỉ đơn vị của vai được chọn (đơn vị được cấp + bộ môn trực thuộc nếu là khoa/viện, như F1),
  KHÔNG có kỷ luật và không có nhóm "Chưa phân đơn vị". Thư ký, người thường: từ chối.
- Người có nhiều vai phải nêu rõ vai (`grant_id`): không bao giờ gộp quyền hai vai.

Số liệu tổng hợp bằng một số truy vấn cố định (không phụ thuộc số hồ sơ), ngày theo giờ Bangkok.
Payload chỉ gồm tên, mã nhân sự, đơn vị, loại quyết định, số quyết định, ngày và mã tệp (tải qua route F2);
không có CCCD, ngân hàng, sức khỏe, lương, lý do kỷ luật, và không có mã hồ sơ để mở.
"""
import calendar
import datetime
import re
from collections import defaultdict
from types import SimpleNamespace

from odoo import _, api, models
from odoo.exceptions import AccessError, ValidationError

from ..dates import bangkok_today
from .attachment import visible_attachments
from .scope_grant import grant_kind

PERIOD_KINDS = ('last30', 'month', 'quarter', 'year', 'custom')
PERIOD_KEYS = {
    'last30': {'kind'}, 'month': {'kind', 'value'}, 'quarter': {'kind', 'value'}, 'year': {'kind', 'value'},
    'custom': {'kind', 'from', 'to'},
}
MAX_SPAN_DAYS = 3660
MIN_YEAR, MAX_YEAR = 1900, 2100
MOVEMENT_KINDS = ('new_profile', 'transfer_unit', 'promotion', 'resigned', 'retired', 'on_leave', 'returned')
MOVEMENT_PAGE = 50
DECISION_PAGE = 20
DECISION_KINDS = {
    'reward': ('edu_hr_reward', 'reward_type', 'edu.hr.reward'),
    'discipline': ('edu_hr_discipline', 'discipline_type', 'edu.hr.discipline'),
}
BANGKOK_DATE = "(%s AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Bangkok')::date"


def _bangkok(column):
    return BANGKOK_DATE % column


class EduHrDashboard(models.AbstractModel):
    _name = 'edu.hr.dashboard'
    _description = 'Dashboard nhân sự'

    # ------------------------------------------------------------------
    # Quyền
    # ------------------------------------------------------------------
    @api.model
    def _denied(self):
        return AccessError(_('Không có quyền xem dashboard này.'))

    @api.model
    def _scope(self, grant_id):
        """Phạm vi của lần gọi. Mặc định từ chối; manager chỉ nhận grant_id = False/0; vai theo phạm vi phải nêu
        đúng mã quyền còn hiệu lực của chính mình."""
        user = self.env.user
        if not user.active or not user._is_internal():
            raise self._denied()
        company_id = self.env.company.id
        if user._edu_is_hr_admin():
            if not (grant_id is False or (type(grant_id) is int and grant_id == 0)):
                raise self._denied()
            return SimpleNamespace(
                kind='school', unit_ids=None, company_id=company_id, today=bangkok_today(self.env),
                label=_('Toàn trường'), show_discipline=True, grant_id=0)
        if type(grant_id) is not int or grant_id < 1:
            raise self._denied()
        profiles = self.env['edu.hr.scoped.profile']
        grants, company_id, today = profiles._workspace_context(grant_id)     # AccessError nếu hết hạn/Tạm treo/không phải của mình
        grant = grants
        if grant.scope == 'school':
            return SimpleNamespace(
                kind='school', unit_ids=None, company_id=company_id, today=today,
                label=_('Toàn trường'), show_discipline=True, grant_id=grant.id)
        if grant_kind(grant.role) != 'head':
            raise self._denied()               # Thư ký không có dashboard
        return SimpleNamespace(
            kind='unit', unit_ids=frozenset(profiles._unit_ids(grant, company_id)), company_id=company_id,
            today=today, label=grant.department_id.name, show_discipline=False, grant_id=grant.id)

    @api.model
    def get_entries(self):
        """Các dashboard người gọi được mở (cho mục systray). Không bao giờ báo lỗi: không có thì trả rỗng."""
        user = self.env.user
        if not user.active or not user._is_internal():
            return []
        if user._edu_is_hr_admin():
            return [{'grant_id': 0, 'scope': 'school', 'label': _('Toàn trường')}]
        entries = []
        try:
            grants, _company, _today = self.env['edu.hr.scoped.profile']._scope_context()
        except AccessError:
            return []
        for grant in grants.sorted(lambda item: (item.scope != 'school', item.id)):
            if grant.scope == 'school':
                entries.append({'grant_id': grant.id, 'scope': 'school', 'label': _('Toàn trường')})
            elif grant_kind(grant.role) == 'head':
                entries.append({'grant_id': grant.id, 'scope': 'unit', 'label': grant.department_id.name})
        return entries

    # ------------------------------------------------------------------
    # Kỳ
    # ------------------------------------------------------------------
    @api.model
    def _period(self, spec, today):
        if spec in (None, False) or spec == {}:
            spec = {'kind': 'last30'}
        if not isinstance(spec, dict) or spec.get('kind') not in PERIOD_KINDS:
            raise ValidationError(_('Kỳ không hợp lệ.'))
        kind = spec['kind']
        if set(spec) - PERIOD_KEYS[kind]:
            raise ValidationError(_('Kỳ chứa khóa không được phép.'))
        if kind == 'last30':
            return kind, today - datetime.timedelta(days=29), today, _('30 ngày gần nhất')
        if kind in ('month', 'quarter', 'year'):
            value = spec.get('value')
            if not isinstance(value, str):
                raise ValidationError(_('Kỳ không hợp lệ.'))
            if kind == 'month':
                match = re.fullmatch(r'(\d{4})-(0[1-9]|1[0-2])', value)
                year, month = (int(match.group(1)), int(match.group(2))) if match else (0, 0)
                first_month = last_month = month
                label = _('Tháng %(month)02d/%(year)s', month=month, year=year)
            elif kind == 'quarter':
                match = re.fullmatch(r'(\d{4})-Q([1-4])', value)
                year, quarter = (int(match.group(1)), int(match.group(2))) if match else (0, 0)
                first_month, last_month = quarter * 3 - 2, quarter * 3
                label = _('Quý %(quarter)s/%(year)s', quarter=quarter, year=year)
            else:
                match = re.fullmatch(r'\d{4}', value)
                year = int(value) if match else 0
                first_month, last_month = 1, 12
                label = _('Năm %s', year)
            if not match or not MIN_YEAR <= year <= MAX_YEAR:
                raise ValidationError(_('Kỳ không hợp lệ.'))
            last_day = calendar.monthrange(year, last_month)[1]
            return kind, datetime.date(year, first_month, 1), datetime.date(year, last_month, last_day), label
        date_from, date_to = (self._iso_date(spec.get('from')), self._iso_date(spec.get('to')))
        if date_from > date_to or (date_to - date_from).days + 1 > MAX_SPAN_DAYS:
            raise ValidationError(_('Khoảng ngày không hợp lệ (tối đa 10 năm, từ ngày không sau đến ngày).'))
        label = '%s – %s' % (date_from.strftime('%d/%m/%Y'), date_to.strftime('%d/%m/%Y'))
        return kind, date_from, date_to, label

    @api.model
    def _iso_date(self, value):
        if type(value) is not str or len(value) != 10:
            raise ValidationError(_('Ngày không hợp lệ (định dạng YYYY-MM-DD).'))
        try:
            parsed = datetime.date.fromisoformat(value)
        except ValueError:
            raise ValidationError(_('Ngày không hợp lệ (định dạng YYYY-MM-DD).')) from None
        if not MIN_YEAR <= parsed.year <= MAX_YEAR:
            raise ValidationError(_('Ngày nằm ngoài khoảng cho phép.'))
        return parsed

    # ------------------------------------------------------------------
    # Dữ liệu nền: hồ sơ trong phạm vi, cây đơn vị, kiêm nhiệm
    # ------------------------------------------------------------------
    @api.model
    def _people(self, scope):
        """{id: {...}} của hồ sơ trong tập tính VÀ trong phạm vi (đơn vị chính ∈ phạm vi; toàn trường: tất cả)."""
        self.env.flush_all()
        self.env.cr.execute("""
            WITH cur AS (
              SELECT DISTINCT ON (v.employee_id) v.employee_id, v.department_id
                FROM hr_version v JOIN hr_employee e ON e.id = v.employee_id
               WHERE e.company_id = %(company)s AND COALESCE(e.staff_code, '') <> '' AND e.deleted_at IS NULL
                 AND v.active AND v.date_version <= %(today)s
               ORDER BY v.employee_id, v.date_version DESC, v.id DESC)
            SELECT e.id, e.active, e.work_status, e.staff_role, e.staff_code, cur.department_id
              FROM hr_employee e LEFT JOIN cur ON cur.employee_id = e.id
             WHERE e.company_id = %(company)s AND COALESCE(e.staff_code, '') <> '' AND e.deleted_at IS NULL
               AND (e.active OR e.work_status IN ('resigned', 'retired'))
        """, {'company': scope.company_id, 'today': scope.today})
        people = {}
        for employee_id, active, status, role, code, department_id in self.env.cr.fetchall():
            if scope.unit_ids is not None and department_id not in scope.unit_ids:
                continue
            people[employee_id] = {
                'active': bool(active), 'status': status, 'role': role or 'none', 'code': code,
                'dept': department_id,
            }
        return people

    @api.model
    def _departments(self, scope):
        """{id: {name, type, parent}} gồm cả đơn vị đã lưu trữ (hồ sơ vẫn có thể thuộc về đó)."""
        units = self.env['hr.department'].sudo().with_context({}, active_test=False).search_fetch(
            [('company_id', 'in', [False, scope.company_id])], ['name', 'parent_id', 'unit_type_id'])
        return {unit.id: {'name': unit.name, 'type': unit.unit_type_id.name or '', 'parent': unit.parent_id.id or None}
                for unit in units}

    @api.model
    def _running_concurrent(self, scope):
        self.env.cr.execute("""
            SELECT DISTINCT employee_id FROM edu_hr_concurrent_post
             WHERE date_from <= %s AND (date_to IS NULL OR date_to >= %s) AND NOT COALESCE(ended_by_scope, false)
        """, [scope.today, scope.today])
        return {row[0] for row in self.env.cr.fetchall()}

    @api.model
    def _unit_tree(self, scope, people, departments):
        """Danh sách phẳng theo thứ tự cây: chỉ đơn vị có người (hoặc có đơn vị con có người); đơn vị cha nằm
        ngoài phạm vi không xuất hiện."""
        concurrent = self._running_concurrent(scope)
        allowed = set(departments) if scope.unit_ids is None else set(scope.unit_ids) & set(departments)
        own, running = defaultdict(int), defaultdict(int)
        for employee_id, person in people.items():
            if person['active'] and person['dept'] in allowed:
                own[person['dept']] += 1
                if employee_id in concurrent:
                    running[person['dept']] += 1
        total = defaultdict(int)
        for dept_id, count in own.items():
            node, seen = dept_id, set()
            while node in allowed and node not in seen:
                total[node] += count
                seen.add(node)
                node = departments[node]['parent']
        children = defaultdict(list)
        for dept_id in allowed:
            if total[dept_id]:
                parent = departments[dept_id]['parent']
                children[parent if parent in allowed else None].append(dept_id)
        rows = []

        def walk(parent, depth):
            for dept_id in sorted(children[parent], key=lambda i: (departments[i]['name'].casefold(), i)):
                info = departments[dept_id]
                rows.append({
                    'id': dept_id, 'name': info['name'], 'type': info['type'],
                    'parent_id': info['parent'] if info['parent'] in allowed and total[info['parent']] else None,
                    'depth': depth, 'own': own[dept_id], 'concurrent': running[dept_id], 'total': total[dept_id],
                })
                walk(dept_id, depth + 1)

        walk(None, 0)
        return rows, concurrent

    # ------------------------------------------------------------------
    # Biến động
    # ------------------------------------------------------------------
    @api.model
    def _movement_events(self, scope, people, date_from, date_to):
        """Sự kiện trong kỳ của hồ sơ trong phạm vi. Mỗi nguồn một truy vấn."""
        cr = self.env.cr
        params = {'company': scope.company_id, 'd1': date_from, 'd2': date_to}
        events = []

        def add(kind, day, employee_id, **extra):
            if employee_id in people:
                events.append(dict(kind=kind, day=day, employee_id=employee_id, **extra))

        cr.execute("""
            SELECT e.id, %s AS d FROM hr_employee e
             WHERE e.company_id = %%(company)s AND COALESCE(e.staff_code, '') <> '' AND e.deleted_at IS NULL
               AND %s BETWEEN %%(d1)s AND %%(d2)s
        """ % (_bangkok('e.create_date'), _bangkok('e.create_date')), params)
        for employee_id, day in cr.fetchall():
            add('new_profile', day, employee_id)
        cr.execute("""
            SELECT t.employee_id, t.transfer_type, d.d, t.department_from, t.department_to, t.position_to_id
              FROM edu_hr_transfer t
              CROSS JOIN LATERAL (SELECT COALESCE(t.effective_date, t.applied_date, %s) AS d) d
             WHERE t.state = 'applied' AND t.company_id = %%(company)s AND d.d BETWEEN %%(d1)s AND %%(d2)s
        """ % _bangkok('t.create_date'), params)
        for employee_id, kind, day, dept_from, dept_to, position in cr.fetchall():
            add('promotion' if kind == 'position' else 'transfer_unit', day, employee_id,
                dept_from=dept_from, dept_to=dept_to, position=position)
        cr.execute("""
            SELECT x.employee_id, x.departure_type, d.d
              FROM edu_hr_departure x
              CROSS JOIN LATERAL (SELECT COALESCE(x.effective_date, %s, %s) AS d) d
             WHERE x.state = 'applied' AND x.company_id = %%(company)s AND d.d BETWEEN %%(d1)s AND %%(d2)s
        """ % (_bangkok('x.applied_at'), _bangkok('x.create_date')), params)
        for employee_id, kind, day in cr.fetchall():
            add(kind, day, employee_id)
        cr.execute("""
            SELECT l.employee_id, l.status_to, d.d
              FROM edu_hr_status_log l
              CROSS JOIN LATERAL (SELECT COALESCE(l.effective_date, %s) AS d) d
             WHERE ((l.status_to = 'on_leave') OR (l.status_from = 'on_leave' AND l.status_to = 'active'))
               AND d.d BETWEEN %%(d1)s AND %%(d2)s
        """ % _bangkok('l.create_date'), params)
        for employee_id, status_to, day in cr.fetchall():
            add('on_leave' if status_to == 'on_leave' else 'returned', day, employee_id)
        return events

    @api.model
    def _movement_labels(self):
        return {
            'new_profile': _('Hồ sơ mới tạo (ngày nhập hồ sơ)'), 'transfer_unit': _('Chuyển đơn vị'),
            'promotion': _('Lên chức vụ'), 'resigned': _('Nghỉ việc'), 'retired': _('Nghỉ hưu'),
            'on_leave': _('Tạm nghỉ'), 'returned': _('Trở lại công tác'),
        }

    @api.model
    def _employee_names(self, ids):
        if not ids:
            return {}
        employees = self.env['hr.employee'].sudo().with_context({}, active_test=False).browse(sorted(ids))
        return {employee.id: employee.name for employee in employees}

    @api.model
    def _movement_page(self, scope, people, departments, events, kind, offset):
        order = {name: index for index, name in enumerate(MOVEMENT_KINDS)}
        chosen = [item for item in events if not kind or item['kind'] == kind]
        chosen.sort(key=lambda item: (-item['day'].toordinal(), order[item['kind']], people[item['employee_id']]['code'],
                                      item['employee_id']))
        page = chosen[offset:offset + MOVEMENT_PAGE]
        names = self._employee_names({item['employee_id'] for item in page})
        position_ids = {item['position'] for item in page if item.get('position')}
        positions = {rec.id: rec.name for rec in self.env['edu.hr.position'].sudo().with_context({}, active_test=False)
                     .browse(sorted(position_ids))} if position_ids else {}
        labels = self._movement_labels()
        rows = []
        for item in page:
            person = people[item['employee_id']]
            detail = ''
            if item['kind'] == 'transfer_unit':
                to_name = departments.get(item['dept_to'], {}).get('name', '') if (
                    scope.unit_ids is None or item['dept_to'] in scope.unit_ids) else ''
                if scope.unit_ids is None:
                    detail = '%s → %s' % (departments.get(item['dept_from'], {}).get('name') or '—', to_name or '—')
                else:
                    detail = to_name
            elif item['kind'] == 'promotion':
                detail = positions.get(item['position'], '')
            rows.append({
                'kind': item['kind'], 'label': labels[item['kind']], 'date': item['day'].isoformat(),
                'name': names.get(item['employee_id'], ''), 'staff_code': person['code'],
                'unit': departments.get(person['dept'], {}).get('name') or _('Chưa phân đơn vị'),
                'detail': detail,
            })
        return {'rows': rows, 'total': len(chosen), 'has_next': offset + MOVEMENT_PAGE < len(chosen)}

    # ------------------------------------------------------------------
    # Khen thưởng / kỷ luật
    # ------------------------------------------------------------------
    @api.model
    def _decisions(self, scope, people, departments, kind, date_from, date_to):
        """Danh sách (id, employee_id, loại, ngày, số QĐ) của hồ sơ ĐANG DÙNG trong phạm vi, mới nhất trước."""
        table, type_column, _model = DECISION_KINDS[kind]
        self.env.cr.execute("""
            SELECT r.id, r.employee_id, r.%s, d.d, r.decision_no
              FROM %s r CROSS JOIN LATERAL (SELECT COALESCE(r.date, %s) AS d) d
             WHERE r.company_id = %%s AND d.d BETWEEN %%s AND %%s
             ORDER BY d.d DESC, r.id DESC
        """ % (type_column, table, _bangkok('r.create_date')), [scope.company_id, date_from, date_to])
        return [row for row in self.env.cr.fetchall()
                if row[1] in people and people[row[1]]['active']]

    @api.model
    def _subtree(self, unit_id, departments):
        children = defaultdict(list)
        for dept_id, info in departments.items():
            children[info['parent']].append(dept_id)
        found, stack = set(), [unit_id]
        while stack:
            node = stack.pop()
            if node not in found:
                found.add(node)
                stack.extend(children[node])
        return found

    @api.model
    def list_decisions(self, kind, period=None, unit_id=False, search='', offset=0, grant_id=False):
        scope = self._scope(grant_id)
        if type(kind) is not str or kind not in DECISION_KINDS:
            raise ValidationError(_('Loại quyết định không hợp lệ.'))
        if kind == 'discipline' and not scope.show_discipline:
            raise self._denied()                  # bản đơn vị không có kỷ luật dưới mọi dạng
        _kind, date_from, date_to, _label = self._period(period, scope.today)
        if type(offset) is not int or offset < 0:
            raise ValidationError(_('Vị trí trang không hợp lệ.'))
        if not isinstance(search, str) or len(search) > 100:
            raise ValidationError(_('Từ khóa tìm kiếm không hợp lệ.'))
        people, departments = self._people(scope), self._departments(scope)
        rows = self._decisions(scope, people, departments, kind, date_from, date_to)
        if unit_id is not False:
            if type(unit_id) is not int or unit_id < 1:
                raise ValidationError(_('Đơn vị không hợp lệ.'))
            if scope.unit_ids is not None and unit_id not in scope.unit_ids:
                raise self._denied()
            if unit_id not in departments:
                raise ValidationError(_('Đơn vị không hợp lệ.'))
            subtree = self._subtree(unit_id, departments)
            rows = [row for row in rows if people[row[1]]['dept'] in subtree]
        term = search.strip().casefold()
        if term:
            names = self._employee_names({row[1] for row in rows})
            rows = [row for row in rows if term in names.get(row[1], '').casefold()
                    or term in people[row[1]]['code'].casefold()]
        page = rows[offset:offset + DECISION_PAGE]
        if not term:
            names = self._employee_names({row[1] for row in page})
        records = self.env[DECISION_KINDS[kind][2]].sudo().with_context({}).browse([row[0] for row in page])
        files = {record.id: [{'id': att.id, 'name': att.name} for att in visible_attachments(record)]
                 for record in records}
        return {
            'rows': [{
                'id': row[0], 'name': names.get(row[1], ''), 'staff_code': people[row[1]]['code'],
                'unit': departments.get(people[row[1]]['dept'], {}).get('name') or _('Chưa phân đơn vị'),
                'type': row[2] or '', 'date': row[3].isoformat(), 'decision_no': row[4] or '',
                'files': files.get(row[0], []),
            } for row in page],
            'total': len(rows), 'has_next': offset + DECISION_PAGE < len(rows),
        }

    # ------------------------------------------------------------------
    # RPC chính
    # ------------------------------------------------------------------
    @api.model
    def get_dashboard(self, period=None, grant_id=False):
        scope = self._scope(grant_id)
        kind, date_from, date_to, label = self._period(period, scope.today)
        people, departments = self._people(scope), self._departments(scope)
        units, concurrent = self._unit_tree(scope, people, departments)
        active = [person for person in people.values() if person['active']]
        by_type = {'lecturer': 0, 'staff': 0, 'both': 0, 'none': 0}
        for person in active:
            by_type[person['role'] if person['role'] in by_type else 'none'] += 1
        by_status = {'active': 0, 'on_leave': 0, 'resigned': 0, 'retired': 0}
        for person in people.values():
            if person['active']:
                by_status['on_leave' if person['status'] == 'on_leave' else 'active'] += 1
            elif person['status'] in ('resigned', 'retired'):
                by_status[person['status']] += 1
        totals = {'active': len(active), 'concurrent': len({
            employee_id for employee_id, person in people.items() if person['active'] and employee_id in concurrent})}
        if scope.kind == 'school':
            totals['unassigned'] = sum(1 for person in active if person['dept'] not in departments)
        events = self._movement_events(scope, people, date_from, date_to)
        counts = {name: 0 for name in MOVEMENT_KINDS}
        for item in events:
            counts[item['kind']] += 1
        movements = self._movement_page(scope, people, departments, events, False, 0)
        decisions = {'reward': {'count': len(self._decisions(scope, people, departments, 'reward', date_from, date_to))}}
        if scope.show_discipline:
            decisions['discipline'] = {
                'count': len(self._decisions(scope, people, departments, 'discipline', date_from, date_to))}
        return {
            'scope': {'kind': scope.kind, 'label': scope.label, 'manager': scope.kind == 'school' and not scope.grant_id},
            'period': {'kind': kind, 'from': date_from.isoformat(), 'to': date_to.isoformat(), 'label': label},
            'totals': totals, 'by_type': by_type, 'by_status': by_status, 'units': units,
            'movements': {'counts': counts, 'total': len(events), 'rows': movements['rows'],
                          'has_next': movements['has_next']},
            'decisions': decisions,
            'filters': {'units': [{'id': row['id'], 'name': row['name']} for row in units]},
        }

    @api.model
    def list_movements(self, period=None, offset=0, kind=False, grant_id=False):
        scope = self._scope(grant_id)
        _kind, date_from, date_to, _label = self._period(period, scope.today)
        if type(offset) is not int or offset < 0:
            raise ValidationError(_('Vị trí trang không hợp lệ.'))
        if kind in (None, False):
            kind = False
        elif type(kind) is not str or kind not in MOVEMENT_KINDS:
            raise ValidationError(_('Loại biến động không hợp lệ.'))
        people, departments = self._people(scope), self._departments(scope)
        events = self._movement_events(scope, people, date_from, date_to)
        return self._movement_page(scope, people, departments, events, kind, offset)
