"""Báo cáo KPI theo kỳ (tiến trình 6.0 mở rộng).

Phạm vi theo vai (kiểm ở máy chủ, người dùng lấy từ `env.user`):
* Admin kiêm Phụ trách: toàn trường, nhóm theo Khoa/Viện, có danh sách từng người (tối đa `MAX_PEOPLE`);
* Trưởng/Phó đơn vị, Thư ký khoa: các phiếu có đơn vị chụp nằm trong phạm vi, nhóm theo đơn vị, có danh sách từng người
  (trừ phiếu của người giữ vai quyền và phiếu của chính mình, giống màn hình đánh giá);
* Hiệu trưởng, Phó Hiệu trưởng: toàn trường nhưng **chỉ số liệu tổng hợp**, không danh sách từng người;
* người khác: bị từ chối.
Điểm cuối, xếp loại và các số trung bình chỉ tính trên phiếu **đã được đơn vị đánh giá**.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError

from odoo.addons.edu_hr_research.models.research_service import _Actor

from .kpi_sheet import SHEET_STATES
from .kpi_template import STAFF_GROUPS

MAX_PEOPLE = 300
EVALUATED = ('evaluated', 'locked')


def _percent(part, whole):
    return round(100.0 * part / whole, 1) if whole else None


class EduHrKpiReport(models.AbstractModel):
    _name = 'edu.hr.kpi.report'
    _description = 'Báo cáo KPI'

    @api.model
    def _scope(self, actor):
        if actor.admin:
            return 'school'
        if actor.unit_ids:
            return 'unit'
        if actor.school_view:
            return 'summary'
        raise AccessError(_('Bạn không có quyền xem báo cáo KPI.'))

    @api.model
    def get_report(self, period_id=False):
        service = self.env['edu.hr.kpi.service']
        actor = _Actor(service)
        scope = self._scope(actor)
        periods, period = service._period(actor, period_id)
        base = {
            'scope': scope, 'periods': [service._period_row(p) for p in periods],
            'period': service._period_row(period) if period else False,
        }
        if not period:
            return dict(base, totals=self._totals(self.env['edu.hr.kpi.sheet']), states=[], ratings=[], groups=[],
                        units=[], people=[], people_truncated=False, admin_only_count=0)
        domain = [('period_id', '=', period.id)]
        if scope == 'unit':
            domain.append(('department_id', 'in', list(actor.unit_ids)))
        sheets = self.env['edu.hr.kpi.sheet'].sudo().search(domain)
        data = dict(base, totals=self._totals(sheets), states=self._states(sheets),
                    ratings=self._ratings(sheets), groups=self._groups(sheets),
                    units=self._units(sheets, by_faculty=scope != 'unit'), people=[], people_truncated=False,
                    admin_only_count=0)
        if scope != 'summary':
            data['people'], data['people_truncated'], data['admin_only_count'] = self._people(service, actor, sheets)
        return data

    # ------------------------------------------------------------------
    @api.model
    def _evaluated(self, sheets):
        return sheets.filtered(lambda sheet: sheet.evaluated_at and sheet.state in EVALUATED)

    @api.model
    def _totals(self, sheets):
        evaluated = self._evaluated(sheets)
        scores = evaluated.mapped('final_score')
        return {
            'sheets': len(sheets), 'evaluated': len(evaluated),
            'waiting': len(sheets.filtered(lambda sheet: sheet.state == 'submitted')),
            'completion_rate': _percent(len(evaluated), len(sheets)),
            'average_score': round(sum(scores) / len(scores), 2) if scores else None,
        }

    @api.model
    def _states(self, sheets):
        counts = {}
        for sheet in sheets:
            counts[sheet.state] = counts.get(sheet.state, 0) + 1
        return [{'state': code, 'label': label, 'count': counts.get(code, 0)} for code, label in SHEET_STATES]

    @api.model
    def _ratings(self, sheets):
        """Phân bố xếp loại của phiếu đã đánh giá; mức xếp theo điểm cao nhất của thang (cao → thấp)."""
        evaluated = self._evaluated(sheets)
        top, counts = {}, {}
        for sheet in evaluated:
            name = sheet.rating_name or _('Chưa có thang')
            counts[name] = counts.get(name, 0) + 1
            bands = sheet.template_id.sudo().band_ids.filtered(lambda band: band.name == sheet.rating_name)
            top[name] = max([top.get(name, -1)] + bands.mapped('score_to'))
        total = len(evaluated)
        peak = max(counts.values()) if counts else 0
        return [{'name': name, 'count': counts[name], 'percent': _percent(counts[name], total),
                 'bar': _percent(counts[name], peak)} for name in sorted(counts, key=lambda n: (-top[n], n))]

    @api.model
    def _groups(self, sheets):
        labels = dict(STAFF_GROUPS)
        rows = []
        for code, label in labels.items():
            part = sheets.filtered(lambda sheet: sheet.staff_group == code)
            if part:
                rows.append(dict(self._totals(part), staff_group=code, label=label))
        return rows

    @api.model
    def _units(self, sheets, by_faculty):
        """Nhóm theo Khoa/Viện (toàn trường) hoặc theo đơn vị chụp trên phiếu (trong phạm vi)."""
        def key(sheet):
            department = sheet.department_id
            return (department.faculty_id or department) if by_faculty else department
        rows = []
        for unit, group in sheets.grouped(key).items():
            totals = self._totals(group)
            rows.append(dict(totals, id=unit.id, name=unit.complete_name or unit.name or _('Chưa có đơn vị')))
        peak = max([row['evaluated'] for row in rows] + [0])
        for row in rows:
            row['bar'] = _percent(row['evaluated'], peak)
        return sorted(rows, key=lambda row: row['name'])

    @api.model
    def _people(self, service, actor, sheets):
        """Danh sách từng người: người đánh giá không thấy phiếu của người giữ vai quyền và phiếu của chính mình.

        Trả thêm số phiếu bị ẩn vì lý do đó (do Admin đánh giá) để báo cáo ghi chú; tổng số liệu vẫn tính đủ các phiếu này.
        """
        holders = set() if actor.admin else service._research()._holder_ids(sheets.employee_id)
        rows, hidden = [], 0
        for sheet in sheets.sorted(lambda s: (s.department_id.complete_name or '', s.employee_id.name or '')):
            if not actor.admin and (sheet.employee_id.id in holders or sheet.employee_id == actor.me):
                hidden += 1
                continue
            rows.append({
                'id': sheet.id, 'name': sheet.employee_id.name, 'staff_group': dict(STAFF_GROUPS)[sheet.staff_group],
                'unit': sheet.department_id.complete_name or '', 'state': dict(SHEET_STATES)[sheet.state],
                'self_score': sheet.self_score,
                'final_score': sheet.final_score if sheet.evaluated_at else None,
                'rating': sheet.rating_name or '' if sheet.evaluated_at else '',
            })
        return rows[:MAX_PEOPLE], len(rows) > MAX_PEOPLE, hidden
