import base64
import re
from collections import Counter, defaultdict

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.models import BaseModel

from ..dates import bangkok_today
from ..models.hr_employee import EDU_HR_MANAGER, EMAIL_RE
from . import import_utils as U
from .import_roles import RoleSheetPlanner

QUIET = dict(
    tracking_disable=True,
    mail_create_nolog=True,
    mail_create_nosubscribe=True,
    mail_notrack=True,
)
GEN_CODE = '@gen'
STAFF_CHUNK = 50          # số hồ sơ mới tạo trong một lần `create` (lỗi thì lui về từng dòng)
BLOOD_GROUPS = {'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'}
TEMPLATE_FILES = {
    'unit': '/edu_hr/static/xls/mau_don_vi.xlsx',
    'staff': '/edu_hr/static/xls/mau_nhan_su.xlsx',
}

# (cột Excel, trường hr.employee) chép nguyên văn; ô trống = giữ dữ liệu cũ, [XOA] = xóa.
STAFF_TEXT_FIELDS = [
    ('civil_servant_no', 'civil_servant_no'),
    ('alias_name', 'alias_name'),
    ('place_of_birth', 'place_of_birth'),
    ('native_place', 'native_place'),
    ('identification_id', 'identification_id'),
    ('contact_address', 'contact_address'),
    ('health_status', 'health_status'),
    ('phone', 'private_phone'),
    ('permanent_address', 'private_street'),
]
# (cột Excel, trường m2o, model danh mục)
STAFF_CATALOG_FIELDS = [
    ('ethnicity', 'ethnicity_id', 'edu.hr.ethnicity'),
    ('religion', 'religion_id', 'edu.hr.religion'),
    ('degree', 'degree_id', 'edu.hr.degree'),
    ('academic_rank', 'academic_rank_id', 'edu.hr.academic.rank'),
    ('lecturer_type', 'lecturer_type_id', 'edu.hr.lecturer.type'),
]
# B1 (P3): cột "Chức vụ" giữ để tệp cũ còn dùng được nhưng KHÔNG ghi vào hồ sơ và KHÔNG tạo danh mục chức vụ từ chữ.
POSITION_COLUMN = 'position_title'


class EduHrImportLine(models.TransientModel):
    _name = 'edu.hr.import.line'
    _description = 'Dòng nhập Excel (xem trước / kết quả)'
    _order = 'id'           # đúng thứ tự tạo: sheet hồ sơ trước, sheet "Vai và kiêm nhiệm" sau, mỗi sheet theo dòng Excel

    wizard_id = fields.Many2one('edu.hr.import.wizard', required=True, ondelete='cascade')
    sheet = fields.Selection([('staff', 'Nhân sự'), ('roles', 'Vai và kiêm nhiệm')], 'Sheet')
    row_no = fields.Integer('Dòng Excel')
    key = fields.Char('Khóa (mã)')
    name = fields.Char('Tên')
    action = fields.Selection([
        ('create', 'Tạo mới'),
        ('update', 'Cập nhật'),
        ('nochange', 'Không thay đổi'),
        ('error', 'Lỗi'),
        ('conflict', 'Xung đột'),
    ], 'Dự kiến')
    result = fields.Selection([
        ('pending', 'Chưa lưu'),
        ('done', 'Đã lưu'),
        ('failed', 'Lưu thất bại'),
        ('skipped', 'Bỏ qua'),
    ], 'Kết quả', default='pending')
    message = fields.Text('Thông báo')
    diff = fields.Text('Giá trị cũ → mới')


class EduHrImportWizard(models.TransientModel):
    _name = 'edu.hr.import.wizard'
    _description = 'Nhập Excel đơn vị / nhân sự'

    import_type = fields.Selection(
        [('unit', 'Danh mục đơn vị'), ('staff', 'Hồ sơ nhân sự')],
        'Loại dữ liệu', required=True, default='unit')
    file = fields.Binary('File Excel (.xlsx)', attachment=False)
    filename = fields.Char('Tên file')
    state = fields.Selection(
        [('upload', 'Chọn file'), ('preview', 'Xem trước'), ('done', 'Đã nhập')],
        default='upload', required=True)
    line_ids = fields.One2many('edu.hr.import.line', 'wizard_id', 'Chi tiết')
    count_create = fields.Integer(compute='_compute_counts')
    count_update = fields.Integer(compute='_compute_counts')
    count_nochange = fields.Integer(compute='_compute_counts')
    count_error = fields.Integer(compute='_compute_counts')
    count_conflict = fields.Integer(compute='_compute_counts')
    count_done = fields.Integer(compute='_compute_counts')
    count_failed = fields.Integer(compute='_compute_counts')

    # ------------------------------------------------------------------
    # Tiện ích chung
    # ------------------------------------------------------------------
    def _check_manager(self):
        if not self.env.user.has_group(EDU_HR_MANAGER):
            raise AccessError(_('Chỉ người phụ trách nhân sự được nhập dữ liệu.'))

    @api.depends('line_ids.action', 'line_ids.result')
    def _compute_counts(self):
        for wiz in self:
            actions = Counter(wiz.line_ids.mapped('action'))
            results = Counter(wiz.line_ids.mapped('result'))
            wiz.count_create = actions['create']
            wiz.count_update = actions['update']
            wiz.count_nochange = actions['nochange']
            wiz.count_error = actions['error']
            wiz.count_conflict = actions['conflict']
            wiz.count_done = results['done']
            wiz.count_failed = results['failed']

    def _get_data(self):
        self.ensure_one()
        if not self.file:
            raise UserError(_('Hãy chọn file Excel (.xlsx) trước.'))
        return base64.b64decode(self.file)

    def _plan_new(self, row_no, key, name):
        return {
            'row': row_no, 'key': key or '', 'name': name or '', 'action': None,
            'errors': [], 'warnings': [], 'vals': {}, 'record': None,
            'diff': [], 'bank': None, 'conflict': False, 'depth': 0,
            'sheet': 'staff' if self.import_type == 'staff' else False,
        }

    @staticmethod
    def _finish_plan(plan, has_changes):
        if plan['errors']:
            plan['action'] = 'conflict' if plan['conflict'] else 'error'
        elif plan['record'] is None:
            plan['action'] = 'create'
        else:
            plan['action'] = 'update' if has_changes else 'nochange'

    def _display(self, Model, key, value):
        if isinstance(value, tuple):
            return _('%s (danh mục mới)', value[-1])
        if isinstance(value, BaseModel):
            return value.display_name or ''
        if value is False or value is None or value == '':
            return ''
        field = Model._fields.get(key)
        if field is not None:
            if field.type == 'selection':
                return dict(field._description_selection(self.env)).get(value, value)
            if field.type == 'boolean':
                return _('Có') if value else _('Không')
            if field.type == 'date':
                return fields.Date.to_string(value)
        if isinstance(value, bool):
            return _('Có') if value else _('Không')
        return str(value)

    @staticmethod
    def _changed(current, new):
        if isinstance(new, tuple):
            return True
        if isinstance(current, BaseModel):
            current = current.id or False
        if isinstance(new, BaseModel):
            return current != new.id
        if new is False:
            return bool(current)
        if isinstance(new, float):
            return abs((current or 0.0) - new) > 1e-9
        return (current or False) != new

    def _add_diff(self, plan, Model, key, current, new, label=None):
        if not self._changed(current, new):
            return False
        label = label or (Model._fields[key].string if key in Model._fields else key)
        plan['diff'].append((
            label,
            self._display(Model, key, current),
            self._display(Model, key, new),
        ))
        return True

    def _catalog_value(self, plan, model, raw_value, label):
        """Trả về bản ghi danh mục, hoặc tuple chờ tạo mới (có cảnh báo), hoặc False nếu xóa."""
        text = U.cell_text(raw_value)
        if not text:
            return None
        if text.upper() == U.CLEAR_TOKEN:
            return False
        rec = self.env[model]._edu_find(text)
        if rec:
            return rec
        name = ' '.join(text.split())
        plan['warnings'].append(_('Sẽ tạo mới danh mục %s "%s".', label, name))
        return ('@cat', model, name)

    def _resolve(self, value):
        """Chuyển giá trị trong kế hoạch thành giá trị ghi vào ORM."""
        if isinstance(value, tuple):
            if value[0] == '@cat':
                Model = self.env[value[1]]
                rec = Model._edu_find(value[2]) or Model.create({'name': value[2]})
                return rec.id
            if value[0] == '@job':
                Job = self.env['hr.job']
                rec = Job.search([('name', '=ilike', value[1])], limit=1) or Job.create({'name': value[1]})
                return rec.id
        if isinstance(value, BaseModel):
            return value.id
        return value

    # ------------------------------------------------------------------
    # Kế hoạch: đơn vị
    # ------------------------------------------------------------------
    def _plan_units(self, data):
        cols, rows = U.read_sheet(data, U.UNIT_COLUMNS)
        if 'unit_code' not in cols:
            raise UserError(_('File thiếu cột "Mã đơn vị".'))
        Dept = self.env['hr.department'].with_context(active_test=False)
        existing = {d.unit_code: d for d in Dept.search([('unit_code', '!=', False)])}
        parsed = []
        for row_no, raw in rows:
            parsed.append((row_no, raw, U.norm_code(raw.get('unit_code'))))
        file_counts = Counter(code for _r, _raw, code in parsed if code)
        file_parent = {}
        for _r, raw, code in parsed:
            if code:
                file_parent.setdefault(code, U.norm_code(raw.get('parent_code')))
        plans = []
        for row_no, raw, code in parsed:
            name = U.cell_text(raw.get('name'))
            plan = self._plan_new(row_no, code, name)
            plans.append(plan)
            if not code:
                plan['errors'].append(_('Thiếu mã đơn vị.'))
                self._finish_plan(plan, False)
                continue
            if file_counts[code] > 1:
                plan['errors'].append(_('Mã đơn vị trùng trong file.'))
            rec = existing.get(code)
            plan['record'] = rec
            if rec is None and not name:
                plan['errors'].append(_('Thiếu tên đơn vị.'))
            if name:
                plan['vals']['name'] = name
            type_name = U.cell_text(raw.get('unit_type'))
            if type_name:
                plan['vals']['unit_type_id'] = self._catalog_value(
                    plan, 'edu.hr.unit.type', type_name, _('loại đơn vị'))
            elif rec is None:
                plan['errors'].append(_('Thiếu loại đơn vị.'))
            group_name = U.cell_text(raw.get('display_group'))
            if group_name:
                plan['vals']['display_group_id'] = self._catalog_value(
                    plan, 'edu.hr.display.group', group_name, _('nhóm hiển thị'))
            parent_code = U.norm_code(raw.get('parent_code'))
            if parent_code:
                if parent_code == code:
                    plan['errors'].append(_('Đơn vị không thể là cha của chính nó.'))
                elif parent_code not in file_counts and parent_code not in existing:
                    plan['errors'].append(_(
                        'Không tìm thấy đơn vị cha "%s" (trong file hoặc trong hệ thống).', parent_code))
                else:
                    plan['vals']['parent_code'] = parent_code
            # Vòng lặp cha-con trong file
            seen, cur = {code}, file_parent.get(code)
            depth = 0
            while cur and cur in file_parent:
                if cur in seen:
                    plan['errors'].append(_('Cây đơn vị bị vòng lặp quanh "%s".', cur))
                    break
                seen.add(cur)
                cur = file_parent.get(cur)
                depth += 1
            plan['depth'] = depth
            has_changes = False
            if rec is not None and not plan['errors']:
                has_changes |= self._add_diff(plan, Dept, 'name', rec.name, plan['vals'].get('name', rec.name))
                for key in ('unit_type_id', 'display_group_id'):
                    if key in plan['vals']:
                        has_changes |= self._add_diff(plan, Dept, key, rec[key], plan['vals'][key])
                if 'parent_code' in plan['vals']:
                    has_changes |= self._add_diff(
                        plan, Dept, 'parent_code', rec.parent_id.unit_code or False,
                        plan['vals']['parent_code'], label=_('Đơn vị cha'))
            self._finish_plan(plan, has_changes)
        return plans

    def _apply_unit(self, plan):
        Dept = self.env['hr.department'].with_context(**QUIET)
        vals = {}
        for key in ('name', 'unit_type_id', 'display_group_id'):
            if key in plan['vals']:
                vals[key] = self._resolve(plan['vals'][key])
        if 'parent_code' in plan['vals']:
            parent = Dept.with_context(active_test=False).search(
                [('unit_code', '=', plan['vals']['parent_code'])], limit=1)
            vals['parent_id'] = parent.id
        if plan['record'] is None:
            vals['unit_code'] = plan['key']
            Dept.create(vals)
        else:
            plan['record'].with_context(**QUIET).write(vals)

    # ------------------------------------------------------------------
    # Kế hoạch: nhân sự
    # ------------------------------------------------------------------
    def _plan_staff(self, data):
        cols, rows = U.read_sheet(data, U.STAFF_COLUMNS)
        missing = [c for c in ('staff_code', 'name', 'email') if c not in cols]
        if missing:
            raise UserError(_('File thiếu cột bắt buộc: Mã nhân sự, Họ và tên, Email.'))
        if len(rows) > U.MAX_STAFF_ROWS:
            raise UserError(_(
                'File có %(n)s dòng dữ liệu, vượt giới hạn %(max)s dòng mỗi lần nhập. Hãy chia file thành nhiều file, '
                'mỗi file tối đa %(max)s dòng, rồi nhập lần lượt (nhập lại không tạo trùng).',
                n=len(rows), max=U.MAX_STAFF_ROWS))
        Emp = self.env['hr.employee'].with_context(active_test=False)
        Dept = self.env['hr.department'].with_context(active_test=False)
        today = bangkok_today(self.env)
        by_code, by_email = {}, defaultdict(list)
        for emp in Emp.search([]):
            if emp.staff_code:
                by_code[emp.staff_code] = emp
            if emp.work_email:
                by_email[emp.work_email.strip().lower()].append(emp)
        units = {d.unit_code: d for d in Dept.search([('unit_code', '!=', False)])}
        # CCCD hiện có: khóa chuẩn hóa -> các hồ sơ (id) đang giữ; kiểm trùng cùng bộ quy tắc với biểu mẫu.
        cccd_owners = defaultdict(set)
        for version in self.env['hr.version'].sudo().with_context(active_test=False).search_read(
                [('identification_id', '!=', False), ('employee_id', '!=', False)],
                ['identification_id', 'employee_id']):
            key = (version['identification_id'] or '').strip().lower()
            if key:
                cccd_owners[key].add(version['employee_id'][0])

        def cccd_of(raw):
            text = U.cell_text(raw.get('identification_id'))
            return text.lower() if text and text.upper() != U.CLEAR_TOKEN else None

        def code_of(raw):
            return U.cell_text(raw.get('staff_code'))

        def email_of(raw):
            return (U.cell_text(raw.get('email')) or '').lower()

        code_counts = Counter(code_of(raw) for _r, raw in rows if code_of(raw))
        email_counts = Counter(email_of(raw) for _r, raw in rows if email_of(raw))
        cccd_counts = Counter(cccd_of(raw) for _r, raw in rows if cccd_of(raw))
        plans = []
        for row_no, raw in rows:
            code, email = code_of(raw), email_of(raw)
            name = U.cell_text(raw.get('name'))
            plan = self._plan_new(row_no, code or email, name)
            plan['code'] = code                   # sheet "Vai và kiêm nhiệm" trỏ tới hồ sơ theo mã của dòng này
            plans.append(plan)
            errors, vals = plan['errors'], plan['vals']

            # --- Định danh và đối chiếu ---
            if U.is_numeric_cell(raw.get('staff_code')):
                errors.append(_(
                    'Mã nhân sự "%s" là ô số, có thể đã mất số 0 đầu. Hãy định dạng cột dạng văn bản.', code))
            if code and code_counts[code] > 1:
                errors.append(_('Mã nhân sự "%s" trùng trong file.', code))
            if email and email_counts[email] > 1:
                errors.append(_('Email "%s" trùng trong file.', email))
            if email and email.upper() != U.CLEAR_TOKEN and not EMAIL_RE.match(email):
                errors.append(_('Email "%s" không hợp lệ.', email))
            target = None
            mail_owners = by_email.get(email, []) if email else []
            if code:
                target = by_code.get(code)
                if target:
                    others = [e for e in mail_owners if e != target]
                    if others:
                        plan['conflict'] = True
                        errors.append(_(
                            'Xung đột: mã %(code)s thuộc %(a)s nhưng email %(mail)s thuộc hồ sơ khác '
                            '(%(b)s). Không tự gộp.', code=code, a=target.name, mail=email,
                            b=others[0].staff_code or others[0].name))
                elif mail_owners:
                    plan['conflict'] = True
                    errors.append(_(
                        'Xung đột: mã %(code)s chưa có nhưng email %(mail)s đã thuộc hồ sơ "%(b)s" '
                        '(mã %(c)s). Không tự gộp.', code=code, mail=email, b=mail_owners[0].name,
                        c=mail_owners[0].staff_code or _('chưa có')))
            elif email:
                if len(mail_owners) > 1:
                    plan['conflict'] = True
                    errors.append(_('Xung đột: email %s thuộc nhiều hồ sơ.', email))
                elif mail_owners:
                    target = mail_owners[0]
            else:
                errors.append(_('Thiếu cả mã nhân sự và email.'))
            plan['record'] = target
            creating = target is None
            if creating and not errors and not code:
                vals['staff_code'] = GEN_CODE
                plan['warnings'].append(_('Thiếu mã nhân sự: hệ thống sẽ tự sinh khi lưu.'))
            elif code and (target is None or target.staff_code != code):
                vals['staff_code'] = code
            elif target is not None and not target.staff_code:
                vals['staff_code'] = GEN_CODE
                plan['warnings'].append(_('Hồ sơ chưa có mã: hệ thống sẽ tự sinh mã khi lưu.'))

            # --- Họ tên, email ---
            if name and name.upper() == U.CLEAR_TOKEN:
                errors.append(_('Không thể xóa Họ và tên (trường bắt buộc).'))
            elif name:
                vals['name'] = name
            elif creating:
                errors.append(_('Thiếu họ và tên.'))
            if email.upper() == U.CLEAR_TOKEN:
                errors.append(_('Không thể xóa Email (trường bắt buộc).'))
            elif email:
                if creating:
                    vals['work_email'] = email
                elif (target.work_email or '').strip().lower() != email:
                    if target.user_id:
                        plan['warnings'].append(_(
                            'Email trong file khác email hồ sơ (%s) và hồ sơ đã có tài khoản: không đổi '
                            'qua nhập Excel.', target.work_email))
                    else:
                        vals['work_email'] = email
            elif creating:
                errors.append(_('Thiếu email.'))

            # --- Đơn vị: bộ môn nếu có, nếu không thì mã đơn vị (D5) ---
            unit_c = U.norm_code(raw.get('unit_code'))
            fac_c = U.norm_code(raw.get('faculty_code'))
            dept_c = U.norm_code(raw.get('dept_code'))
            target_code = dept_c or unit_c or fac_c
            if target_code:
                dep = units.get(target_code)
                if not dep:
                    errors.append(_(
                        'Không tìm thấy đơn vị "%s". Hãy nhập danh mục đơn vị trước.', target_code))
                else:
                    if unit_c and unit_c != target_code:
                        chain, parent = set(), dep.parent_id
                        while parent:
                            chain.add(parent.unit_code)
                            parent = parent.parent_id
                        if unit_c not in chain:
                            errors.append(_(
                                'Mã đơn vị "%(u)s" không khớp: "%(d)s" không thuộc đơn vị này.',
                                u=unit_c, d=target_code))
                    if fac_c and (not dep.faculty_id or dep.faculty_id.unit_code != fac_c):
                        errors.append(_(
                            'Khoa "%(f)s" không khớp cây đơn vị: "%(d)s" thuộc khoa "%(r)s".',
                            f=fac_c, d=target_code, r=dep.faculty_id.unit_code or _('không có')))
                    vals['department_id'] = dep
            elif creating:
                errors.append(_('Thiếu đơn vị (Mã đơn vị / Khoa / Bộ môn).'))

            # --- Loại nhân sự (hai cờ) ---
            for col, key in (('is_lecturer', 'is_lecturer'), ('is_staff', 'is_staff')):
                if raw.get(col) is None:
                    continue
                try:
                    vals[key] = U.parse_flag(raw.get(col))
                except ValueError as exc:
                    errors.append(str(exc))
            final_lecturer = vals.get('is_lecturer', target.is_lecturer if target else False)
            final_staff = vals.get('is_staff', target.is_staff if target else False)
            if not (final_lecturer or final_staff):
                errors.append(_('Phải chọn ít nhất một loại: Giảng viên hoặc Chuyên viên.'))

            # --- Giới tính, ngày sinh, số ---
            sex_text = U.cell_text(raw.get('sex'))
            if sex_text:
                sex = U.SEX_ALIASES.get(U.norm_text(sex_text))
                if sex:
                    vals['sex'] = sex
                else:
                    errors.append(_('Giới tính "%s" không hợp lệ (Nam/Nữ).', sex_text))
            try:
                birthday = U.parse_date(raw.get('birthday'))
                if birthday:
                    vals['birthday'] = birthday
            except ValueError as exc:
                errors.append(_('Ngày sinh: %s', exc))
            for col, key in (('height', 'height'), ('weight', 'weight')):
                try:
                    num = U.parse_float(raw.get(col))
                    if num is not None:
                        vals[key] = num
                except ValueError as exc:
                    errors.append(_('%(c)s: %(e)s', c=col, e=exc))
            blood = U.cell_text(raw.get('blood_group'))
            if blood:
                if blood.upper() == U.CLEAR_TOKEN:
                    vals['blood_group'] = False
                elif blood.upper() in BLOOD_GROUPS:
                    vals['blood_group'] = blood.upper()
                else:
                    errors.append(_('Nhóm máu "%s" không hợp lệ.', blood))

            # --- Văn bản tự do ---
            for col, key in STAFF_TEXT_FIELDS:
                text = U.cell_text(raw.get(col))
                if not text:
                    continue
                if text.upper() == U.CLEAR_TOKEN:
                    vals[key] = False
                    continue
                if key == 'identification_id' and U.is_numeric_cell(raw.get(col)):
                    plan['warnings'].append(_('CCCD là ô số, có thể mất số 0 đầu.'))
                vals[key] = text

            cccd = cccd_of(raw)
            if cccd:
                if cccd_counts[cccd] > 1:
                    errors.append(_('CCCD "%s" trùng trong file.', U.cell_text(raw.get('identification_id'))))
                elif cccd_owners.get(cccd, set()) - ({target.id} if target else set()):
                    errors.append(_(
                        'CCCD "%s" đã thuộc hồ sơ nhân sự khác.', U.cell_text(raw.get('identification_id'))))
            if U.cell_text(raw.get('tax_code')):
                plan['warnings'].append(_(
                    'Cột Mã số thuế không được nhập vào hệ thống; giá trị đã bị bỏ qua.'))

            # --- Danh mục ---
            for col, key, model in STAFF_CATALOG_FIELDS:
                value = self._catalog_value(
                    plan, model, raw.get(col), self.env[model]._description.lower())
                if value is not None:
                    vals[key] = value
            if U.cell_text(raw.get(POSITION_COLUMN)):
                plan['warnings'].append(_(
                    'Chức vụ quản lý cấp ở Ma trận phân quyền; giá trị ở cột Chức vụ không được lưu (đã bỏ qua).'))
            job_name = U.cell_text(raw.get('job'))
            if job_name:
                if job_name.upper() == U.CLEAR_TOKEN:
                    vals['job_id'] = False
                else:
                    job = self.env['hr.job'].search([('name', '=ilike', job_name)], limit=1)
                    vals['job_id'] = job or ('@job', job_name)
                    if not job:
                        plan['warnings'].append(_('Sẽ tạo mới chức danh "%s".', job_name))

            # --- Vị trí việc làm (VTVL) và bậc nghề nghiệp (A3) ---
            self._plan_vtvl(plan, raw, vals, target)

            # --- Trạng thái công tác ---
            status_text = U.cell_text(raw.get('status'))
            new_status = None
            if status_text:
                new_status = U.STATUS_ALIASES.get(U.norm_text(status_text))
                if not new_status:
                    errors.append(_('Trạng thái "%s" không hợp lệ.', status_text))
            try:
                status_date = U.parse_date(raw.get('status_date'))
            except ValueError as exc:
                errors.append(_('Ngày hiệu lực trạng thái: %s', exc))
                status_date = None
            status_reason = U.cell_text(raw.get('status_reason'))
            effective_status = new_status or (target.work_status if target else 'active')
            if new_status and (creating or target.work_status != new_status):
                vals['work_status'] = new_status
            if status_date:
                vals['work_status_date'] = status_date
            if status_reason:
                vals['work_status_reason'] = status_reason
            if effective_status in ('resigned', 'retired'):
                final_date = status_date or (target.work_status_date if target else None)
                final_reason = status_reason or (target.work_status_reason if target else None)
                label = dict(self.env['hr.employee']._fields['work_status']
                             ._description_selection(self.env))[effective_status]
                if not final_date:
                    errors.append(_('Trạng thái "%s" bắt buộc có Ngày hiệu lực trạng thái.', label))
                if not final_reason:
                    errors.append(_('Trạng thái "%s" bắt buộc có Lý do trạng thái.', label))
            elif effective_status == 'on_leave' and not (
                    status_date or (target and target.work_status_date)):
                plan['warnings'].append(_('Tạm nghỉ chưa có ngày hiệu lực (khuyến nghị bổ sung).'))
            if status_date and effective_status != 'active' and status_date > today:
                if effective_status in ('resigned', 'retired'):
                    errors.append(_(
                        'Ngày hiệu lực nằm trong tương lai. '
                        'Đặt lịch tại mục Quyết định nghỉ việc và nghỉ hưu.'))
                else:
                    errors.append(_('Ngày hiệu lực tạm nghỉ nằm trong tương lai, chưa được hỗ trợ.'))
            if vals.get('work_status') in ('resigned', 'retired') and not self.env.user._edu_is_hr_admin():
                errors.append(_(
                    'Chỉ Admin kiêm Phụ trách nhân sự được đặt trạng thái nghỉ việc hoặc nghỉ hưu bằng Excel.'))
            if target and target.user_id and vals.get('work_status') in ('resigned', 'retired'):
                errors.append(_(
                    'Hồ sơ đã có tài khoản. Hãy dùng Quyết định nghỉ việc và nghỉ hưu để xác nhận và khóa tài khoản.'))

            # --- Ngân hàng ---
            account = U.cell_text(raw.get('bank_account'))
            if account:
                plan['bank'] = (account, U.cell_text(raw.get('bank_name')))
                if U.is_numeric_cell(raw.get('bank_account')):
                    plan['warnings'].append(_('Số tài khoản là ô số, có thể mất số 0 đầu.'))

            # --- Xóa trường bắt buộc không cho phép ---
            for key in ('name', 'work_email', 'department_id'):
                if vals.get(key) is False:
                    errors.append(_('Không thể xóa trường bắt buộc.'))

            # --- So sánh với hồ sơ hiện có ---
            has_changes = False
            if target is not None and not errors:
                for key, new in vals.items():
                    if key == 'staff_code' and new == GEN_CODE:
                        has_changes |= self._add_diff(
                            plan, Emp, key, target.staff_code, _('(tự sinh)'), label=_('Mã nhân sự'))
                        continue
                    has_changes |= self._add_diff(plan, Emp, key, target[key], new)
                if plan['bank']:
                    current_accounts = target.sudo().bank_account_ids.mapped('acc_number')
                    if plan['bank'][0] not in current_accounts:
                        plan['diff'].append((
                            _('Tài khoản ngân hàng'), ', '.join(current_accounts), plan['bank'][0]))
                        has_changes = True
            self._finish_plan(plan, has_changes)
        return plans

    def _plan_vtvl(self, plan, raw, vals, target):
        """Cột "Mã VTVL" và "Bậc": kiểm chặt (không tự tạo danh mục, không nhận VTVL quản lý, bậc phải thuộc VTVL). Ô trống
        = giữ dữ liệu cũ; `[XOA]` = xóa. Tự xác định bậc: VTVL chỉ có một bậc, hoặc CM76 theo chức danh nghề nghiệp
        (cùng quy tắc `hr.version._edu_auto_grade`); VTVL nhiều bậc khác không bao giờ tự đoán."""
        errors, warnings = plan['errors'], plan['warnings']
        code_text, grade_text = U.cell_text(raw.get('vtvl')), U.cell_text(raw.get('grade'))
        if not code_text and not grade_text:
            return
        Vtvl, Grade = self.env['edu.hr.vtvl'], self.env['edu.hr.grade']
        clear_vtvl = bool(code_text) and code_text.upper() == U.CLEAR_TOKEN
        clear_grade = bool(grade_text) and grade_text.upper() == U.CLEAR_TOKEN
        current = target.vtvl_id if target else Vtvl
        vtvl = current
        if code_text and clear_vtvl:
            vtvl = Vtvl
            vals['vtvl_id'] = False
            vals['grade_id'] = False
            if grade_text and not clear_grade:
                errors.append(_('Xóa Mã VTVL thì không nhập Bậc.'))
        elif code_text:
            code = re.sub(r'\s+', '', code_text).upper()
            found = Vtvl.with_context(active_test=False).search([('code', '=', code)], limit=1)
            if not found:
                errors.append(_('Mã VTVL "%s" không có trong danh mục VTVL.', code_text))
                vtvl = None
            elif not found.active:
                errors.append(_('Mã VTVL "%s" đã ngừng sử dụng.', found.code))
                vtvl = None
            elif found.vtvl_group == 'QL':
                errors.append(_('Mã VTVL "%s" là VTVL quản lý: không nhập ở hồ sơ, chức vụ quản lý cấp ở Ma trận phân quyền.',
                                found.code))
                vtvl = None
            else:
                vtvl = found
                if found != current:
                    vals['vtvl_id'] = found                          # cùng VTVL: không ghi lại (tránh tự gán bậc đè [XOA])
                    if clear_grade:
                        errors.append(_('Không vừa đổi Mã VTVL vừa [XOA] Bậc: đổi VTVL trước, xóa Bậc ở lần nhập sau.'))
        if vtvl is None:
            return                                                    # mã sai: lỗi đã ghi, không kiểm bậc tiếp
        if grade_text and clear_grade:
            vals['grade_id'] = False
        elif grade_text:
            match = re.match(r'^(?:bac\s*)?(\d+)(?:[.,]0+)?$', U.norm_text(grade_text))
            if not match:
                errors.append(_('Bậc "%s" không hợp lệ (nhập số từ 1 đến 5).', grade_text))
                return
            grade = Grade.search([('level', '=', int(match.group(1)))], limit=1)
            valid = ', '.join(str(level) for level in sorted(vtvl.grade_ids.mapped('level')))
            if not vtvl:
                errors.append(_('Có Bậc nhưng hồ sơ chưa có VTVL: nhập Mã VTVL cùng dòng.'))
            elif vtvl.grade_mode == 'inherit':
                errors.append(_('VTVL %s giữ bậc của vị trí đang giữ, không nhập Bậc.', vtvl.code))
            elif not grade or grade not in vtvl.grade_ids:
                errors.append(_('Bậc %(g)s không thuộc các bậc hợp lệ của VTVL %(c)s (%(v)s).',
                                g=match.group(1), c=vtvl.code, v=valid))
            else:
                vals['grade_id'] = grade
            return
        if clear_vtvl or not code_text or not vtvl or vtvl == current or vtvl.grade_mode != 'own':
            return
        # Đổi sang VTVL khác mà không nêu Bậc: bậc cũ không còn hợp lệ thì bỏ; xem bậc có tự xác định được không.
        if target and target.grade_id and target.grade_id not in vtvl.grade_ids:
            vals['grade_id'] = False
            warnings.append(_('Bậc cũ (%s) không thuộc VTVL mới nên được bỏ.', target.grade_id.display_name))
        elif target and target.grade_id:
            return
        if len(vtvl.grade_ids) == 1:
            warnings.append(_('Bậc sẽ tự xác định theo VTVL %(c)s: %(g)s.', c=vtvl.code, g=vtvl.grade_ids.display_name))
            return
        job = vals.get('job_id', target.job_id if target else None)
        rank = vals.get('academic_rank_id', target.academic_rank_id if target else None)
        job_name = job[-1] if isinstance(job, tuple) else (job.name if job else '')
        rank_name = rank[-1] if isinstance(rank, tuple) else (rank.name if rank else '')
        suggested, basis = self.env['hr.version']._edu_grade_basis(
            vtvl, job_name, rank_name, target.job_title if target else '')
        if suggested:
            warnings.append(_('Bậc sẽ tự gán theo %(b)s: %(g)s.', b=basis, g=suggested.display_name))
        else:
            warnings.append(_('Chưa có bậc: VTVL %(c)s có các bậc %(v)s, hệ thống không tự đoán. Nhập cột Bậc hoặc bổ sung sau.',
                              c=vtvl.code, v=', '.join(str(lv) for lv in sorted(vtvl.grade_ids.mapped('level')))))

    def _apply_staff(self, plan):
        Emp = self.env['hr.employee'].with_context(**QUIET, edu_hr_source='import')
        vals = {}
        for key, value in plan['vals'].items():
            if key == 'staff_code' and value == GEN_CODE:
                vals[key] = Emp._edu_next_staff_code()
            else:
                vals[key] = self._resolve(value)
        if plan['record'] is None:
            vals.setdefault('is_lecturer', False)
            vals.setdefault('is_staff', False)
            employee = Emp.create(vals)
        else:
            employee = plan['record'].with_context(**QUIET, edu_hr_source='import')
            if vals:
                employee.write(vals)
        if plan['bank']:
            self._apply_bank(employee, *plan['bank'])

    def _apply_staff_batch(self, plans, reserved):
        """Tạo một lô hồ sơ MỚI bằng một lần `create` (cùng hàm `create` của từng dòng, chỉ gọi một lần cho cả lô).

        Không tắt thêm gì so với từng dòng: vẫn `QUIET` như cũ, vẫn ghi nhật ký tạo hồ sơ, phiên bản công tác, liên hệ
        và ngân hàng. `reserved` là các mã nêu rõ trong tệp, mã tự sinh bỏ qua chúng để không đụng nhau."""
        Emp = self.env['hr.employee'].with_context(**QUIET, edu_hr_source='import')
        next_code = None
        vals_list = []
        for plan in plans:
            vals = {}
            for key, value in plan['vals'].items():
                if key == 'staff_code' and value == GEN_CODE:
                    next_code = self._next_free_code(Emp, next_code, reserved)
                    vals[key] = next_code
                else:
                    vals[key] = self._resolve(value)
            vals.setdefault('is_lecturer', False)
            vals.setdefault('is_staff', False)
            vals_list.append(vals)
        employees = Emp.create(vals_list)
        for plan, employee in zip(plans, employees):
            if plan['bank']:
                self._apply_bank(employee, *plan['bank'])

    @staticmethod
    def _next_free_code(Emp, previous, reserved):
        code = Emp._edu_next_staff_code() if previous is None else previous
        while True:
            if previous is not None:
                code = str(int(code) + 1).zfill(len(code))
            if code not in reserved:
                return code
            previous = code

    def _apply_bank(self, employee, account, bank_name):
        emp = employee.sudo()
        partner = emp.work_contact_id
        if not partner or account in emp.bank_account_ids.mapped('acc_number'):
            return
        bank = self.env['res.bank']
        if bank_name:
            Bank = self.env['res.bank'].sudo()
            bank = Bank.search([('name', '=ilike', bank_name)], limit=1) or Bank.create({'name': bank_name})
        partner_bank = self.env['res.partner.bank'].sudo().create({
            'acc_number': account,
            'partner_id': partner.id,
            'bank_id': bank.id or False,
        })
        employee.write({'bank_account_ids': [(4, partner_bank.id)]})

    # ------------------------------------------------------------------
    # Hành động
    # ------------------------------------------------------------------
    def _build_plans(self):
        data = self._get_data()
        if self.import_type == 'unit':
            return self._plan_units(data)
        roles = RoleSheetPlanner.read(data)
        if roles is not None and roles[0] == 0:
            raise UserError(_('Tệp nhập nhân sự phải để sheet hồ sơ ở vị trí sheet đầu tiên; sheet "%s" đặt phía sau.',
                              U.ROLE_SHEET_TITLE))
        plans = self._plan_staff(data)
        if roles is None or not roles[2]:
            return plans                          # không có sheet vai, hoặc sheet trống: như trước đợt 2.21
        _index, cols, rows = roles
        if not self.env.user._edu_is_hr_admin():
            raise UserError(_('Chỉ Admin kiêm Phụ trách nhân sự nhập được sheet "%s". Hãy bỏ các dòng của sheet này '
                              'hoặc nhờ Admin kiêm Phụ trách nhập.', U.ROLE_SHEET_TITLE))
        problem = RoleSheetPlanner.check_columns(cols)
        if problem:
            raise UserError(problem)
        if len(rows) > U.MAX_STAFF_ROWS:
            raise UserError(_('Sheet "%(sheet)s" có %(n)s dòng, vượt giới hạn %(max)s dòng mỗi lần nhập.',
                              sheet=U.ROLE_SHEET_TITLE, n=len(rows), max=U.MAX_STAFF_ROWS))
        return plans + RoleSheetPlanner(self, plans).plan(rows)

    @staticmethod
    def _plan_message(plan):
        return '\n'.join(plan['errors'] + plan['warnings'])

    @staticmethod
    def _plan_diff_text(plan):
        return '\n'.join('%s: %s → %s' % (label, old or '∅', new or '∅')
                         for label, old, new in plan['diff'])

    def _write_lines(self, plans, results=None):
        results = results or {}
        self.line_ids.unlink()
        vals_list = []
        for plan in plans:
            result, extra = results.get(self._result_key(plan), ('pending', ''))
            if plan['action'] in ('nochange', 'error', 'conflict') and result == 'pending':
                result = 'skipped' if results else 'pending'
            message = self._plan_message(plan)
            if extra:
                message = (message + '\n' if message else '') + extra
            vals_list.append({
                'wizard_id': self.id,
                'sheet': plan.get('sheet') or False,
                'row_no': plan['row'],
                'key': plan['key'],
                'name': plan['name'],
                'action': plan['action'],
                'result': result,
                'message': message,
                'diff': self._plan_diff_text(plan),
            })
        self.env['edu.hr.import.line'].create(vals_list)

    def action_preview(self):
        self._check_manager()
        self.ensure_one()
        plans = self._build_plans()
        self._write_lines(plans)
        self.state = 'preview'
        return self._reopen()

    def action_confirm(self):
        """Chỉ ghi các dòng Tạo mới / Cập nhật hợp lệ; dòng lỗi, xung đột, không đổi được bỏ qua."""
        self._check_manager()
        self.ensure_one()
        if self.state != 'preview':
            raise UserError(_('Hãy xem trước trước khi xác nhận.'))
        plans = self._build_plans()
        if any(plan.get('sheet') == 'roles' for plan in plans):
            return self._confirm_all_or_nothing(plans)
        ordered = sorted(plans, key=lambda p: (p['depth'], p['row'])) \
            if self.import_type == 'unit' else plans
        results = {}

        def apply_one(plan):
            try:
                with self.env.cr.savepoint():
                    if self.import_type == 'unit':
                        self._apply_unit(plan)
                    else:
                        self._apply_staff(plan)
                results[self._result_key(plan)] = ('done', '')
            except Exception as exc:  # noqa: BLE001 - mỗi dòng độc lập
                results[self._result_key(plan)] = ('failed', _('Lưu thất bại: %s', exc))

        reserved = {p['vals']['staff_code'] for p in plans
                    if p['vals'].get('staff_code') and p['vals']['staff_code'] != GEN_CODE}
        chunk = []

        def flush():
            """Cả lô trong một savepoint; lỗi ở bất kỳ dòng nào thì hoàn lại lô và làm lại từng dòng như trước."""
            if not chunk:
                return
            try:
                with self.env.cr.savepoint():
                    self._apply_staff_batch(chunk, reserved)
                for plan in chunk:
                    results[self._result_key(plan)] = ('done', '')
            except Exception:  # noqa: BLE001 - tìm đúng dòng lỗi bằng cách lưu lại từng dòng
                for plan in chunk:
                    apply_one(plan)
            chunk.clear()

        for plan in ordered:
            if plan['action'] not in ('create', 'update'):
                continue
            if self.import_type == 'staff' and plan['action'] == 'create' and plan['record'] is None:
                chunk.append(plan)
                if len(chunk) >= STAFF_CHUNK:
                    flush()
                continue
            flush()                       # dòng cập nhật/đơn vị chạy sau khi mọi hồ sơ mới trước nó đã được lưu
            apply_one(plan)
        flush()
        self._write_lines(plans, results or {None: ('pending', '')})
        self.state = 'done'
        return self._reopen()

    SHEET_LABELS = {'staff': 'Nhân sự', 'roles': U.ROLE_SHEET_TITLE}

    def _confirm_all_or_nothing(self, plans):
        """Tệp có dòng ở sheet "Vai và kiêm nhiệm" (đợt 2.21, chủ dự án chốt G2): CẢ tệp phải sạch Lỗi/Xung đột, rồi lưu
        hồ sơ, vai, kiêm nhiệm trong MỘT giao dịch. Lỗi ở bất kỳ dòng nào thì không lưu gì (kể cả hồ sơ)."""
        blocking = [plan for plan in plans if plan['action'] in ('error', 'conflict')]
        if blocking:
            details = '\n'.join('- %s dòng %s: %s' % (self.SHEET_LABELS[plan['sheet']], plan['row'], plan['errors'][0])
                                for plan in blocking[:20])
            more = _('\n... và %s dòng khác.', len(blocking) - 20) if len(blocking) > 20 else ''
            raise UserError(_('Tệp có sheet "%(sheet)s" chỉ lưu khi cả tệp không còn dòng Lỗi hoặc Xung đột. Chưa lưu gì. '
                              'Hãy sửa:\n%(rows)s%(more)s', sheet=U.ROLE_SHEET_TITLE, rows=details, more=more))
        staff = [plan for plan in plans if plan['sheet'] == 'staff']
        roles = [plan for plan in plans if plan['sheet'] == 'roles']
        try:
            with self.env.cr.savepoint():
                self._apply_staff_strict(staff)
                RoleSheetPlanner(self, staff).apply(roles)
        except (UserError, ValidationError, AccessError) as exc:
            raise UserError(_('Không lưu gì (toàn bộ tệp được hoàn tác). Lỗi: %s', exc.args[0] if exc.args else exc))
        results = {self._result_key(plan): ('done', '') for plan in plans if plan['action'] in ('create', 'update')}
        self._write_lines(plans, results or {None: ('pending', '')})
        self.state = 'done'
        return self._reopen()

    def _apply_staff_strict(self, plans):
        """Lưu hồ sơ như `action_confirm` (lô tạo mới, cập nhật theo thứ tự dòng) nhưng KHÔNG nuốt lỗi từng dòng."""
        reserved = {p['vals']['staff_code'] for p in plans
                    if p['vals'].get('staff_code') and p['vals']['staff_code'] != GEN_CODE}
        chunk = []

        def flush():
            if chunk:
                self._apply_staff_batch(list(chunk), reserved)
                chunk.clear()

        for plan in plans:
            if plan['action'] not in ('create', 'update'):
                continue
            if plan['action'] == 'create' and plan['record'] is None:
                chunk.append(plan)
                if len(chunk) >= STAFF_CHUNK:
                    flush()
                continue
            flush()
            self._apply_staff(plan)
        flush()

    @staticmethod
    def _result_key(plan):
        return (plan.get('sheet') or False, plan['row'])

    def action_reset(self):
        self._check_manager()
        self.ensure_one()
        self.line_ids.unlink()
        self.state = 'upload'
        return self._reopen()

    def action_download_template(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': TEMPLATE_FILES[self.import_type],
            'target': 'self',
        }

    def _reopen(self):
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }
