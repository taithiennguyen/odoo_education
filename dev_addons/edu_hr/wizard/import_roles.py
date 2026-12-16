"""Đợt 2.21: sheet "Vai và kiêm nhiệm" của tệp nhập nhân sự (đặc tả ở doc 04).

Xem trước chỉ ĐỌC dữ liệu (search/browse) và dùng lại các hàm không ghi đã có của vai trò nhân sự và Ma trận phân quyền
(`_edu_role_for_column`, `_position_for`, `_edu_current_holders`, `_edu_revocations`, `is_single_holder`,
`WARN_MORE_THAN`), không ghi thử rồi hoàn tác. Nhân sự mà một dòng trỏ tới có thể là hồ sơ đã có, hoặc hồ sơ sẽ tạo/cập nhật
theo sheet hồ sơ của CÙNG tệp: khi đó đơn vị chính, loại nhân sự, trạng thái lấy từ kế hoạch của sheet hồ sơ.

Excel chặt hơn Ma trận ở ba chỗ (chủ dự án chốt 16/12/2026): không thay người đang giữ chức vụ một người, không tự thu hồi
vai quản lý khác của cùng người ở cùng đơn vị, và hai dòng mâu thuẫn trong cùng tệp đều là lỗi.
"""
from odoo import _
from odoo.exceptions import AccessError, UserError, ValidationError

from ..models.hr_employee import DEPARTURE_STATES
from ..models.role_assignment import WARN_MORE_THAN, _overlap, is_single_holder
from ..models.role_matrix import COLUMNS
from ..models.scope_grant import ROLE_SELECTION
from ..text_utils import norm_text
from . import import_utils as U

# Nhãn ở cột "Vai" (7 nhãn như cột của Ma trận) -> khóa cột của Ma trận; vai cụ thể suy ra từ loại đơn vị như Ma trận.
ROLE_LABELS = {norm_text(label): key for key, label, kind in COLUMNS if kind == 'role'}
ROLE_LABEL_TEXT = ', '.join(label for _key, label, kind in COLUMNS if kind == 'role')
COLUMN_LABELS = {key: label for key, label, _kind in COLUMNS}
SCHOOL_COLUMNS = ('rector', 'vice_rector')
KINDS = {'vai': 'role', 'kiem nhiem': 'post'}


class Person:
    """Nhân sự mà một dòng trỏ tới, theo trạng thái SAU khi sheet hồ sơ của cùng tệp được lưu."""

    def __init__(self, code, record, name, department, is_lecturer, status, active, is_staff=False):
        self.code = code
        self.record = record                  # hồ sơ đã có, hoặc None nếu sẽ được tạo từ sheet hồ sơ
        self.name = name
        self.department = department
        self.is_lecturer = is_lecturer
        self.status = status
        self.active = active
        self.is_staff = is_staff

    @property
    def department_id(self):
        return self.department.id if self.department else False

    @property
    def user(self):
        return self.record.sudo().user_id if self.record else None


class RoleSheetPlanner:
    """Kế hoạch (xem trước) cho các dòng của sheet "Vai và kiêm nhiệm"; mỗi dòng một kế hoạch như sheet hồ sơ."""

    def __init__(self, wizard, staff_plans):
        self.wizard = wizard
        self.env = wizard.env
        self.staff_by_code = {}
        for plan in staff_plans:
            if plan.get('code'):
                self.staff_by_code.setdefault(plan['code'], plan)
        Dept = self.env['hr.department'].sudo().with_context(active_test=False)
        self.units = {dept.unit_code: dept for dept in Dept.search([('unit_code', '!=', False)])}
        self.RA = self.env['edu.hr.role.assignment'].sudo()
        self.Matrix = self.env['edu.hr.role.matrix']
        self.role_labels = dict(ROLE_SELECTION)
        self._positions = None                     # danh mục Chức vụ, đọc một lần khi gặp dòng Kiêm nhiệm đầu tiên

    # ------------------------------------------------------------------
    # Đọc sheet
    # ------------------------------------------------------------------
    @staticmethod
    def read(data):
        """(vị trí sheet, cột, dòng) hoặc None nếu tệp không có sheet "Vai và kiêm nhiệm"."""
        return U.read_named_sheet(data, U.ROLE_SHEET, U.ROLE_COLUMNS)

    @staticmethod
    def check_columns(cols):
        missing = [label for key, label in U.ROLE_REQUIRED_COLUMNS if key not in cols]
        if missing:
            return _('Sheet "%(sheet)s" thiếu cột bắt buộc: %(cols)s.', sheet=U.ROLE_SHEET_TITLE, cols=', '.join(missing))
        return None

    # ------------------------------------------------------------------
    # Nhân sự của dòng
    # ------------------------------------------------------------------
    def _person(self, code):
        """(Person, lỗi). Ưu tiên kế hoạch của sheet hồ sơ cùng tệp, sau đó hồ sơ đã có trong hệ thống."""
        plan = self.staff_by_code.get(code)
        if plan is not None:
            if plan['errors']:
                return None, _('Dòng hồ sơ mã "%s" ở sheet Nhân sự đang lỗi; sửa dòng đó trước.', code)
            record, vals = plan['record'], plan['vals']
            return Person(
                code, record,
                vals.get('name') or (record.name if record else ''),
                vals.get('department_id') or (record.department_id if record else self.env['hr.department']),
                vals.get('is_lecturer', record.is_lecturer if record else False),
                vals.get('work_status') or (record.work_status if record else 'active'),
                record.active if record else True,
                vals.get('is_staff', record.is_staff if record else False),
            ), None
        record = self.env['hr.employee'].sudo().with_context(active_test=False).search(
            [('staff_code', '=', code)], limit=1)
        if not record:
            return None, _('Không tìm thấy nhân sự mã "%s" trong file hoặc trong hệ thống.', code)
        return Person(code, record, record.name, record.department_id, record.is_lecturer, record.work_status,
                      record.active, record.is_staff), None

    # ------------------------------------------------------------------
    # Kế hoạch
    # ------------------------------------------------------------------
    def plan(self, rows):
        plans = []
        for row_no, raw in rows:
            plan = self._plan_row(row_no, raw)
            plans.append(plan)
        candidates = [plan for plan in plans if not plan['errors'] and plan['kind'] == 'role'
                      and plan['record'] is None]
        self._check_file_conflicts(candidates)
        for plan in candidates:
            if not plan['errors']:
                self._warn_many_holders(plan, candidates)
        self._check_post_file_conflicts([plan for plan in plans if not plan['errors'] and plan['kind'] == 'post'
                                         and plan['record'] is None])
        for plan in plans:
            self.wizard._finish_plan(plan, False)
        return plans

    def _plan_row(self, row_no, raw):
        code = U.cell_text(raw.get('staff_code'))
        plan = self.wizard._plan_new(row_no, code, U.cell_text(raw.get('name')))
        plan.update(sheet='roles', kind=None, data={})
        errors = plan['errors']
        kind = KINDS.get(norm_text(U.cell_text(raw.get('kind')) or ''))
        if not kind:
            errors.append(_('Loại dòng phải là "Vai" hoặc "Kiêm nhiệm".'))
            return plan
        plan['kind'] = kind
        if U.is_numeric_cell(raw.get('staff_code')):
            errors.append(_('Mã nhân sự "%s" là ô số, có thể đã mất số 0 đầu. Hãy định dạng cột dạng văn bản.', code))
            return plan
        if not code:
            errors.append(_('Thiếu Mã nhân sự.'))
            return plan
        person, problem = self._person(code)
        if problem:
            errors.append(problem)
            return plan
        if not person.active or person.status in DEPARTURE_STATES:
            errors.append(_('Nhân sự "%s" đã nghỉ việc/nghỉ hưu hoặc hồ sơ đã lưu trữ.', person.name or code))
            return plan
        plan['data']['person'] = person
        name = U.cell_text(raw.get('name'))
        if name and ' '.join(name.split()).casefold() != ' '.join((person.name or '').split()).casefold():
            plan['warnings'].append(_('Họ và tên "%(file)s" khác tên trên hồ sơ ("%(name)s"); kiểm tra lại Mã nhân sự.',
                                      file=name, name=person.name))
        if kind == 'role':
            self._plan_role(plan, raw, person)
        else:
            self._plan_post(plan, raw, person)
        return plan

    # -------------------- Dùng chung cho hai loại dòng --------------------
    def _unit(self, errors, unit_code, missing_message):
        """Đơn vị đang hoạt động theo mã, hoặc None (đã ghi lỗi)."""
        if not unit_code:
            errors.append(missing_message)
            return None
        unit = self.units.get(unit_code)
        if not unit:
            errors.append(_('Không tìm thấy đơn vị mã "%s".', unit_code))
            return None
        if not unit.active:
            errors.append(_('Đơn vị "%s" đã ngừng hoạt động.', unit.name))
            return None
        return unit

    # -------------------- Dòng Vai --------------------
    def _dates(self, plan, raw):
        """(từ, đến, số QĐ miễn nhiệm) hoặc None khi có lỗi ngày."""
        errors = plan['errors']
        try:
            date_from = U.parse_date(raw.get('date_from'))
        except ValueError as exc:
            errors.append(_('Ngày hiệu lực: %s', exc))
            return None
        try:
            date_to = U.parse_date(raw.get('date_to'))
        except ValueError as exc:
            errors.append(_('Ngày kết thúc: %s', exc))
            return None
        if not date_from:
            errors.append(_('Thiếu Ngày hiệu lực (hệ thống không tự điền).'))
            return None
        if date_to and date_to < date_from:
            errors.append(_('Ngày kết thúc phải từ ngày hiệu lực trở đi.'))
            return None
        return date_from, date_to

    def _plan_role(self, plan, raw, person):
        errors, data = plan['errors'], plan['data']
        if U.cell_text(raw.get('post_position')):
            errors.append(_('Dòng Vai không ghi Chức vụ kiêm nhiệm (cột đó chỉ dành cho dòng Kiêm nhiệm).'))
            return
        label = U.cell_text(raw.get('role'))
        column = ROLE_LABELS.get(norm_text(label or ''))
        if not label:
            errors.append(_('Thiếu Vai. Dùng một trong 7 nhãn: %s.', ROLE_LABEL_TEXT))
            return
        if not column:
            errors.append(_('Vai "%(label)s" không hợp lệ. Dùng một trong 7 nhãn: %(labels)s.',
                            label=label, labels=ROLE_LABEL_TEXT))
            return
        unit_code = U.norm_code(raw.get('unit_code'))
        unit = self.env['hr.department']
        if column in SCHOOL_COLUMNS:
            if unit_code:
                errors.append(_('Vai Hiệu trưởng/Phó Hiệu trưởng là toàn trường: để trống Mã đơn vị.'))
                return
        else:
            unit = self._unit(errors, unit_code, _('Thiếu Mã đơn vị cho vai "%s".', COLUMN_LABELS[column]))
            if unit is None:
                return
        try:
            role = self.Matrix._edu_role_for_column(column, unit)
        except Exception:  # noqa: BLE001 - dùng đúng hàm của Ma trận để quyết định; lý do nêu lại theo ngữ cảnh Excel
            errors.append(_('Đơn vị "%(unit)s" (loại %(type)s) không dùng được cho vai "%(label)s".',
                            unit=unit.name, type=unit.unit_type_id.name or '-', label=COLUMN_LABELS[column]))
            return
        position = self.RA._position_for(role, unit)
        if not position:
            errors.append(_('Không xác định được chức danh (mã QL) của vai này tại đơn vị "%s".', unit.name))
            return
        decision_no = U.cell_text(raw.get('decision_no'))
        if not decision_no:
            errors.append(_('Thiếu Số quyết định.'))
        dates = self._dates(plan, raw)
        if dates is None or errors:
            return
        date_from, date_to = dates
        end_no = U.cell_text(raw.get('end_decision_no'))
        if date_to and not end_no:
            errors.append(_('Có Ngày kết thúc thì phải có Số QĐ miễn nhiệm.'))
            return
        if end_no and not date_to:
            errors.append(_('Có Số QĐ miễn nhiệm thì phải có Ngày kết thúc.'))
            return
        data.update(column=column, role=role, unit=unit, position=position, decision_no=decision_no,
                    date_from=date_from, date_to=date_to or False, end_decision_no=end_no or False)
        plan['name'] = plan['name'] or person.name
        self._check_existing(plan, person)

    def _role_text(self, data):
        unit = data['unit'].name if data['unit'] else _('toàn trường')
        return '"%s" tại "%s"' % (self.role_labels.get(data['role'], data['role']), unit)

    def _check_existing(self, plan, person):
        """So với vai đã lưu: không đổi / xung đột / người đang giữ chức vụ một người / vai khác cùng đơn vị."""
        data, errors = plan['data'], plan['errors']
        role, unit_id = data['role'], data['unit'].id or False
        employee = person.record
        if employee:
            same = self.RA.search([('employee_id', '=', employee.id), ('active', '=', True), ('role', '=', role),
                                   ('department_id', '=', unit_id)])
            for other in same:
                if not _overlap(data['date_from'], data['date_to'], other.date_from, other.date_to):
                    continue
                if (other.date_from == data['date_from'] and (other.decision_no or '') == data['decision_no']
                        and (other.date_to or False) == data['date_to']
                        and (other.end_decision_no or False) == data['end_decision_no']):
                    plan['record'] = other                  # đã có đúng vai này: không đổi
                    return
                plan['conflict'] = True
                errors.append(_('Đã có vai %(role)s (từ %(day)s, QĐ %(no)s) nhưng khác Số quyết định hoặc ngày; '
                                'Excel không sửa vai đã ghi.', role=self._role_text(data), day=other.date_from,
                                no=other.decision_no or '-'))
                return
        if is_single_holder(role):
            holders = self.RA._edu_current_holders(role, unit_id, data['date_from']).filtered(
                lambda rec: rec.employee_id != employee and _overlap(
                    data['date_from'], data['date_to'], rec.date_from, rec.date_to))
            if holders:
                holder = holders[0]
                errors.append(_('"%(name)s" đang giữ %(role)s từ %(day)s. Excel không thay người; muốn thay hãy dùng '
                                'Ma trận phân quyền.', name=holder.employee_id.name, role=self._role_text(data),
                                day=holder.date_from))
                return
        if employee:
            assignments, grants = self.RA._edu_revocations(employee, role, unit_id, data['date_from'])
            if assignments or grants:
                held = assignments[:1].role or grants[:1].role
                errors.append(_('"%(name)s" đang giữ vai "%(held)s" tại "%(unit)s"; Excel không tự thu hồi. Hãy đổi vai '
                                'ở Ma trận phân quyền.', name=person.name, held=self.role_labels.get(held, held),
                                unit=data['unit'].name or _('toàn trường')))
                return
            user = person.user
            if user and self.env['edu.hr.scope.grant'].sudo()._wide_rights(user):
                plan['warnings'].append(_('Tài khoản của "%s" có quyền quản trị hoặc HR rộng: vai sẽ ở trạng thái Tạm treo '
                                          '(quyền theo phạm vi không áp dụng cho tài khoản này).', person.name))

    def _check_file_conflicts(self, plans):
        """Hai dòng hợp lệ trong cùng tệp mâu thuẫn nhau: cả hai đều là lỗi (không đoán dòng nào đúng)."""
        for index, plan in enumerate(plans):
            data = plan['data']
            for other in plans[index + 1:]:
                odata = other['data']
                if (data['unit'].id or False) != (odata['unit'].id or False):
                    continue
                if not _overlap(data['date_from'], data['date_to'], odata['date_from'], odata['date_to']):
                    continue
                same_person = data['person'].code == odata['person'].code
                if same_person and data['role'] == odata['role']:
                    message = _('Trùng dòng %(rows)s của file: cùng người, cùng vai, cùng đơn vị.',
                                rows='%s, %s' % (plan['row'], other['row']))
                elif same_person:
                    message = _('Cùng một người có hai vai quản lý tại "%(unit)s" trong file (dòng %(rows)s).',
                                unit=data['unit'].name or _('toàn trường'), rows='%s, %s' % (plan['row'], other['row']))
                elif data['role'] == odata['role'] and is_single_holder(data['role']):
                    message = _('Hai người cùng giữ %(role)s trong file (dòng %(rows)s): chức vụ này chỉ có một người.',
                                role=self._role_text(data), rows='%s, %s' % (plan['row'], other['row']))
                else:
                    continue
                for item in (plan, other):
                    if message not in item['errors']:
                        item['errors'].append(message)

    def _warn_many_holders(self, plan, plans):
        """Phó, Phó HT, Thư ký khoa: cảnh báo (không chặn) khi sau khi lưu có quá `WARN_MORE_THAN` người cùng giữ."""
        data = plan['data']
        if is_single_holder(data['role']):
            return
        unit_id = data['unit'].id or False
        person = data['person']
        others = {rec.employee_id.staff_code or rec.employee_id.id
                  for rec in self.RA._edu_current_holders(data['role'], unit_id, data['date_from'])
                  if rec.employee_id != person.record
                  and _overlap(data['date_from'], data['date_to'], rec.date_from, rec.date_to)}
        for other in plans:
            odata = other['data']
            if (other is plan or other['errors'] or odata['role'] != data['role']
                    or (odata['unit'].id or False) != unit_id or odata['person'].code == person.code):
                continue
            if _overlap(data['date_from'], data['date_to'], odata['date_from'], odata['date_to']):
                others.add(odata['person'].code)
        count = len(others) + 1
        if count > WARN_MORE_THAN:
            plan['warnings'].append(_('Sau khi lưu, %(role)s có %(count)s người giữ (khuyến nghị tối đa %(max)s). '
                                      'Vẫn lưu được.', role=self._role_text(data), count=count, max=WARN_MORE_THAN))

    # ------------------------------------------------------------------
    # Lưu (gọi sau khi sheet hồ sơ đã lưu, trong cùng giao dịch; lỗi thì nơi gọi hoàn tác cả tệp)
    # ------------------------------------------------------------------
    def apply(self, plans):
        """Dòng Vai qua ĐÚNG `edu.hr.role.assignment._edu_assign` (nguồn "Nhập Excel", không thay người), theo ngày hiệu lực
        tăng dần để vai kế tiếp của cùng người không bao giờ thu hồi vai trước nó; sau đó dòng Kiêm nhiệm qua ĐÚNG
        `edu.hr.concurrent.post.create` (bật/thu hồi vai Chuyên viên theo ngày như mọi kiêm nhiệm). Mọi lỗi nêu đúng dòng."""
        todo = sorted((plan for plan in plans if plan['action'] == 'create'),
                      key=lambda plan: (plan['kind'] != 'role', plan['data']['date_from'], plan['row']))
        for plan in todo:
            employee = self._saved_employee(plan)
            if plan['kind'] == 'role':
                self._apply_role(plan, employee)
            else:
                self._apply_post(plan, employee)

    def _saved_employee(self, plan):
        code = plan['data']['person'].code
        employee = self.env['hr.employee'].sudo().with_context(active_test=False).search(
            [('staff_code', '=', code)], limit=1)
        if not employee:
            raise UserError(self._row_error(plan, _('không tìm thấy hồ sơ mã "%s" sau khi lưu sheet hồ sơ.', code)))
        return employee

    def _apply_post(self, plan, employee):
        data = plan['data']
        try:
            self.env['edu.hr.concurrent.post'].create({   # KHÔNG sudo: quyền và ràng buộc như người dùng tạo tay
                'employee_id': employee.id, 'department_id': data['unit'].id, 'position_id': data['position'].id,
                'decision_no': data['decision_no'], 'date_from': data['date_from'], 'date_to': data['date_to'],
                'note': data['note'],
            })
        except (UserError, ValidationError, AccessError) as exc:
            raise UserError(self._row_error(plan, exc.args[0] if exc.args else str(exc)))

    def _apply_role(self, plan, employee):
        data = plan['data']
        RA = self.env['edu.hr.role.assignment']          # KHÔNG sudo: `_edu_assign` tự kiểm Admin kiêm Phụ trách
        assignments, grants = self.RA._edu_revocations(employee, data['role'], data['unit'].id or False,
                                                        data['date_from'])
        if assignments or grants:                         # phòng xa: Excel không bao giờ tự thu hồi
            raise UserError(self._row_error(plan, _('vai này sẽ thu hồi vai quản lý khác cùng đơn vị; Excel không tự '
                                                    'thu hồi.')))
        try:
            RA._edu_assign({
                'employee_id': employee.id, 'role': data['role'], 'department_id': data['unit'].id or False,
                'decision_no': data['decision_no'], 'date_from': data['date_from'], 'date_to': data['date_to'],
                'end_decision_no': data['end_decision_no'], 'source': 'import',
            }, replace=False)
        except (UserError, ValidationError, AccessError) as exc:
            raise UserError(self._row_error(plan, exc.args[0] if exc.args else str(exc)))

    @staticmethod
    def _row_error(plan, message):
        return _('Sheet "%(sheet)s", dòng %(row)s: %(message)s', sheet=U.ROLE_SHEET_TITLE, row=plan['row'],
                 message=message)

    # -------------------- Dòng Kiêm nhiệm --------------------
    def _plan_post(self, plan, raw, person):
        """Kiêm nhiệm chuyên viên của giảng viên (Q20). Cùng điều kiện với `edu.hr.concurrent.post` (K01, K02, K05, K06,
        số QĐ, ngày) và chặt hơn ở: chức vụ phải có sẵn trong danh mục, đang dùng, không phải chức vụ quản lý (K03, K04);
        nhân sự đã nghỉ việc bị từ chối (E05, kiểm ở `_plan_row`)."""
        errors, data = plan['errors'], plan['data']
        if U.cell_text(raw.get('role')):
            errors.append(_('Dòng Kiêm nhiệm để trống cột Vai (cột đó chỉ dành cho dòng Vai).'))
            return
        if not person.is_lecturer:
            errors.append(_('Chỉ giảng viên được kiêm nhiệm chuyên viên: "%s" không phải giảng viên.',
                            person.name or person.code))
            return
        unit = self._unit(errors, U.norm_code(raw.get('unit_code')), _('Thiếu Mã đơn vị cho dòng Kiêm nhiệm.'))
        if unit is None:
            return
        if unit.id == person.department_id:
            errors.append(_('Đơn vị kiêm nhiệm trùng đơn vị công tác chính ("%s").', unit.name))
            return
        position = self._post_position(errors, U.cell_text(raw.get('post_position')))
        if position is None:
            return
        decision_no = U.cell_text(raw.get('decision_no'))
        if not decision_no:
            errors.append(_('Thiếu Số quyết định.'))
        dates = self._dates(plan, raw)
        if dates is None or errors:
            return
        date_from, date_to = dates
        end_no = U.cell_text(raw.get('end_decision_no'))
        if end_no:
            plan['warnings'].append(_('Dòng Kiêm nhiệm không dùng Số QĐ miễn nhiệm; giá trị "%s" được bỏ qua.', end_no))
        data.update(unit=unit, position=position, decision_no=decision_no, date_from=date_from,
                    date_to=date_to or False, note=U.cell_text(raw.get('note')) or False)
        plan['name'] = plan['name'] or person.name
        self._check_existing_post(plan, person)
        if not errors and plan['record'] is None and not person.is_staff:
            plan['warnings'].append(_('Khi có hiệu lực sẽ bật loại Chuyên viên và nhóm Chuyên viên (nếu có tài khoản); '
                                      'thu hồi khi kết thúc.'))

    def _post_position(self, errors, text):
        """Chức vụ trong danh mục, so tên KHÔNG phân biệt dấu và hoa/thường (`norm_text`, như cột Vai; Thiện chốt 16/12/2026).
        Hai chức vụ đang dùng trùng nhau khi bỏ dấu thì không đoán: báo lỗi dòng. Bản đã lưu trữ không gây nhập nhằng."""
        if not text:
            errors.append(_('Thiếu Chức vụ kiêm nhiệm.'))
            return None
        name = ' '.join(text.split())
        if self._positions is None:
            self._positions = self.env['edu.hr.position'].sudo().with_context(active_test=False).search([])
        key = norm_text(name)
        matches = self._positions.filtered(lambda rec: norm_text(rec.name or '') == key)
        if not matches:
            errors.append(_('Không có chức vụ "%s" trong danh mục.', name))
            return None
        position = matches.filtered('active')
        if not position:
            errors.append(_('Chức vụ "%s" đã ngừng dùng.', matches[0].name))
            return None
        if len(position) > 1:
            errors.append(_('Chức vụ "%(name)s" khớp nhiều chức vụ trùng nhau khi bỏ dấu: %(names)s. Hãy sửa danh mục Chức '
                            'vụ cho khỏi trùng.', name=name, names=', '.join('"%s"' % rec.name for rec in position)))
            return None
        if position._edu_is_management():
            errors.append(_('"%s" là chức vụ quản lý: nhập ở dòng Vai, không nhập kiêm nhiệm.', position.name))
            return None
        return position

    def _check_existing_post(self, plan, person):
        """So với kiêm nhiệm đã lưu cùng đơn vị (K05) và quyết định điều chuyển đã xác nhận tới đơn vị đó (K06)."""
        data, errors = plan['data'], plan['errors']
        employee = person.record
        if not employee:
            return
        Post = self.env['edu.hr.concurrent.post'].sudo()
        for other in Post.search([('employee_id', '=', employee.id), ('department_id', '=', data['unit'].id)]):
            if not _overlap(data['date_from'], data['date_to'], other.date_from, other.date_to):
                continue
            if (other.date_from == data['date_from'] and (other.date_to or False) == data['date_to']
                    and (other.decision_no or '') == data['decision_no'] and other.position_id == data['position']):
                plan['record'] = other                      # đã có đúng kiêm nhiệm này: không đổi
                return
            plan['conflict'] = True
            errors.append(_('Đã có kiêm nhiệm tại "%(unit)s" trong khoảng thời gian này (từ %(day)s, QĐ %(no)s); Excel '
                            'không sửa kiêm nhiệm đã ghi.', unit=data['unit'].name, day=other.date_from,
                            no=other.decision_no or '-'))
            return
        transfers = self.env['edu.hr.transfer'].sudo().search([
            ('employee_id', '=', employee.id), ('state', '=', 'confirmed'), ('department_to', '=', data['unit'].id)])
        for transfer in transfers:
            if not data['date_to'] or data['date_to'] >= transfer.effective_date:
                errors.append(_('Có quyết định điều chuyển đã xác nhận tới "%(unit)s" (hiệu lực %(day)s): không kiêm '
                                'nhiệm tại đó cùng thời gian.', unit=data['unit'].name, day=transfer.effective_date))
                return

    @staticmethod
    def _check_post_file_conflicts(plans):
        """Hai dòng Kiêm nhiệm hợp lệ của cùng người, cùng đơn vị, trùng thời gian: cả hai đều là lỗi."""
        for index, plan in enumerate(plans):
            data = plan['data']
            for other in plans[index + 1:]:
                odata = other['data']
                if (data['person'].code != odata['person'].code or data['unit'] != odata['unit']
                        or not _overlap(data['date_from'], data['date_to'], odata['date_from'], odata['date_to'])):
                    continue
                message = _('Dòng %(rows)s của file: cùng người kiêm nhiệm tại "%(unit)s" trùng thời gian.',
                            rows='%s, %s' % (plan['row'], other['row']), unit=data['unit'].name)
                for item in (plan, other):
                    if message not in item['errors']:
                        item['errors'].append(message)
