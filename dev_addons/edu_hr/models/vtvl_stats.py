# -*- coding: utf-8 -*-
"""A7 – Thống kê VTVL và bậc nghề nghiệp (mục 4.6 yêu cầu), một tab của dashboard nhân sự. Chỉ mã: không bảng, không dữ liệu.

Chỉ Admin kiêm Phụ trách (`res.users._edu_is_hr_admin()`); kiểm ở máy chủ trong từng lần gọi.

Cách tính (cùng cách đếm với báo cáo A4 `edu.hr.grade.quota._edu_counts`): nhân sự có mã nhân sự, đang công tác hoặc tạm nghỉ.
- **Số người** là số người KHÔNG trùng; **số lượt vị trí** là số vị trí mà họ giữ. Một người giữ chức vụ quản lý (chức vụ trên
  hồ sơ và kiêm nhiệm đang hiệu lực, mỗi chức vụ có một mã QL) VÀ có VTVL chuyên môn/hỗ trợ trên hồ sơ thì là một người
  nhưng hai lượt (hoặc hơn). Vì vậy tổng ba nhóm QL, CM, HT có thể lớn hơn số người.
- Bậc chỉ có ý nghĩa với VTVL chuyên môn/hỗ trợ có bậc riêng; VTVL "giữ bậc đang giữ" không bị coi là thiếu bậc.
- Phần "so với tỷ lệ" là báo cáo A4 nguyên văn (`_edu_lines`), tính toàn trường: không đổi theo bộ lọc đơn vị
  (tỷ lệ và biên chế của Phụ lục II là của cả trường); biên chế là số MINH HỌA.
"""
from odoo import _, api, models
from odoo.exceptions import AccessError, ValidationError

from ..dates import bangkok_today
from .grade_quota import COUNTED_STATES, ILLUSTRATIVE_LABEL, YEAR_FIRST, YEAR_LAST

GROUPS = (('QL', 'Quản lý'), ('CM', 'Chuyên môn, nghiệp vụ'), ('HT', 'Hỗ trợ'))


class EduHrVtvlStats(models.AbstractModel):
    _name = 'edu.hr.vtvl.stats'
    _description = 'Thống kê VTVL và bậc'

    @api.model
    def _require_admin(self):
        if not self.env.user._edu_is_hr_admin():
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự được xem thống kê VTVL và bậc.'))

    @api.model
    def _check_filters(self, year, unit_id, vtvl_id):
        if year in (None, False):
            year = self.env['edu.hr.grade.quota']._edu_default_year()
        if type(year) is not int or not YEAR_FIRST <= year <= YEAR_LAST:
            raise ValidationError(_('Năm phải từ %(first)s đến %(last)s.', first=YEAR_FIRST, last=YEAR_LAST))
        for value in (unit_id, vtvl_id):
            if value is not False and value is not None and (type(value) is not int or value < 1):
                raise ValidationError(_('Bộ lọc không hợp lệ.'))
        return year, unit_id or False, vtvl_id or False

    @api.model
    def _people(self, unit_id):
        domain = [('staff_code', '!=', False), ('work_status', 'in', COUNTED_STATES)]
        employees = self.env['hr.employee'].sudo().search(domain)
        if unit_id:
            units = self.env['hr.department'].sudo().with_context(active_test=False).search([('id', 'child_of', unit_id)])
            employees = employees.filtered(lambda emp: emp.department_id in units)
        return employees

    @api.model
    def _running_ql_posts(self, employees):
        """{employee_id: [vtvl QL của các kiêm nhiệm đang hiệu lực]} (ngày Bangkok; không tin `state` lưu sẵn)."""
        today = bangkok_today(self.env)
        posts = self.env['edu.hr.concurrent.post'].sudo().search(
            [('employee_id', 'in', employees.ids), ('position_id.vtvl_id', '!=', False)])
        result = {}
        for post in posts:
            if post._edu_target_state(today) == 'running':
                result.setdefault(post.employee_id.id, []).append(post.position_id.vtvl_id)
        return result

    @api.model
    def get_filters(self):
        self._require_admin()
        units = self.env['hr.department'].sudo().search([]).sorted(lambda unit: (unit.complete_name or unit.name or '', unit.id))
        vtvls = self.env['edu.hr.vtvl'].sudo().search([])
        return {
            'years': [{'year': year, 'label': '%s (thực trạng)' % year if year == YEAR_FIRST else str(year)}
                      for year in range(YEAR_FIRST, YEAR_LAST + 1)],
            'default_year': self.env['edu.hr.grade.quota']._edu_default_year(),
            'units': [{'id': unit.id, 'name': unit.complete_name or unit.name} for unit in units],
            'vtvls': [{'id': vtvl.id, 'code': vtvl.code, 'name': '%s – %s' % (vtvl.code, vtvl.title)} for vtvl in vtvls],
        }

    @api.model
    def get_stats(self, year=None, unit_id=False, vtvl_id=False):
        self._require_admin()
        year, unit_id, vtvl_id = self._check_filters(year, unit_id, vtvl_id)
        Vtvl = self.env['edu.hr.vtvl'].sudo()
        employees = self._people(unit_id)
        ql_running = self._running_ql_posts(employees)
        vtvls = Vtvl.search([])
        vtvl_by_id = {vtvl.id: vtvl for vtvl in vtvls}
        selected = vtvl_by_id.get(vtvl_id)

        # Với mỗi người: VTVL chuyên môn/hỗ trợ + bậc trên hồ sơ, các VTVL quản lý (chức vụ chính + kiêm nhiệm đang hiệu lực).
        holders = {vtvl.id: [] for vtvl in vtvls}                                    # {mã: [(người, bậc hoặc None)]}
        positions = {code: 0 for code, _label in GROUPS}
        people_in_group = {code: set() for code, _label in GROUPS}
        included = with_vtvl = without_vtvl = needs_grade = graded = ungraded = no_grade_needed = 0
        for emp in employees:
            ql_list = ([emp.position_id.vtvl_id] if emp.position_id.vtvl_id else []) + ql_running.get(emp.id, [])
            main = emp.vtvl_id
            if selected and selected not in ql_list and selected != main:
                continue
            included += 1
            for ql in ql_list:
                holders[ql.id].append((emp.id, None))
                positions['QL'] += 1
                people_in_group['QL'].add(emp.id)
            if main:
                with_vtvl += 1
                holders[main.id].append((emp.id, emp.grade_id.level or None))
                positions[main.vtvl_group] += 1
                people_in_group[main.vtvl_group].add(emp.id)
                if main.grade_mode == 'own' and main.grade_ids:
                    needs_grade += 1
                    if emp.grade_id:
                        graded += 1
                    else:
                        ungraded += 1
                else:
                    no_grade_needed += 1
            elif not selected:
                without_vtvl += 1
        total = included
        any_vtvl = set().union(*people_in_group.values())

        codes, grades = [], {level: 0 for level in range(1, 6)}
        for vtvl in vtvls:
            rows = holders[vtvl.id]
            if not rows:
                continue
            by_grade = {level: 0 for level in range(1, 6)}
            missing = 0
            for _emp, level in rows:
                if vtvl.vtvl_group == 'QL':
                    continue
                if level:
                    by_grade[level] += 1
                    grades[level] += 1
                elif vtvl.grade_mode == 'own' and vtvl.grade_ids:
                    missing += 1
            codes.append({
                'id': vtvl.id, 'code': vtvl.code, 'group': vtvl.vtvl_group, 'title': vtvl.title, 'name': vtvl.name,
                'people': len({emp_id for emp_id, _g in rows}), 'by_grade': by_grade, 'ungraded': missing,
                'grade_mode': vtvl.grade_mode,
            })

        Quota = self.env['edu.hr.grade.quota']
        lines = [dict(line, code=vtvl_by_id[line['vtvl_id']].code,
                      level=self.env['edu.hr.grade'].browse(line['grade_id']).level or 0)
                 for line in Quota._edu_lines(year) if not vtvl_id or line['vtvl_id'] == vtvl_id]
        return {
            'filters': {'year': year, 'unit_id': unit_id, 'vtvl_id': vtvl_id},
            'identified': {
                'total': total, 'with_vtvl': with_vtvl, 'without_vtvl': without_vtvl,
                'needs_grade': needs_grade, 'with_grade': graded, 'without_grade': ungraded, 'no_grade_needed': no_grade_needed,
                'with_any_vtvl': len(any_vtvl),
            },
            'groups': [{'group': code, 'label': label, 'people': len(people_in_group[code]), 'positions': positions[code]}
                       for code, label in GROUPS],
            'distinct_people': len(any_vtvl), 'total_positions': sum(positions.values()),
            'grades': [{'level': level, 'people': grades[level]} for level in range(1, 6)] + [
                {'level': 0, 'people': ungraded}],
            'codes': codes, 'codes_without_people': len(vtvls) - len(codes),
            'quota': {
                'year': year, 'lines': lines, 'over_count': sum(1 for line in lines if line['status'] == 'over'),
                'rounding': Quota._edu_rounding(), 'illustrative_label': ILLUSTRATIVE_LABEL,
                'scope_note': _('Chỉ tiêu và số người ở phần này tính toàn trường, không đổi theo bộ lọc đơn vị.'),
            },
        }
