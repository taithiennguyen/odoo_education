"""Báo cáo và dashboard NCKH (tài liệu 15 mục 5, 6; GĐ3, GĐ4).

* Admin kiêm Phụ trách: toàn trường, có danh sách từng người.
* Người giữ quyền theo phạm vi đơn vị (Trưởng/Phó, Thư ký khoa): chỉ nhân sự trong phạm vi, có danh sách từng người.
* Hiệu trưởng, Phó Hiệu trưởng (GĐ4): toàn trường nhưng **chỉ số liệu tổng hợp** (không có danh sách từng người,
  không xem chi tiết bản ghi).

Đơn vị của một dòng tổng hợp: năm học đã khóa đọc đơn vị đã chụp khi khóa; năm chưa khóa đọc đơn vị chính hiện tại.

Người dùng luôn lấy từ `env.user`; số liệu đọc bằng sudo sau khi đã giới hạn theo phạm vi ở máy chủ.
"""
from odoo import _, api, models
from odoo.exceptions import AccessError

from .research_service import _Actor

MAX_PEOPLE = 200


class EduHrResearchReport(models.AbstractModel):
    _name = 'edu.hr.research.report'
    _description = 'Báo cáo NCKH'

    @api.model
    def _actor(self):
        actor = _Actor(self)
        if not actor.can_report:
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự, người giữ quyền theo phạm vi đơn vị, Hiệu trưởng và '
                                'Phó Hiệu trưởng xem được thống kê NCKH.'))
        return actor

    @api.model
    def _scope_employees(self, actor, year):
        """Nhân sự thuộc phạm vi của người xem trong năm học này; None = không giới hạn (Admin, Hiệu trưởng).

        Năm đã khóa: theo đơn vị đã chụp khi khóa (người đã chuyển đi vẫn thuộc đơn vị cũ, người mới chuyển đến chưa tính);
        người chưa có ảnh chụp (không có dòng tổng hợp) theo đơn vị chính hiện tại.
        """
        if actor.admin or actor.school_view:
            return None
        ids = set(actor.scope_ids)
        if year.state == 'locked':
            frozen = self.env['edu.hr.research.summary'].sudo().search([('year_id', '=', year.id), ('unit_frozen', '=', True)])
            inside = {row.employee_id.id for row in frozen if row.department_id.id in actor.unit_ids}
            ids = (ids - set(frozen.employee_id.ids)) | inside
        return ids

    @api.model
    def get_report(self, year_id=False):
        actor = self._actor()
        service = self.env['edu.hr.research.service']
        years, year = service._year(year_id)
        result = {
            'years': [{'id': y.id, 'name': y.name, 'state': y.state} for y in years],
            'year_id': year.id or False, 'year_state': year.state or '',
            'scope': 'school' if actor.admin else ('summary' if actor.school_view else 'unit'),
            'totals': {}, 'units': [], 'groups': [], 'states': [], 'people': [], 'people_truncated': False,
        }
        if not year:
            return result
        Summary = self.env['edu.hr.research.summary'].sudo()
        domain = [('year_id', '=', year.id), ('company_id', 'in', [False, actor.company_id])]
        employees = self._scope_employees(actor, year)
        if employees is not None:
            domain.append(('employee_id', 'in', sorted(employees)))
        rows = Summary.search(domain)
        counts = {key: len(rows.filtered(lambda r, k=key: r.result == k)) for key in ('done', 'not_done', 'no_quota')}
        judged = counts['done'] + counts['not_done']
        result['totals'] = {
            'people': len(rows), 'total_hours': round(sum(rows.mapped('total_hours')), 2),
            'effective_quota': round(sum(rows.mapped('effective_quota')), 2),
            'surplus_hours': round(sum(rows.mapped('surplus_hours')), 2),
            'done': counts['done'], 'not_done': counts['not_done'], 'no_quota': counts['no_quota'],
            'completion_rate': round(100.0 * counts['done'] / judged, 1) if judged else None,
        }
        result['units'] = self._units(actor, rows)
        result['groups'] = self._groups(actor, year, employees)
        result['states'] = self._states(actor, year, employees)
        if actor.school_view and not actor.admin:
            return result                       # Hiệu trưởng, Phó Hiệu trưởng: chỉ số liệu tổng hợp
        people = rows.sorted(lambda r: (r.employee_id.name or '').lower())
        result['people_truncated'] = len(people) > MAX_PEOPLE
        result['people'] = [{
            'id': row.id, 'name': row.employee_id.name, 'unit': row.department_id.name or '',
            'quota': row.quota, 'effective_quota': round(row.effective_quota, 2),
            'total_hours': round(row.total_hours, 2), 'balance': round(row.balance, 2),
            'result': row.result, 'reduction_rate': row.reduction_rate,
        } for row in people[:MAX_PEOPLE]]
        return result

    @api.model
    def _units(self, actor, rows):
        """Gộp theo Khoa/Viện (toàn trường) hoặc theo đơn vị chính (người giữ quyền đơn vị)."""
        units = {}
        for row in rows:
            unit = row.faculty_id if (actor.admin or actor.school_view) else row.department_id
            key = unit.id or 0
            item = units.setdefault(key, {
                'id': key, 'name': unit.name or _('Chưa rõ đơn vị'), 'people': 0, 'total_hours': 0.0,
                'done': 0, 'not_done': 0, 'no_quota': 0})
            item['people'] += 1
            item['total_hours'] += row.total_hours
            item[row.result] += 1
        top = max((item['total_hours'] for item in units.values()), default=0.0)
        out = []
        for item in sorted(units.values(), key=lambda it: (-it['total_hours'], it['name'])):
            judged = item['done'] + item['not_done']
            item['total_hours'] = round(item['total_hours'], 2)
            item['completion_rate'] = round(100.0 * item['done'] / judged, 1) if judged else None
            item['bar'] = round(100.0 * item['total_hours'] / top, 1) if top else 0.0
            out.append(item)
        return out

    @api.model
    def _groups(self, actor, year, employees=None):
        domain = [('year_id', '=', year.id), ('record_state', '=', 'approved'), ('record_id.hcmute_affiliated', '=', True),
                  ('company_id', 'in', [False, actor.company_id])]
        if employees is not None:
            domain.append(('employee_id', 'in', sorted(employees)))
        data = self.env['edu.hr.research.participant'].sudo()._read_group(
            domain, ['group_id'], ['counted_hours:sum', '__count'])
        top = max((hours or 0.0 for _group, hours, _count in data), default=0.0)
        rows = [{'id': group.id or 0, 'name': group.name or _('Chưa phân nhóm'), 'total_hours': round(hours or 0.0, 2),
                 'participations': count, 'bar': round(100.0 * (hours or 0.0) / top, 1) if top else 0.0}
                for group, hours, count in data]
        return sorted(rows, key=lambda r: (-r['total_hours'], r['name']))

    @api.model
    def _states(self, actor, year, employees=None):
        domain = [('year_id', '=', year.id), ('company_id', 'in', [False, actor.company_id])]
        if employees is not None:
            domain.append(('declarant_id', 'in', sorted(employees)))
        data = dict(self.env['edu.hr.research.record'].sudo()._read_group(domain, ['state'], ['__count']))
        labels = dict(self.env['edu.hr.research.record']._fields['state'].selection)
        return [{'state': key, 'label': labels[key], 'count': data.get(key, 0)}
                for key in ('draft', 'submitted', 'returned', 'approved')]


class ReportResearchYear(models.AbstractModel):
    """Dữ liệu cho báo cáo in "Tổng hợp giờ NCKH năm học" (chỉ Admin kiêm Phụ trách)."""
    _name = 'report.edu_hr_research.report_research_year'
    _description = 'Báo cáo in tổng hợp NCKH năm học'

    @api.model
    def _get_report_values(self, docids, data=None):
        if not self.env.user._edu_is_hr_admin():
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự được in báo cáo tổng hợp NCKH.'))
        years = self.env['edu.hr.academic.year'].browse(docids).exists()
        report = self.env['edu.hr.research.report']
        actor = _Actor(report)
        pages = []
        for year in years:
            rows = self.env['edu.hr.research.summary'].sudo().search([('year_id', '=', year.id)])
            pages.append({
                'year': year,
                'units': report._units(actor, rows),
                'groups': report._groups(actor, year, None),
                'rows': rows.sorted(lambda r: (r.faculty_id.name or '', r.employee_id.name or '')),
            })
        return {'doc_ids': docids, 'doc_model': 'edu.hr.academic.year', 'docs': years, 'pages': pages,
                'result_labels': dict(self.env['edu.hr.research.summary']._fields['result'].selection)}
