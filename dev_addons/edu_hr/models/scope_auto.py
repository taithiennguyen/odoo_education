# -*- coding: utf-8 -*-
"""Quyền truy cập hồ sơ theo phạm vi TỰ ĐỘNG theo điều chuyển (Đợt I4). Chỉ mã: không bảng, không ACL, không dữ liệu.

Quyết định của chủ dự án (08/12/2026):
- Quyết định "Lên chức vụ" được ÁP DỤNG thì tự cấp vai theo `permission_hint` của chức vụ đến, hiệu lực từ ngày hiệu lực:
  `truong_don_vi` -> head_<loại>, `pho_don_vi` -> deputy_<loại>, `thu_ky` -> secretary_faculty (chỉ ở Khoa),
  `ban_giam_hieu` -> rector (tên chức vụ chuẩn hóa đúng "Hiệu trưởng") hoặc vice_rector, `khac` -> không cấp.
- Điều chuyển đổi đơn vị kết thúc dòng quyền theo đơn vị mà đơn vị đến KHÁC đơn vị được cấp (so đúng đơn vị):
  `date_to = ngày hiệu lực - 1`, không xóa. Quyền toàn trường không bị điều chuyển đơn vị kết thúc.
- "Mỗi người một vai tự động hiện hành": cấp vai tự động mới thì kết thúc các dòng TỰ ĐỘNG cũ; dòng cấp tay giữ nguyên, chỉ báo.
- Quyết định điều chỉnh (và nút "Đánh dấu bị thay thế") kết thúc mọi dòng tự cấp của quyết định cũ.
- Nghỉ việc/hưu được áp dụng: lưu trữ mọi dòng quyền của tài khoản.
- Kiêm nhiệm KHÔNG tự cấp quyền.

Không đủ điều kiện hoặc lỗi bất ngờ: KHÔNG chặn việc áp dụng; có nhật ký, ghi chú trên hồ sơ và đúng một việc cần làm cho mỗi
Admin kiêm Phụ trách (không gửi email). Lý do chỉ nêu chung chung, không có dữ liệu nhạy cảm.

Nguồn gốc (phương án A, không `-u`): mỗi dòng quyền tự cấp có một dòng `edu.hr.audit.log` (`source='transfer'`,
`field_name='scope.grant.auto:<id quyết định>:<id quyền>'`). Không có trường mới trên `edu.hr.scope.grant`.
"""
import logging
import unicodedata
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .scope_grant import ROLE_UNIT_TYPES

_logger = logging.getLogger(__name__)

MARK = 'scope.grant.auto'        # 'scope.grant.auto:<id quyết định>:<id quyền>'
SKIP = 'scope.grant.skip'        # 'scope.grant.skip:<id quyết định>'
END = 'scope.grant.end'          # 'scope.grant.end:<id quyết định>:<id quyền>'
ARCHIVE = 'scope.grant.archive'  # 'scope.grant.archive:<id quyết định nghỉ việc>:<id quyền>'
RANKS = {'truong_don_vi': 'head', 'pho_don_vi': 'deputy'}
RECTOR_NAME = 'hiệu trưởng'
MENU = 'Nhân sự trường → Quyền truy cập hồ sơ'


def _norm(text):
    return ' '.join(unicodedata.normalize('NFC', text or '').split()).casefold()


def _fmt(day):
    return day.strftime('%d/%m/%Y') if day else ''


class EduHrScopeAuto(models.AbstractModel):
    _name = 'edu.hr.scope.auto'
    _description = 'Quyền theo phạm vi tự động theo điều chuyển'

    # ------------------------------------------------------------------
    # Tra cứu
    # ------------------------------------------------------------------
    @api.model
    def _role_labels(self):
        grants = self.env['edu.hr.scope.grant']
        return dict(grants._fields['role']._description_selection(self.env))

    @api.model
    def _unit_key(self, unit):
        """Khóa loại đơn vị (khoa, bo_mon, …) nếu thuộc sáu loại có vai; ngược lại False."""
        for key in sorted(set(ROLE_UNIT_TYPES.values())):
            unit_type = self.env.ref('edu_hr.unit_type_' + key, raise_if_not_found=False)
            if unit_type and unit.unit_type_id == unit_type:
                return key
        return False

    @api.model
    def _role_for(self, position, unit):
        """(vai, vấn đề). `(None, None)`: chức vụ không cấp gì. `(None, lý do)`: gợi ý có nhưng không cấp được."""
        hint = position.permission_hint
        if hint == 'ban_giam_hieu':
            return ('rector' if _norm(position.name) == RECTOR_NAME else 'vice_rector'), None
        if hint not in RANKS and hint != 'thu_ky':
            return None, None
        if not unit:
            return None, _('Không xác định được đơn vị của chức vụ.')
        key = self._unit_key(unit)
        if hint == 'thu_ky':
            if key == 'khoa':
                return 'secretary_faculty', None
            return None, _('Vai Thư ký khoa chỉ gắn với đơn vị loại Khoa.')
        if key:
            # B1: chức vụ gắn mã QL phải đúng chức danh của LOẠI đơn vị (ánh xạ Phụ lục B). Trước đây chỉ nhìn gợi ý quyền nên
            # "Trưởng khoa" ở một Bộ môn bị cấp nhầm vai Trưởng bộ môn.
            head, deputy = unit._edu_manager_positions()
            if position.sudo().vtvl_id and (head or deputy):
                expected = head if hint == 'truong_don_vi' else deputy
                if position != expected:
                    return None, _(
                        'Chức vụ "%(position)s" không phù hợp với loại đơn vị "%(type)s" (chức danh của loại này là '
                        '"%(expected)s"); không tự cấp quyền.',
                        position=position.name, type=unit.unit_type_id.name or '', expected=expected.name or '-')
            for role, role_key in ROLE_UNIT_TYPES.items():
                if role_key == key and role.startswith(RANKS[hint] + '_'):
                    return role, None
        return None, _('Loại đơn vị này không có vai phù hợp với chức vụ.')

    @api.model
    def _ineligible_reason(self, employee, unit, company):
        user = employee.sudo().user_id.sudo()
        if not user:
            return _('Nhân sự chưa có tài khoản.')
        if not user.active or not user._is_internal():
            return _('Tài khoản không hoạt động hoặc không phải tài khoản nội bộ.')
        if self.env['edu.hr.scope.grant']._wide_rights(user):
            return _('Tài khoản có quyền quản trị hoặc quyền HR rộng nên không dùng quyền theo phạm vi.')
        if company not in user.company_ids:
            return _('Tài khoản chưa có quyền vào công ty của quyết định.')
        if unit and (not unit.active or unit.company_id != company):
            return _('Đơn vị không còn hoạt động hoặc không thuộc công ty của quyết định.')
        return False

    @api.model
    def _hr_admins(self):
        admins = self.env['res.users'].sudo().search(
            [('active', '=', True), ('group_ids', 'in', self.env.ref('base.group_system').ids)])
        return admins.filtered(lambda user: user._edu_is_hr_admin())

    @api.model
    def _auto_grants(self, employee, transfer=None):
        """Các dòng quyền còn dùng được do quyết định điều chuyển tự cấp (theo dấu trong nhật ký)."""
        pattern = '%s:%s:%%' % (MARK, transfer.id if transfer else '%')
        rows = self.env['edu.hr.audit.log'].sudo().search([
            ('employee_id', '=', employee.id), ('source', '=', 'transfer'), ('field_name', '=like', pattern)])
        ids = {int(row.field_name.rsplit(':', 1)[1]) for row in rows}
        grants = self.env['edu.hr.scope.grant'].sudo().with_context(active_test=False).browse(sorted(ids)).exists()
        return grants.filtered(lambda grant: grant.active and grant.user_id == employee.sudo().user_id)

    @api.model
    def _describe(self, grant):
        unit = grant.department_id.name if grant.department_id else _('toàn trường')
        return '%s (%s)' % (self._role_labels().get(grant.role, grant.role), unit)

    # ------------------------------------------------------------------
    # Ghi dấu vết
    # ------------------------------------------------------------------
    @api.model
    def _audit(self, employee, source, field_name, label, old, new, day):
        self.env['edu.hr.audit.log'].sudo().create({
            'employee_id': employee.id, 'employee_name': employee.name, 'staff_code': employee.staff_code,
            'action': 'write', 'source': source, 'user_id': self.env.user.id,
            'field_name': field_name, 'field_label': label, 'old_value': old, 'new_value': new,
            'effective_date': day,
        })

    @api.model
    def _post_note(self, employee, title, lines):
        if lines:
            employee.sudo().message_post(
                body='%s\n- %s' % (title, '\n- '.join(lines)), subtype_xmlid='mail.mt_note', message_type='comment')

    @api.model
    def _notify_admins(self, employee, summary, note):
        """Một việc cần làm cho mỗi Admin kiêm Phụ trách (không trùng, không gửi email). Trả số việc mới."""
        admins = self._hr_admins()
        if not admins:
            _logger.warning('Quyền theo phạm vi tự động (hồ sơ id=%s): chưa có Admin kiêm Phụ trách để nhận việc cần làm.',
                            employee.id)
            return 0
        activities = self.env['mail.activity'].sudo()
        created = 0
        for admin in admins:
            if activities.search_count([
                    ('res_model', '=', 'hr.employee'), ('res_id', '=', employee.id),
                    ('user_id', '=', admin.id), ('summary', '=', summary)]):
                continue
            # `mail_activity_quick_update`: không gửi email thông báo; Admin thấy việc ngay trong Odoo.
            employee.sudo().with_context(mail_activity_quick_update=True).activity_schedule(
                'mail.mail_activity_data_todo', summary=summary, note=note, user_id=admin.id)
            created += 1
        return created

    @api.model
    def _report_skip(self, transfer, employee, reason, role=None, unit=None):
        """Không cấp được (không chặn điều chuyển): nhật ký + ghi chú + một việc cần làm cho mỗi Admin. Trả dòng ghi chú."""
        key = '%s:%d' % (SKIP, transfer.id)
        label = self._role_labels().get(role, '') if role else ''
        where = unit.name if unit else ''
        text = _('Không tự cấp được quyền theo phạm vi từ quyết định %(no)s: %(reason)s',
                 no=transfer.decision_no or transfer.id, reason=reason)
        if self.env['edu.hr.audit.log'].sudo().search_count([('employee_id', '=', employee.id), ('field_name', '=', key)]):
            return False
        self._audit(employee, 'transfer', key, _('Quyền theo phạm vi (không tự cấp được)'), label and '%s %s' % (label, where),
                    reason, transfer.effective_date)
        self._notify_admins(
            employee,
            _('Cần xem quyền theo phạm vi: quyết định %s', transfer.decision_no or transfer.id),
            _('Hệ thống không tự cấp được quyền theo phạm vi cho %(name)s (mã %(code)s) từ quyết định điều chuyển '
              '%(no)s: %(reason)s Điều chuyển vẫn được áp dụng. Nếu cần, hãy cấp tay ở %(menu)s.',
              name=employee.name, code=employee.staff_code or '', no=transfer.decision_no or transfer.id,
              reason=reason, menu=MENU))
        return text

    @api.model
    def _report_failure(self, transfer, exc):
        """Lỗi bất ngờ ở bước cập nhật quyền: chỉ ghi tên lớp ngoại lệ (không nội dung); điều chuyển vẫn được áp dụng."""
        _logger.error('Điều chuyển id=%s: không tự cập nhật được quyền theo phạm vi (%s)', transfer.id, type(exc).__name__)
        try:
            with self.env.cr.savepoint():
                employee = transfer.employee_id.sudo()
                line = self._report_skip(transfer, employee, _(
                    'có lỗi khi tự cập nhật quyền, xem nhật ký máy chủ (quyết định id=%s).', transfer.id))
                self._post_note(employee, _('Quyền theo phạm vi tự động:'), [line] if line else [])
        except Exception as error:  # noqa: BLE001 - báo cáo lỗi không được làm hỏng điều chuyển
            _logger.error('Điều chuyển id=%s: không ghi được báo cáo lỗi quyền (%s)', transfer.id, type(error).__name__)

    # ------------------------------------------------------------------
    # Kết thúc / tạo dòng quyền
    # ------------------------------------------------------------------
    @api.model
    def _end_grants(self, grants, date_to, transfer, employee, lines):
        """Kết thúc từng dòng đến hết `date_to` (lưu trữ nếu `date_to` sớm hơn ngày bắt đầu). Không xóa."""
        for grant in grants:
            if not grant.active or (grant.date_to and grant.date_to <= date_to):
                continue
            before = '%s, từ %s' % (self._describe(grant), _fmt(grant.date_from))
            archive = date_to < grant.date_from        # `date_to` không được sớm hơn `date_from`: chỉ lưu trữ
            try:
                with self.env.cr.savepoint():
                    grant.write({'active': False} if archive else {'date_to': date_to})
            except Exception:  # noqa: BLE001 - tài khoản không còn đủ điều kiện: đóng bằng lưu trữ, vẫn ghi ngày kết thúc
                grant.write({'active': False} if archive else {'date_to': date_to, 'active': False})
            result = _('đã lưu trữ') if (archive or not grant.active) else _('kết thúc đến hết ngày %s', _fmt(date_to))
            self.env['edu.hr.role.assignment']._edu_mirror_grant_end(grant, date_to, transfer.decision_no)
            self._audit(employee, 'transfer', '%s:%d:%d' % (END, transfer.id, grant.id),
                        _('Quyền theo phạm vi (tự kết thúc)'), before, result, transfer.effective_date)
            lines.append(_('Đã tự kết thúc quyền %(grant)s: %(result)s (quyết định %(no)s).',
                           grant=self._describe(grant), result=result, no=transfer.decision_no or transfer.id))

    @api.model
    def _existing_equivalent(self, employee, role, unit, company, day):
        return self.env['edu.hr.scope.grant'].sudo().search([
            ('user_id', '=', employee.sudo().user_id.id), ('company_id', '=', company.id), ('role', '=', role),
            ('department_id', '=', unit.id if unit else False), ('active', '=', True), ('date_from', '<=', day),
            '|', ('date_to', '=', False), ('date_to', '>=', day)], limit=1)

    # ------------------------------------------------------------------
    # Điều chuyển được áp dụng
    # ------------------------------------------------------------------
    @api.model
    def _on_transfer_applied(self, transfer):
        """Gọi sau khi một điều chuyển được áp dụng (trong savepoint của người gọi). Chạy lặp không tạo trùng."""
        transfer = transfer.sudo()
        employee = transfer.employee_id.sudo()
        day = transfer.effective_date
        day_before = day - timedelta(days=1)
        user = employee.user_id
        lines = []
        Grant = self.env['edu.hr.scope.grant'].sudo()
        # 1) Quyết định điều chỉnh: kết thúc mọi dòng tự cấp của quyết định bị thay thế.
        if transfer.reverts_id:
            self._end_transfer_grants(transfer.reverts_id, day_before, lines)
        # 2) Đổi đơn vị: kết thúc dòng quyền theo đơn vị mà đơn vị đến khác (so đúng đơn vị; quyền toàn trường giữ nguyên).
        dest = transfer.department_to
        if user and dest and dest != transfer.department_from:
            leaving = Grant.search([
                ('user_id', '=', user.id), ('active', '=', True), ('department_id', '!=', False),
                ('department_id', '!=', dest.id)])
            self._end_grants(leaving, day_before, transfer, employee, lines)
        # 3) Lên chức vụ: tự cấp vai theo gợi ý của chức vụ đến.
        if transfer.transfer_type == 'position' and transfer.position_to_id:
            self._grant_for_position(transfer, employee, day, day_before, lines)
        self._post_note(employee, _('Quyền theo phạm vi tự động (quyết định %s):', transfer.decision_no or transfer.id), lines)

    @api.model
    def _grant_for_position(self, transfer, employee, day, day_before, lines):
        position = transfer.position_to_id
        unit = (transfer.appointment_id.department_id or transfer.department_to or transfer.department_from
                or employee.department_id)
        role, problem = self._role_for(position, unit)
        if not role and not problem:
            return
        if self.env['edu.hr.audit.log'].sudo().search_count([
                ('employee_id', '=', employee.id), ('source', '=', 'transfer'),
                ('field_name', '=like', '%s:%d:%%' % (MARK, transfer.id))]):
            return                                           # đã cấp cho quyết định này
        company = transfer.company_id
        grant_unit = unit if role not in ('rector', 'vice_rector') else self.env['hr.department']
        reason = problem or self._ineligible_reason(employee, grant_unit, company)
        if reason:
            line = self._report_skip(transfer, employee, reason, role, grant_unit)
            if line:
                lines.append(line)
            return
        if self._existing_equivalent(employee, role, grant_unit, company, day):
            return                                           # đã có dòng tương đương (cấp tay hoặc lần trước): không nhân đôi
        user = employee.user_id
        try:
            with self.env.cr.savepoint():
                # B1: vai trò là nguồn duy nhất; dòng quyền do chính vai này biên dịch ra (`edu.hr.role.assignment`).
                assignment = self.env['edu.hr.role.assignment'].sudo().create({
                    'employee_id': employee.id, 'role': role, 'department_id': grant_unit.id if grant_unit else False,
                    'date_from': day, 'source': 'transfer', 'source_transfer_id': transfer.id,
                    'decision_no': transfer.decision_no, 'company_id': company.id,
                })
                grant = assignment.grant_id
                if not grant:
                    raise ValidationError(_('Vai trò đã ghi nhưng chưa sinh được dòng quyền.'))
                self._audit(employee, 'transfer', '%s:%d:%d' % (MARK, transfer.id, grant.id),
                            _('Quyền theo phạm vi (tự cấp)'), '', '%s, từ %s' % (self._describe(grant), _fmt(day)), day)
        except ValidationError:
            # Lý do chung chung (không nêu tên người đang giữ chức vụ): ghi chú hồ sơ không được lộ dữ liệu của người khác.
            line = self._report_skip(transfer, employee, _(
                'không ghi được vai trò: đơn vị đã có người giữ chức vụ này hoặc dữ liệu chưa hợp lệ. Hãy xử lý ở '
                'Vai trò nhân sự (dùng "Thay thế" nếu đổi người).'), role, grant_unit)
            if line:
                lines.append(line)
            return
        lines.append(_('Đã tự cấp quyền %(grant)s từ %(day)s theo quyết định %(no)s.',
                       grant=self._describe(grant), day=_fmt(day), no=transfer.decision_no or transfer.id))
        # Mỗi người một vai tự động hiện hành: kết thúc các dòng tự động cũ; dòng cấp tay giữ nguyên, chỉ báo.
        previous = self._auto_grants(employee) - grant
        self._end_grants(previous, day_before, transfer, employee, lines)
        manual = self.env['edu.hr.scope.grant'].sudo().search([
            ('user_id', '=', user.id), ('active', '=', True), ('id', '!=', grant.id),
            ('id', 'not in', previous.ids), ('id', 'not in', self._auto_grants(employee).ids),
            '|', ('date_to', '=', False), ('date_to', '>=', day)])
        manual = manual.filtered(lambda item: item.department_id == grant.department_id)
        if manual:
            lines.append(_('Còn dòng quyền cấp tay cùng đơn vị: %(grants)s. Hệ thống không tự thay đổi, hãy xem lại ở %(menu)s.',
                           grants='; '.join(self._describe(item) for item in manual), menu=MENU))
        peers = self.env['edu.hr.scope.grant'].sudo().search([
            ('role', '=', role), ('department_id', '=', grant.department_id.id), ('active', '=', True),
            ('user_id', '!=', user.id), '|', ('date_to', '=', False), ('date_to', '>=', day)])
        if peers and role not in ('rector', 'vice_rector'):
            lines.append(_('Đơn vị còn %(count)s tài khoản khác đang giữ cùng vai: hệ thống không tự kết thúc, hãy xem lại.',
                           count=len(peers)))
        if role in ('rector', 'vice_rector'):
            self._notify_admins(
                employee,
                _('Đã tự cấp quyền Ban Giám hiệu cho %(name)s (quyết định %(no)s)',
                  name=employee.name, no=transfer.decision_no or transfer.id),
                _('Hệ thống đã tự cấp vai %(role)s (toàn trường) cho %(name)s, mã %(code)s, từ ngày %(day)s theo quyết định '
                  'điều chuyển %(no)s. Hãy rà lại; thu hồi bằng cách bỏ chọn "Đang sử dụng" ở %(menu)s.',
                  role=self._role_labels().get(role, role), name=employee.name, code=employee.staff_code or '',
                  day=_fmt(day), no=transfer.decision_no or transfer.id, menu=MENU))

    # ------------------------------------------------------------------
    # Quyết định bị thay thế
    # ------------------------------------------------------------------
    @api.model
    def _end_transfer_grants(self, original, date_to, lines):
        """Kết thúc mọi dòng tự cấp của quyết định `original` (gọi từ áp dụng quyết định điều chỉnh và nút thủ công)."""
        employee = original.employee_id.sudo()
        self._end_grants(self._auto_grants(employee, original), date_to, original, employee, lines)

    @api.model
    def _on_transfer_superseded(self, original, date_to):
        """Nút "Đánh dấu bị thay thế" thủ công: cùng hàm kết thúc như khi áp dụng quyết định điều chỉnh."""
        lines = []
        self._end_transfer_grants(original, date_to, lines)
        self._post_note(original.employee_id.sudo(),
                        _('Quyền theo phạm vi tự động (quyết định %s bị thay thế):', original.decision_no or original.id), lines)

    # ------------------------------------------------------------------
    # Nghỉ việc / nghỉ hưu được áp dụng
    # ------------------------------------------------------------------
    @api.model
    def _archive_for_departure(self, employee, decision):
        """Lưu trữ mọi dòng quyền của tài khoản (kể cả cấp tay); có nhật ký và ghi chú. Gọi trong savepoint."""
        employee = employee.sudo()
        self.env['edu.hr.role.assignment']._edu_end_for_departure(employee, decision)
        user = employee.user_id
        if not user:
            return
        grants = self.env['edu.hr.scope.grant'].sudo().search([('user_id', '=', user.id), ('active', '=', True)])
        lines = []
        for grant in grants:
            description = '%s, từ %s' % (self._describe(grant), _fmt(grant.date_from))
            grant.write({'active': False})
            self._audit(employee, 'departure', '%s:%d:%d' % (ARCHIVE, decision.id, grant.id),
                        _('Quyền theo phạm vi (lưu trữ khi nghỉ việc/hưu)'), description, _('đã lưu trữ'),
                        decision.effective_date)
            lines.append(_('Đã lưu trữ quyền %s.', self._describe(grant)))
        self._post_note(employee, _('Quyền theo phạm vi tự động (nghỉ việc/hưu, ngày hiệu lực %s):', _fmt(decision.effective_date)),
                        lines)
