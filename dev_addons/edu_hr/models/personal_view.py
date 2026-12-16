# -*- coding: utf-8 -*-
"""Model transient hiển thị trang cá nhân cho Giảng viên/Chuyên viên."""
import json
import logging
import re
from datetime import date, datetime

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo.tools import json_default

from ..dates import bangkok_today
from .attachment import visible_attachments
from .attachment_access import TRANSFER_FINAL_STATES
from .status_log import WORK_STATUS

# Hai ngữ cảnh giao diện của trang cá nhân. Đây CHỈ là ngữ cảnh hiển thị: không đổi
# loại nhân sự trên hồ sơ và không đổi nhóm quyền của tài khoản.
VIEW_MODES = ('lecturer', 'staff')
MODE_LABELS = {'lecturer': 'Giảng viên', 'staff': 'Chuyên viên'}

_logger = logging.getLogger(__name__)

# Điểm mở rộng tab (NCKH, KPIs...): module khác thêm tab bằng `_edu_extra_tabs`; máy chủ lọc lại mọi mục trả về.
CORE_TAB_KEYS = frozenset({'profile', 'history', 'payslip'})
EXTRA_TAB_KEY = re.compile(r'^[a-z][a-z0-9_]{0,39}$')
EXTRA_TAB_ICON = re.compile(r'^fa fa-[a-z0-9-]{1,40}$')
DEFAULT_TAB_ICON = 'fa fa-puzzle-piece'
DEFAULT_TAB_SEQUENCE = 100


def _strict_json_default(value):
    """Dữ liệu tab chỉ gồm kiểu JSON thuần và ngày/giờ; kiểu khác (recordset, đối tượng...) là lỗi của module mở rộng."""
    if isinstance(value, (date, datetime)):
        return json_default(value)
    raise TypeError('Không chuyển được %s sang JSON' % type(value).__name__)


class PersonalView(models.TransientModel):
    """Trang cá nhân: hồ sơ chỉ đọc của nhân sự đang đăng nhập."""
    _name = 'edu.hr.personal.view'
    _description = 'Trang cá nhân'

    # Thông tin cá nhân (đọc từ hr.employee và hr.version)
    staff_code = fields.Char('Mã nhân sự', readonly=True)
    civil_servant_no = fields.Char('Số hiệu công chức', readonly=True)
    name = fields.Char('Họ và tên', readonly=True)
    alias_name = fields.Char('Tên gọi khác', readonly=True)
    sex = fields.Selection([
        ('male', 'Nam'),
        ('female', 'Nữ'),
        ('other', 'Khác'),
    ], string='Giới tính', readonly=True)
    birthday = fields.Date('Ngày sinh', readonly=True)
    place_of_birth = fields.Char('Nơi sinh', readonly=True)
    native_place = fields.Char('Quê quán', readonly=True)
    ethnicity_id = fields.Many2one('edu.hr.ethnicity', 'Dân tộc', readonly=True)
    country_id = fields.Many2one('res.country', 'Quốc tịch', readonly=True)
    height = fields.Integer('Chiều cao (cm)', readonly=True)
    weight = fields.Integer('Cân nặng (kg)', readonly=True)
    health_status = fields.Char('Tình trạng sức khỏe', readonly=True)
    blood_group = fields.Selection([
        ('A+', 'A+'), ('A-', 'A-'), ('B+', 'B+'), ('B-', 'B-'),
        ('AB+', 'AB+'), ('AB-', 'AB-'), ('O+', 'O+'), ('O-', 'O-'),
    ], string='Nhóm máu', readonly=True)

    identification_id = fields.Char('CCCD/CMT', readonly=True)
    work_email = fields.Char('Email công việc', readonly=True)
    work_phone = fields.Char('Điện thoại cơ quan', readonly=True)
    mobile_phone = fields.Char('Di động', readonly=True)

    # Công tác
    department_id = fields.Many2one('hr.department', 'Đơn vị', readonly=True)
    faculty_id = fields.Many2one('hr.department', 'Khoa/Viện', readonly=True)
    job_id = fields.Many2one('hr.job', 'Chức danh', readonly=True)
    job_title = fields.Char('Chức danh (chuyên môn)', readonly=True)
    position_title = fields.Char('Chức vụ', readonly=True)
    degree_id = fields.Many2one('edu.hr.degree', 'Học vị', readonly=True)
    academic_rank_id = fields.Many2one('edu.hr.academic.rank', 'Học hàm', readonly=True)
    lecturer_type_id = fields.Many2one('edu.hr.lecturer.type', 'Loại giảng viên', readonly=True)
    contact_address = fields.Char('Địa chỉ liên lạc', readonly=True)

    # Loại nhân sự
    staff_type_display = fields.Char('Loại nhân sự', readonly=True, compute='_compute_staff_type')
    staff_role = fields.Selection([
        ('lecturer', 'Giảng viên'),
        ('staff', 'Chuyên viên'),
        ('both', 'Cả hai'),
    ], string='Loại nhân sự (mã)', readonly=True)

    # Ngữ cảnh giao diện Giảng viên / Chuyên viên (chỉ lưu trên phiên làm việc)
    view_mode = fields.Selection([
        ('lecturer', 'Giảng viên'),
        ('staff', 'Chuyên viên'),
    ], string='Đang xem với vai trò', readonly=True)
    is_dual_role = fields.Boolean('Có cả hai vai trò', readonly=True)
    available_modes = fields.Char('Vai trò có thể xem', readonly=True)

    # Trạng thái
    work_status = fields.Selection(WORK_STATUS, string='Trạng thái công tác', readonly=True)

    @api.depends('staff_role')
    def _compute_staff_type(self):
        """Nhãn loại nhân sự suy từ 2 cờ trên hồ sơ."""
        labels = {'lecturer': 'Giảng viên', 'staff': 'Chuyên viên', 'both': 'Cả hai'}
        for rec in self:
            rec.staff_type_display = labels.get(rec.staff_role, '')

    # ------------------------------------------------------------------
    # Dịch vụ hồ sơ: luôn xác định nhân sự từ phiên đăng nhập
    # ------------------------------------------------------------------
    @api.model
    def _edu_employee(self):
        """Hồ sơ của chính người đăng nhập (sudo chỉ để đọc đúng bản ghi của mình)."""
        return self.env['hr.employee']._edu_own_profile().sudo()

    @api.model
    def _edu_available_modes(self, emp):
        """Vai trò giao diện mà hồ sơ được phép xem (suy từ 2 cờ, không từ nhóm quyền)."""
        modes = []
        if emp.is_lecturer:
            modes.append('lecturer')
        if emp.is_staff:
            modes.append('staff')
        return modes

    @api.model
    def _edu_resolve_mode(self, emp, requested=None):
        """Xác thực vai trò được yêu cầu; không hợp lệ thì báo lỗi, không tự đoán."""
        modes = self._edu_available_modes(emp)
        if not modes:
            raise UserError(_('Hồ sơ nhân sự của bạn chưa được khai báo loại nhân sự.'))
        if not requested:
            return modes[0]
        if requested not in VIEW_MODES:
            raise UserError(_('Vai trò giao diện "%s" không hợp lệ.', requested))
        if requested not in modes:
            raise UserError(_(
                'Bạn không có vai trò %s nên không thể xem trang theo vai trò này.',
                MODE_LABELS[requested]))
        return requested

    @api.model
    def default_get(self, fields_list):
        """Tải hồ sơ của nhân sự đăng nhập."""
        res = super().default_get(fields_list)
        emp = self._edu_employee()
        modes = self._edu_available_modes(emp)

        # Chỉ lấy trường trong whitelist (không trả ngân hàng, giấy tờ nhạy cảm)
        res.update({
            'staff_code': emp.staff_code,
            'civil_servant_no': emp.civil_servant_no,
            'name': emp.name,
            'alias_name': emp.alias_name,
            'birthday': emp.birthday,
            'place_of_birth': emp.place_of_birth,
            'native_place': emp.native_place,
            'ethnicity_id': emp.ethnicity_id.id if emp.ethnicity_id else False,
            'height': emp.height,
            'weight': emp.weight,
            'health_status': emp.health_status,
            'blood_group': emp.blood_group,
            'work_email': emp.work_email,
            'work_phone': emp.work_phone,
            'mobile_phone': emp.mobile_phone,
            'contact_address': emp.contact_address,
            'department_id': emp.department_id.id if emp.department_id else False,
            'faculty_id': emp.faculty_id.id if emp.faculty_id else False,
            'job_title': emp.job_title,
            'position_title': emp.position_title,
            'degree_id': emp.degree_id.id if emp.degree_id else False,
            'academic_rank_id': emp.academic_rank_id.id if emp.academic_rank_id else False,
            'lecturer_type_id': emp.lecturer_type_id.id if emp.lecturer_type_id else False,
            'staff_role': emp.staff_role,
            'work_status': emp.work_status,
            'is_dual_role': len(modes) > 1,
            'available_modes': ', '.join(MODE_LABELS[m] for m in modes),
            'view_mode': self._edu_resolve_mode(
                emp, self.env.context.get('edu_hr_view_mode')),
        })
        # Đọc từ version hiện tại (sex, identification_id, job_id, country_id từ version)
        ver = emp.current_version_id
        if ver:
            res.update({
                'sex': ver.sex,
                'identification_id': ver.identification_id,
                'country_id': ver.country_id.id if ver.country_id else False,
                'job_id': ver.job_id.id if ver.job_id else False,
            })
        return res

    @api.model
    def action_open_personal_page(self):
        """Mở Trang cá nhân dạng OWL, mang theo vai trò đang xem (nếu có)."""
        action = self.env['ir.actions.actions']._for_xml_id(
            'edu_hr.action_personal_page')
        context = dict(self.env.context)
        mode = context.pop('edu_hr_view_mode', None)
        if mode:
            context['edu_hr_view_mode'] = mode
        action['context'] = context
        return action

    @api.model
    def get_personal_page(self, view_mode=None):
        """Dữ liệu cho Trang cá nhân OWL.

        Trả đúng danh sách trường whitelist; toàn bộ dữ liệu lấy từ hồ sơ của
        người đăng nhập, không nhận `employee_id` từ client.
        """
        emp = self._edu_employee()
        modes = self._edu_available_modes(emp)
        mode = self._edu_resolve_mode(emp, view_mode)
        ver = emp.current_version_id
        fields_data = {
            'staff_code': emp.staff_code,
            'civil_servant_no': emp.civil_servant_no,
            'name': emp.name,
            'alias_name': emp.alias_name,
            'sex': dict(self._fields['sex']._description_selection(self.env)).get(
                ver.sex, '') if ver else '',
            'birthday': fields.Date.to_string(emp.birthday) if emp.birthday else '',
            'place_of_birth': emp.place_of_birth,
            'native_place': emp.native_place,
            'ethnicity': emp.ethnicity_id.name,
            'country': ver.country_id.name if ver else '',
            'identification_id': ver.identification_id if ver else '',
            'work_email': emp.work_email,
            'work_phone': emp.work_phone,
            'mobile_phone': emp.mobile_phone,
            'contact_address': emp.contact_address,
            'height': emp.height,
            'weight': emp.weight,
            'health_status': emp.health_status,
            'blood_group': emp.blood_group,
            'department': emp.department_id.name,
            'faculty': emp.faculty_id.name,
            'job': (ver.job_id.name if ver else '') or emp.job_title,
            'position_title': emp.position_title,
            'degree': emp.degree_id.name,
            'academic_rank': emp.academic_rank_id.name,
            'lecturer_type': emp.lecturer_type_id.name,
            'work_status': dict(self._fields['work_status']._description_selection(
                self.env)).get(emp.work_status, ''),
            'staff_type': self._edu_staff_type_label(emp),
            **self._edu_vtvl_data(emp),
        }
        return {
            'mode': mode,
            'modes': [{'key': m, 'label': MODE_LABELS[m]} for m in modes],
            'dual': len(modes) > 1,
            'employee': fields_data,
            'groups': self._edu_groups(
                fields_data, mode, self._edu_running_posts(emp) if mode == 'staff' else None),
            'payslip': self._edu_payslip(mode),
            'processes': self._edu_processes(emp),
            # Đợt U: bảng quá trình thống nhất (chỉ thêm khóa; cùng dữ liệu và cùng quyền với các khóa bên cạnh).
            'decisions': self._edu_decisions(emp),
            # Tệp quyết định của CHÍNH nhân sự đăng nhập (máy chủ xác định từ env.user); tải qua route kiểm quyền.
            'decision_files': self.env['edu.hr.attachment.access']._own_decision_files(emp),
            'work_timeline': self.env['edu.hr.work.timeline'].get_work_timeline(),
            # Điểm mở rộng tab: rỗng nếu chưa cài module nào thêm tab. Chỉ thêm khóa; các khóa cũ không đổi.
            'extra_tabs': self._edu_collect_extra_tabs(emp, mode),
        }

    @api.model
    def _edu_extra_tabs(self, emp, mode):
        """Điểm mở rộng cho module khác (ghi đè bằng `_inherit`, gọi `super()` rồi nối thêm).

        `emp`: hồ sơ của CHÍNH người đăng nhập (máy chủ xác định từ `env.user`, không nhận từ máy khách);
        `mode`: vai trò giao diện đang xem (`lecturer` hoặc `staff`). Trả danh sách
        `{'key', 'label', 'icon', 'sequence', 'data'}`; mặc định rỗng. Dữ liệu chỉ gồm trường được liệt kê
        rõ ràng của đúng người này, không trả cả bản ghi.
        """
        return []

    @api.model
    def _edu_collect_extra_tabs(self, emp, mode):
        """Gọi điểm mở rộng và lọc kết quả: tab hỏng hoặc sai khuôn dạng bị bỏ, không làm hỏng Trang cá nhân."""
        try:
            with self.env.cr.savepoint():
                tabs = self._edu_extra_tabs(emp, mode)
        except Exception:  # noqa: BLE001 - lỗi của module mở rộng không được chặn 3 tab chính
            _logger.exception('Trang cá nhân: không tải được tab mở rộng, bỏ qua các tab này.')
            return []
        clean, seen = [], set(CORE_TAB_KEYS)
        for tab in tabs if isinstance(tabs, (list, tuple)) else ():
            if not isinstance(tab, dict):
                continue
            key, label = tab.get('key'), tab.get('label')
            if not isinstance(key, str) or not EXTRA_TAB_KEY.match(key) or key in seen:
                continue
            if not isinstance(label, str) or not label.strip():
                continue
            try:
                json.dumps(tab.get('data'), default=_strict_json_default)
            except (TypeError, ValueError):
                _logger.warning('Trang cá nhân: dữ liệu của tab "%s" không chuyển được sang JSON, bỏ tab.', key)
                continue
            icon, sequence = tab.get('icon'), tab.get('sequence')
            seen.add(key)
            clean.append({
                'key': key,
                'label': label.strip()[:60],
                'icon': icon if isinstance(icon, str) and EXTRA_TAB_ICON.match(icon) else DEFAULT_TAB_ICON,
                'sequence': sequence if isinstance(sequence, int) and not isinstance(sequence, bool)
                else DEFAULT_TAB_SEQUENCE,
                'data': tab.get('data'),
            })
        return sorted(clean, key=lambda item: (item['sequence'], item['key']))

    @api.model
    def _edu_processes(self, emp):
        """Các nhóm quá trình của chính nhân sự (chỉ đọc, whitelist trường); cùng Quá trình công tác là 9 khối."""
        def rows(model, fmt):
            recs = self.env[model].sudo().search(
                [('employee_id', '=', emp.id)], limit=50)
            return [fmt(rec) for rec in recs]

        def period(start, end, approx=False):
            """Khoảng thời gian: ngày đầy đủ, hoặc "~năm" khi là ngày ước lượng."""
            def show(value):
                if not value:
                    return ''
                return '~%s' % value.year if approx else fields.Date.to_string(value)
            return '%s – %s' % (show(start) or '…', show(end) or 'nay')

        def date_range(rec):
            return period(rec.date_from, rec.date_to)

        def salary(rec):
            return {'period': fields.Date.to_string(rec.date_from) if rec.date_from else '',
                    'content': 'Ngạch %s, hệ số %.2f' % (
                        rec.salary_grade_code or '—', rec.coefficient or 0.0)}

        def personal(rec):
            return {'period': period(rec.date_from, rec.date_to, rec.date_approx),
                    'content': rec.content or ''}

        def training(rec):
            return {'period': period(rec.date_start, rec.date_end, rec.date_approx),
                    'content': rec.training_level or ''}

        def refresher(rec):
            content = ' – '.join(x for x in (rec.content, rec.place) if x)
            if rec.certificate:
                content = '%s (chứng chỉ: %s)' % (content, rec.certificate)
            return {'period': date_range(rec), 'content': content}

        def appointment(rec):
            content = ' – '.join(x for x in (
                rec.position_title, rec.department_id.name, rec.decision_no) if x)
            if rec.date_from:
                when = date_range(rec)
            else:  # bản ghi cũ chưa có từ ngày
                when = fields.Date.to_string(rec.date) if rec.date else ''
            return {'period': when, 'content': content}

        def reward(rec):
            content = ' – '.join(x for x in (rec.reward_type, rec.reason) if x)
            return {'period': fields.Date.to_string(rec.date) if rec.date else '',
                    'content': content}

        def discipline(rec):
            content = ' – '.join(x for x in (rec.discipline_type, rec.reason) if x)
            return {'period': fields.Date.to_string(rec.date) if rec.date else '',
                    'content': content}

        def grade(rec):
            content = ' – '.join(x for x in (
                rec.vtvl_id.code, 'Bậc %s' % rec.grade_id.level if rec.grade_id else '',
                'QĐ số %s' % rec.decision_no if rec.decision_no else '') if x)
            return {'period': fields.Date.to_string(rec.date_from) if rec.date_from else '', 'content': content}

        return [
            {'title': 'Diễn biến lương', 'rows': rows('edu.hr.salary.history', salary)},
            {'title': 'Lịch sử bản thân', 'rows': rows('edu.hr.personal.history', personal)},
            {'title': 'Đào tạo', 'rows': rows('edu.hr.training', training)},
            {'title': 'Bồi dưỡng', 'rows': rows('edu.hr.refresher', refresher)},
            {'title': 'Bổ nhiệm', 'rows': rows('edu.hr.appointment', appointment)},
            {'title': 'Khen thưởng', 'rows': rows('edu.hr.reward', reward)},
            {'title': 'Kỷ luật', 'rows': rows('edu.hr.discipline', discipline)},
            {'title': 'Xếp bậc', 'rows': rows('edu.hr.grade.decision', grade)},       # khối thứ 9 (A5)
        ]


    DECISION_LIMIT = 200

    @api.model
    def _edu_decisions(self, emp):
        """Bảng quyết định thống nhất của CHÍNH chủ hồ sơ, mới nhất trước (Đợt U, U2).

        Chỉ 5 loại như danh sách tệp F2 của chính chủ: Bổ nhiệm, Khen thưởng, Kỷ luật, Điều chuyển, Kiêm nhiệm.
        KHÔNG có Nghỉ việc. Điều chuyển chỉ khi quyết định đã chính thức (Đã xác nhận / Đã áp dụng / Đã bị thay thế),
        không bao giờ Nháp hay Đã hủy. Whitelist khóa; nhân sự do máy chủ xác định, không nhận từ máy khách.
        `state` là khóa màu: ok (xanh) / wait (hổ phách) / stop (đỏ) / gone (xám).
        """
        today = bangkok_today(self.env)
        out = []

        def fetch(model, domain=()):
            return self.env[model].sudo().with_context({}).search(
                [('employee_id', '=', emp.id), *domain], limit=self.DECISION_LIMIT)

        def add(order, kind, label, day, rec, content, state, state_label, end=None):
            out.append({
                'kind': kind, 'kind_label': label,
                'date': fields.Date.to_string(day) if day else '',
                'date_to': fields.Date.to_string(end) if end else '',
                'content': content or '', 'decision_no': rec.decision_no or '',
                'state': state, 'state_label': state_label,
                'files': [{'id': att.id, 'name': att.name} for att in visible_attachments(rec)],
                '_key': (-(day.toordinal() if day else 0), order, -rec.id),
            })

        for rec in fetch('edu.hr.appointment'):
            start = rec.date_from or rec.date
            if rec.date_to and rec.date_to < today:
                state, state_label = 'gone', 'Đã kết thúc'
            elif start and start > today:
                state, state_label = 'wait', 'Chờ hiệu lực'
            else:
                state, state_label = 'ok', 'Hiệu lực'
            add(0, 'appointment', 'Bổ nhiệm', start, rec,
                ' – '.join(x for x in (rec.position_title, rec.department_id.name) if x), state, state_label,
                end=rec.date_to)
        for rec in fetch('edu.hr.reward'):
            add(1, 'reward', 'Khen thưởng', rec.date, rec, ' – '.join(x for x in (rec.reward_type, rec.reason) if x),
                'ok', 'Đã ghi nhận')
        for rec in fetch('edu.hr.discipline'):
            add(2, 'discipline', 'Kỷ luật', rec.date, rec,
                ' – '.join(x for x in (rec.discipline_type, rec.reason) if x), 'stop', 'Kỷ luật')
        transfer_states = {'confirmed': ('wait', 'Chờ hiệu lực'), 'applied': ('ok', 'Đã áp dụng'),
                           'superseded': ('gone', 'Đã thay thế')}
        for rec in fetch('edu.hr.transfer', [('state', 'in', TRANSFER_FINAL_STATES)]):
            if rec.transfer_type == 'position':
                content = ' – '.join(x for x in (
                    'Chức vụ mới: %s' % rec.position_to_id.name if rec.position_to_id else '',
                    rec.department_to.name) if x)
            else:
                content = ('%s → %s' % (rec.department_from.name, rec.department_to.name or '—')
                           if rec.department_from else 'Chuyển đến %s' % (rec.department_to.name or '—'))
            add(3, 'transfer', 'Điều chuyển', rec.effective_date, rec, content, *transfer_states[rec.state])
        concurrent_states = {'running': ('ok', 'Đang kiêm nhiệm'), 'pending': ('wait', 'Chờ hiệu lực'),
                             'ended': ('gone', 'Đã kết thúc')}
        for rec in fetch('edu.hr.concurrent.post'):
            add(4, 'concurrent', 'Kiêm nhiệm', rec.date_from, rec,
                ' – '.join(x for x in (rec.position_title, rec.department_id.name) if x),
                *concurrent_states[rec._edu_target_state(today)], end=rec.date_to)
        out.sort(key=lambda row: row['_key'])
        for row in out:
            del row['_key']
        return out[:self.DECISION_LIMIT]

    @api.model
    def _edu_vtvl_data(self, emp):
        """A2: VTVL, bậc và chức vụ quản lý của CHÍNH nhân sự (chỉ đọc, whitelist; `emp` đã là hồ sơ của người đăng nhập)."""
        vtvl, grade = emp.vtvl_id, emp.grade_id
        group_labels = dict(self.env['edu.hr.vtvl']._fields['vtvl_group']._description_selection(self.env))
        posts = []
        assignments = self.env['edu.hr.role.assignment'].sudo().search(
            [('employee_id', '=', emp.id), ('active', '=', True)], order='date_from, id')
        for rec in assignments:
            if rec.state != 'effective':
                continue
            posts.append({
                'title': rec.position_id.name or dict(rec._fields['role']._description_selection(self.env)).get(rec.role, ''),
                'unit': rec.department_id.name or '',
                'code': rec.vtvl_code or '',
                'decision_no': rec.decision_no or '',
                'date_from': fields.Date.to_string(rec.date_from) if rec.date_from else '',
            })
        return {
            'vtvl_code': vtvl.code or '', 'vtvl_name': vtvl.name or '', 'vtvl_group': group_labels.get(vtvl.vtvl_group, ''),
            'vtvl_title': vtvl.title or '', 'grade': ('Bậc %s' % grade.level) if grade else '',
            'manager_posts': posts,
        }

    @api.model
    def _edu_staff_type_label(self, emp):
        if emp.is_lecturer and emp.is_staff:
            return 'Cả hai'
        if emp.is_lecturer:
            return 'Giảng viên'
        if emp.is_staff:
            return 'Chuyên viên'
        return ''

    @api.model
    def _edu_running_posts(self, emp):
        """Kiêm nhiệm ĐANG hiệu lực của chính nhân sự, tính theo ngày Bangkok (không tin `state` lưu sẵn, vì cron
        chỉ đồng bộ mỗi 5 phút). Chỉ trả dữ liệu hiển thị (whitelist), không trả bản ghi."""
        today = bangkok_today(self.env)
        posts = self.env['edu.hr.concurrent.post'].sudo().search(
            [('employee_id', '=', emp.id)], order='date_from, id')
        return [{
            'department': post.department_id.name or '',
            'job': post.job_id.name or '',
            'position_title': post.position_title or '',
        } for post in posts if post._edu_target_state(today) == 'running']

    @api.model
    def _edu_groups(self, data, mode, posts=None):
        """Các nhóm thông tin hiển thị. Giảng viên thấy nhóm chuyên môn giảng dạy,
        Chuyên viên thấy nhóm nghiệp vụ — nội dung khác nhau theo vai trò."""
        def rows(*keys):
            return [{'label': label, 'value': data[key] or '—'} for key, label in keys]

        groups = [{
            'title': 'Thông tin công tác',
            'rows': rows(
                ('department', 'Đơn vị'), ('faculty', 'Khoa/Viện'),
                ('job', 'Chức danh'), ('position_title', 'Chức vụ'),
                ('work_status', 'Trạng thái công tác'), ('staff_type', 'Loại nhân sự')),
        }]
        vtvl_rows = rows(
            ('vtvl_code', 'Mã VTVL'), ('vtvl_name', 'Tên VTVL'), ('vtvl_group', 'Nhóm VTVL'),
            ('vtvl_title', 'Chức danh nghề nghiệp'), ('grade', 'Bậc hiện tại'))
        manager_rows = []
        for index, post in enumerate(data.get('manager_posts') or [], 1):
            prefix = 'Chức vụ quản lý %s – ' % index if len(data['manager_posts']) > 1 else 'Chức vụ quản lý – '
            manager_rows += [
                {'label': prefix + 'Chức vụ', 'value': ('%s (%s)' % (post['title'], post['unit'])) if post['unit'] else post['title'] or '—'},
                {'label': prefix + 'Mã QL của chức vụ', 'value': post['code'] or '—'},
                {'label': prefix + 'Số quyết định', 'value': post['decision_no'] or '—'},
                {'label': prefix + 'Hiệu lực từ', 'value': post['date_from'] or '—'},
            ]
        groups.append({
            'title': 'Vị trí việc làm và bậc nghề nghiệp',
            'rows': vtvl_rows + (manager_rows or [{'label': 'Chức vụ quản lý đang giữ', 'value': '—'}]),
        })
        if mode == 'lecturer':
            groups.append({
                'title': 'Chuyên môn giảng dạy',
                'rows': rows(
                    ('academic_rank', 'Học hàm'), ('degree', 'Học vị'),
                    ('lecturer_type', 'Loại giảng viên')),
            })
        else:
            if posts:
                # Có kiêm nhiệm đang hiệu lực: khối này lấy từ kiêm nhiệm (từng cái một); khối "Thông tin công tác"
                # ở trên vẫn là đơn vị chính. Nhãn phải duy nhất trong nhóm (OWL dùng nhãn làm khóa).
                block_rows = []
                for index, post in enumerate(posts, 1):
                    prefix = 'Kiêm nhiệm %s – ' % index if len(posts) > 1 else ''
                    block_rows += [
                        {'label': prefix + 'Vị trí công việc', 'value': post['job'] or '—'},
                        {'label': prefix + 'Chức vụ', 'value': post['position_title'] or '—'},
                        {'label': prefix + 'Đơn vị công tác', 'value': post['department'] or '—'},
                    ]
            else:
                block_rows = rows(
                    ('job', 'Vị trí công việc'), ('position_title', 'Chức vụ'),
                    ('department', 'Đơn vị công tác'))
            groups.append({'title': 'Nghiệp vụ chuyên viên', 'rows': block_rows})
        groups += [
            {'title': 'Thông tin định danh', 'rows': rows(
                ('staff_code', 'Mã nhân sự'), ('civil_servant_no', 'Số hiệu công chức'),
                ('name', 'Họ và tên'), ('alias_name', 'Tên gọi khác'),
                ('sex', 'Giới tính'), ('birthday', 'Ngày sinh'),
                ('place_of_birth', 'Nơi sinh'), ('native_place', 'Quê quán'),
                ('ethnicity', 'Dân tộc'), ('country', 'Quốc tịch'),
                ('identification_id', 'CCCD/CMT'))},
            {'title': 'Liên hệ', 'rows': rows(
                ('work_email', 'Email công việc'), ('work_phone', 'Điện thoại cơ quan'),
                ('mobile_phone', 'Di động'), ('contact_address', 'Địa chỉ liên lạc'))},
            {'title': 'Sức khỏe', 'rows': rows(
                ('height', 'Chiều cao (cm)'), ('weight', 'Cân nặng (kg)'),
                ('health_status', 'Tình trạng sức khỏe'), ('blood_group', 'Nhóm máu'))},
        ]
        return groups

    @api.model
    def _edu_payslip(self, mode):
        """Bảng lương MINH HỌA cố định, không lấy dữ liệu thật."""
        rows = [
            {'label': 'Lương cơ bản (theo hệ số)', 'amount': '—', 'note': 'MINH HỌA'},
            {'label': 'Phụ cấp chức vụ', 'amount': '—', 'note': 'MINH HỌA'},
            {'label': 'Phụ cấp thâm niên', 'amount': '—', 'note': 'MINH HỌA'},
            {'label': 'Phụ cấp ưu đãi ngành', 'amount': '—', 'note': 'MINH HỌA'},
        ]
        if mode == 'lecturer':
            rows.append({'label': 'Tiền giảng vượt giờ', 'amount': '—', 'note': 'MINH HỌA (nếu có)'})
        else:
            rows.append({'label': 'Phụ cấp trách nhiệm', 'amount': '—', 'note': 'MINH HỌA'})
        rows += [
            {'label': 'Cộng thu nhập', 'amount': '—', 'note': 'MINH HỌA', 'strong': True},
            {'label': 'BHXH, BHYT, BHTN (phần nhân sự)', 'amount': '—', 'note': 'MINH HỌA'},
            {'label': 'Thuế TNCN', 'amount': '—', 'note': 'MINH HỌA'},
            {'label': 'Khấu trừ khác', 'amount': '—', 'note': 'MINH HỌA'},
            {'label': 'Thực lĩnh', 'amount': '—', 'note': 'MINH HỌA', 'strong': True},
        ]
        return {
            'note': 'Bảng lương mẫu (minh họa). Hệ thống chưa triển khai tính lương, '
                    'chọn kỳ, in hoặc công bố lương.',
            'rows': rows,
        }

    @api.model_create_multi
    def create(self, vals_list):
        """Bỏ qua mọi giá trị client gửi lên: trang cá nhân luôn load từ người đăng nhập.

        (default_get được gọi khi mở form từ action; ở đây đảm bảo cả create() trực tiếp qua RPC.)
        """
        records = super().create([{} for _ in vals_list])
        for rec, _vals in zip(records, vals_list):
            rec.update(rec.default_get(list(rec._fields)))
        return records

    @api.model
    def switch_view_mode(self, view_mode):
        """Chuyển ngữ cảnh hiển thị Giảng viên/Chuyên viên (của phiên hiện tại)."""
        if view_mode not in VIEW_MODES:
            raise UserError(_('Vai trò "%s" không hợp lệ.', view_mode))
        emp = self._edu_employee()
        self._edu_resolve_mode(emp, view_mode)  # từ chối nếu không có quyền xem vai trò này
        return {'view_mode': view_mode}
