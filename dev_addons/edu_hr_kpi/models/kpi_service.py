"""Dịch vụ RPC KPI cho nhân sự và đơn vị đánh giá (tiến trình 8.x).

Nguyên tắc giống `edu.hr.research.service`:
* Người dùng luôn lấy từ `env.user`; không tin `employee_id` hay vai do máy khách gửi.
* Tham số được kiểm kiểu; khóa gửi lên theo danh sách cho phép (đóng).
* Quyền tính ở máy chủ cho từng phiếu (`_caps`); ghi thật bằng sudo trong cổng `kpi_operation` sau khi kiểm quyền.
* Phạm vi đơn vị: đơn vị **chụp trên phiếu** (`department_id`) nằm trong phạm vi quyền của người gọi
  (`_Actor.unit_ids`, dùng lại `edu.hr.scoped.profile` của edu_hr).
* Phiếu KPI là dữ liệu nhạy cảm: chỉ chủ phiếu, người có quyền đánh giá phiếu đó và Admin xem. Hiệu trưởng/Phó Hiệu
  trưởng không xem phiếu. Chủ phiếu chỉ thấy kết quả xác nhận, điểm đơn vị, điểm cuối, xếp loại và nhận xét sau khi
  kỳ đã khóa. Phiếu của người đang giữ vai quyền theo phạm vi chỉ Admin đánh giá; không ai đánh giá phiếu của chính mình
  (trừ Admin, có ghi nhật ký).
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError

from odoo.addons.edu_hr_research.models.research_service import _Actor

from .kpi_criterion import MEASURES
from .kpi_gate import kpi_operation
from .kpi_sheet import MAX_COMMENT, MAX_REASON, SELF_STATES, SHEET_STATES
from .kpi_sheet_line import MAX_VALUE
from .kpi_template import STAFF_GROUPS

PAGE_SIZE = 50
MAX_LINES = 100
STATE_BADGE = {'in_progress': 'gone', 'submitted': 'wait', 'returned': 'stop', 'evaluated': 'ok', 'locked': 'ok'}
VALUE_KEYS = {'line_id', 'value'}


class EduHrKpiService(models.AbstractModel):
    _name = 'edu.hr.kpi.service'
    _description = 'Dịch vụ KPI'

    # ------------------------------------------------------------------
    # Kiểm tra tham số (dùng lại bộ kiểm của dịch vụ NCKH)
    # ------------------------------------------------------------------
    @api.model
    def _research(self):
        return self.env['edu.hr.research.service']

    @api.model
    def _values(self, payload, minimum_items=0):
        """Danh sách [{'line_id': int, 'value': số}] → {line_id: float}; khóa lạ, trùng dòng hoặc kiểu sai bị từ chối."""
        if not isinstance(payload, list) or len(payload) > MAX_LINES or len(payload) < minimum_items:
            raise ValidationError(_('Danh sách kết quả không hợp lệ.'))
        result = {}
        for item in payload:
            if not isinstance(item, dict) or set(item) != VALUE_KEYS:
                raise ValidationError(_('Danh sách kết quả không hợp lệ.'))
            line_id = self._research()._int(item['line_id'], _('Mã dòng phiếu'))
            if line_id in result:
                raise ValidationError(_('Mỗi tiêu chí chỉ nhập một lần.'))
            result[line_id] = self._research()._number(item['value'], _('Kết quả'), 0, MAX_VALUE)
        return result

    # ------------------------------------------------------------------
    # Quyền theo phiếu
    # ------------------------------------------------------------------
    @api.model
    def _caps(self, actor, sheet):
        mine = bool(actor.me) and sheet.employee_id == actor.me
        in_scope = sheet.department_id.id in actor.unit_ids
        holder = sheet.employee_id.id in self._research()._holder_ids(sheet.employee_id)
        running = sheet.period_id.state == 'running'
        can_view = actor.admin or mine or (in_scope and not holder)
        evaluator = running and sheet.state == 'submitted' and (actor.admin or (in_scope and not mine and not holder))
        owner_edit = mine and running and sheet.state in SELF_STATES
        return {
            'view': can_view,
            'edit': owner_edit,
            'submit': owner_edit,
            'evaluate': evaluator,
            'return': evaluator,
            'mine': mine,
            # Chủ phiếu (không phải Admin) chỉ thấy kết quả xác nhận sau khi kỳ khóa.
            'results': can_view and (actor.admin or not mine or sheet.state == 'locked'),
            'admin_only': holder and not actor.admin,
        }

    @api.model
    def _load(self, actor, sheet_id, need=None):
        """Đọc phiếu bằng sudo và kiểm quyền; không phân biệt "không có" với "không được xem"."""
        sheet_id = self._research()._int(sheet_id, _('Mã phiếu'))
        sheet = self.env['edu.hr.kpi.sheet'].sudo().search([
            ('id', '=', sheet_id), ('company_id', 'in', [False, actor.company_id])], limit=1)
        caps = self._caps(actor, sheet) if sheet else {}
        if not sheet or not caps.get('view'):
            raise AccessError(_('Không có quyền truy cập phiếu KPI này.'))
        if need and not caps.get(need):
            raise AccessError(_('Bạn không có quyền thực hiện thao tác này trên phiếu KPI.'))
        return sheet, caps

    # ------------------------------------------------------------------
    # Dữ liệu trả về
    # ------------------------------------------------------------------
    @api.model
    def _sheet_row(self, actor, sheet, caps):
        states = dict(SHEET_STATES)
        row = {
            'id': sheet.id, 'period': {'id': sheet.period_id.id, 'name': sheet.period_id.name},
            'employee': {'id': sheet.employee_id.id, 'name': sheet.employee_id.name},
            'staff_group': sheet.staff_group, 'staff_group_label': dict(STAFF_GROUPS)[sheet.staff_group],
            'department': sheet.department_id.name or '', 'state': sheet.state, 'state_label': states[sheet.state],
            'badge': STATE_BADGE[sheet.state], 'self_overdue': sheet.self_overdue, 'unit_overdue': sheet.unit_overdue,
            'self_score': sheet.self_score,
            'submitted_at': fields.Datetime.to_string(sheet.submitted_at) if sheet.submitted_at else '',
            'caps': {key: bool(value) for key, value in caps.items()},
        }
        if caps['results'] and sheet.evaluated_at:
            row.update({
                'unit_score': sheet.unit_score, 'final_score': sheet.final_score, 'rating': sheet.rating_name or '',
                'evaluated_at': fields.Datetime.to_string(sheet.evaluated_at),
                'evaluator': sheet.evaluator_id.name or '',
            })
        return row

    @api.model
    def _detail(self, actor, sheet, caps):
        data = self._sheet_row(actor, sheet, caps)
        measures = dict(MEASURES)
        show_results = caps['results']
        lines = []
        for line in sheet.line_ids.sorted(lambda l: (l.sequence, l.id)):
            manual = line.source == 'manual'
            item = {
                'id': line.id, 'code': line.code, 'name': line.name, 'measure': line.measure,
                'measure_label': measures[line.measure], 'uom': line.uom or '', 'source': line.source,
                'weight': line.weight, 'target': line.target, 'self_points': line.self_points,
                'self_ratio': line.self_ratio, 'can_edit': bool(caps['edit'] and manual),
                'can_confirm': bool(caps['evaluate'] and manual),
            }
            if manual:
                item['self_value'] = line.self_value
            else:
                item['research_value'] = line.research_value
                item['overridden'] = line.overridden
                if line.overridden:
                    item['override_value'] = line.override_value
                    item['override_reason'] = line.override_reason
            if show_results:
                item['unit_points'] = line.unit_points
                if manual:
                    item['unit_value'] = line.unit_value
            lines.append(item)
        data.update({
            'lines': lines,
            'return_reason': sheet.return_reason or '' if sheet.state == 'returned' or not caps['mine'] else '',
            'comment': (sheet.comment or '') if show_results and sheet.evaluated_at else '',
        })
        return data

    @api.model
    def _periods(self, actor):
        domain = [('company_id', 'in', [False, actor.company_id])]
        if not actor.admin:
            domain.append(('state', '!=', 'draft'))
        return self.env['edu.hr.kpi.period'].sudo().search(domain, order='year_id desc, id desc')

    @api.model
    def _period(self, actor, period_id=None):
        periods = self._periods(actor)
        if period_id in (None, False):
            return periods, (periods.filtered(lambda p: p.state == 'running') or periods)[:1]
        period_id = self._research()._int(period_id, _('Kỳ đánh giá'))
        period = periods.filtered(lambda p: p.id == period_id)
        if not period:
            raise AccessError(_('Không tìm thấy kỳ đánh giá.'))
        return periods, period

    @api.model
    def _period_row(self, period):
        return {
            'id': period.id, 'name': period.name, 'year': period.year_id.name, 'state': period.state,
            'state_label': dict(period._fields['state']._description_selection(self.env))[period.state],
            'self_deadline': fields.Date.to_string(period.self_deadline) if period.self_deadline else '',
            'unit_deadline': fields.Date.to_string(period.unit_deadline) if period.unit_deadline else '',
        }

    # ------------------------------------------------------------------
    # RPC
    # ------------------------------------------------------------------
    @api.model
    def get_overview(self, period_id=False):
        """Kỳ đang xem, phiếu của chính mình, và có làm đơn vị đánh giá hay không."""
        actor = _Actor(self)
        periods, period = self._period(actor, period_id)
        mine = []
        if period and actor.me:
            for sheet in self.env['edu.hr.kpi.sheet'].sudo().search([
                    ('period_id', '=', period.id), ('employee_id', '=', actor.me.id)]):
                mine.append(self._sheet_row(actor, sheet, self._caps(actor, sheet)))
        return {
            'periods': [self._period_row(p) for p in periods],
            'period': self._period_row(period) if period else False,
            'my_sheets': mine,
            'can_evaluate': bool(actor.admin or actor.unit_ids),
            'can_report': bool(actor.admin or actor.unit_ids or actor.school_view),
            'is_admin': actor.admin,
        }

    @api.model
    def list_unit_sheets(self, period_id=False, state=None, page=1):
        """Phiếu trong phạm vi của người đánh giá (Admin: toàn trường)."""
        actor = _Actor(self)
        if not (actor.admin or actor.unit_ids):
            raise AccessError(_('Bạn không có quyền xem phiếu KPI của đơn vị.'))
        page = self._research()._int(page, _('Trang'))
        valid_states = dict(SHEET_STATES)
        if state not in (None, False) and state not in valid_states:
            raise ValidationError(_('Trạng thái không hợp lệ.'))
        _periods, period = self._period(actor, period_id)
        if not period:
            return {'period': False, 'rows': [], 'total': 0, 'page': page, 'page_size': PAGE_SIZE}
        domain = [('period_id', '=', period.id)]
        if not actor.admin:
            domain.append(('department_id', 'in', list(actor.unit_ids)))
        if state:
            domain.append(('state', '=', state))
        sheets = self.env['edu.hr.kpi.sheet'].sudo().search(domain)
        holders = self._research()._holder_ids(sheets.employee_id) if not actor.admin else set()
        # Người đánh giá không thấy phiếu của người giữ vai quyền (chỉ Admin) và phiếu của chính mình (xem ở "Phiếu của tôi").
        visible = [(sheet, self._caps(actor, sheet)) for sheet in sheets
                   if actor.admin or (sheet.employee_id.id not in holders and sheet.employee_id != actor.me)]
        total = len(visible)
        window = visible[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]
        return {
            'period': self._period_row(period), 'total': total, 'page': page, 'page_size': PAGE_SIZE,
            'rows': [self._sheet_row(actor, sheet, caps) for sheet, caps in window if caps['view']],
        }

    @api.model
    def get_sheet(self, sheet_id):
        actor = _Actor(self)
        sheet, caps = self._load(actor, sheet_id)
        return self._detail(actor, sheet, caps)

    @api.model
    def save_self(self, sheet_id, values):
        """Chủ phiếu nhập kết quả tự khai của các tiêu chí nhập tay. Không lưu được nếu phiếu đã gửi hoặc kỳ đã khóa."""
        actor = _Actor(self)
        sheet, caps = self._load(actor, sheet_id, 'edit')
        values = self._values(values)
        manual = sheet.line_ids.filtered(lambda line: line.source == 'manual')
        if not set(values) <= set(manual.ids):
            raise ValidationError(_('Chỉ nhập được kết quả của các tiêu chí nhập tay thuộc phiếu này.'))
        with kpi_operation(self.env):
            for line in manual.filtered(lambda l: l.id in values):
                line.write({'self_value': values[line.id]})
        return self._detail(actor, sheet, self._caps(actor, sheet))

    @api.model
    def submit_sheet(self, sheet_id):
        actor = _Actor(self)
        sheet, caps = self._load(actor, sheet_id, 'submit')
        sheet._do_submit()
        return self._detail(actor, sheet, self._caps(actor, sheet))

    @api.model
    def evaluate_sheet(self, sheet_id, values, comment=None):
        """Đơn vị (hoặc Admin) xác nhận kết quả từng tiêu chí nhập tay và nhận xét."""
        actor = _Actor(self)
        sheet, caps = self._load(actor, sheet_id, 'evaluate')
        values = self._values(values, minimum_items=0)
        comment = self._research()._text(comment, _('Nhận xét'), MAX_COMMENT)
        if caps['mine']:
            sheet.message_post(body=_('Admin tự đánh giá phiếu KPI của chính mình.'))
        sheet._do_evaluate(values, comment)
        return self._detail(actor, sheet, self._caps(actor, sheet))

    @api.model
    def return_sheet(self, sheet_id, reason):
        actor = _Actor(self)
        sheet, caps = self._load(actor, sheet_id, 'return')
        reason = self._research()._text(reason, _('Lý do trả lại'), MAX_REASON, required=True)
        sheet._do_return(reason)
        return self._detail(actor, sheet, self._caps(actor, sheet))
