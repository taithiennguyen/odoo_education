"""Nhập tỷ lệ bậc (Phụ lục II) và biên chế theo VTVL bằng Excel – kiểm chặt như bản CSV nền, nạp lại không mất lịch sử.

File .xlsx có hai sheet (theo tên, không phân biệt dấu/hoa thường):
- "Tỷ lệ bậc": cột `Mã VTVL`, `Bậc`, rồi các cột năm 2026..2031 (dấu "-" hoặc ô trống = chưa có viên chức). Đúng cách trình bày của
  Phụ lục II. 2026 là thực trạng; 2027-2031 là tỷ lệ áp dụng.
- "Biên chế": cột `Mã VTVL`, `Năm` (2027-2031), `Biên chế`, `Nguồn` (tùy chọn).

Quy tắc: toàn bộ file hợp lệ mới lưu được (một lỗi thì không lưu gì). Bộ tỷ lệ có **phiên bản** (nhãn văn bản): nạp lại cùng phiên bản thì sửa
tại chỗ (dòng không còn trong file được lưu trữ); nạp phiên bản khác thì dòng đang dùng của cùng (VTVL, năm) được **lưu trữ**, không
xóa. Mỗi lần lưu ghi một dòng vào "Lịch sử nhập tỷ lệ và biên chế" (ai, khi nào, đổi gì).
"""
import base64
import io
import re

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

from ..models.grade_quota import ILLUSTRATIVE_LABEL
from ..models.hr_employee import EDU_HR_MANAGER
from ..quota_rules import FIRST_YEAR, LAST_YEAR, group_problems
from ..text_utils import norm_text

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_ROWS = 2000
QUOTA_SHEET, HEADCOUNT_SHEET = 'ty le bac', 'bien che'
CODE_HEADERS = {'ma vtvl', 'vtvl', 'ma'}
GRADE_HEADERS = {'bac'}
YEAR_HEADERS = {'nam'}
HEADCOUNT_HEADERS = {'bien che', 'so bien che', 'so luong'}
SOURCE_HEADERS = {'nguon'}
EMPTY_MARKS = {'', '-', '–', '—'}
TEMPLATE_URL = '/edu_hr/static/xls/mau_ty_le_bac.xlsx'
ACTIONS = [('create', 'Tạo mới'), ('update', 'Cập nhật'), ('archive', 'Lưu trữ'), ('nochange', 'Không đổi'), ('error', 'Lỗi')]


class EduHrQuotaImportLine(models.TransientModel):
    _name = 'edu.hr.quota.import.line'
    _description = 'Dòng xem trước nhập tỷ lệ bậc / biên chế'
    _order = 'id'

    wizard_id = fields.Many2one('edu.hr.quota.import.wizard', required=True, ondelete='cascade')
    sheet = fields.Char('Sheet')
    row_no = fields.Integer('Dòng Excel', aggregator=None)
    key = fields.Char('VTVL · Bậc · Năm')
    action = fields.Selection(ACTIONS, 'Dự kiến')
    diff = fields.Char('Giá trị cũ → mới')
    message = fields.Text('Thông báo')


class EduHrQuotaImportHistory(models.Model):
    _name = 'edu.hr.quota.import.history'
    _description = 'Lịch sử nhập tỷ lệ bậc và biên chế'
    _order = 'id desc'

    version = fields.Char('Phiên bản tỷ lệ', readonly=True)
    filename = fields.Char('Tên file', readonly=True)
    user_id = fields.Many2one('res.users', 'Người nhập', readonly=True)
    create_date = fields.Datetime('Thời điểm', readonly=True)
    summary = fields.Char('Tóm tắt', readonly=True)

    @api.depends('version', 'filename', 'create_date')
    def _compute_display_name(self):
        for rec in self:
            label = rec.version or rec.filename
            rec.display_name = _('Lần nhập tỷ lệ – %s', label) if label else _('Lần nhập tỷ lệ bậc và biên chế')
    detail = fields.Text('Chi tiết thay đổi (cũ → mới)', readonly=True)


class EduHrQuotaImportWizard(models.TransientModel):
    _name = 'edu.hr.quota.import.wizard'
    _description = 'Nhập Excel tỷ lệ bậc và biên chế'

    file = fields.Binary('File Excel (.xlsx)', attachment=False)
    filename = fields.Char('Tên file')
    version = fields.Char('Phiên bản tỷ lệ', required=True, default='Phụ lục II v9 (dự thảo)',
                          help='Nhãn phiên bản của Phụ lục II. Nạp phiên bản mới thì tỷ lệ đang dùng của cùng VTVL và năm được lưu trữ.')
    headcount_illustrative = fields.Boolean('Biên chế trong file là số MINH HỌA', default=True)
    headcount_source = fields.Char('Nguồn biên chế (số quyết định giao biên chế)',
                                   help='Bắt buộc khi biên chế là số thật; ô "Nguồn" của từng dòng (nếu có) được ưu tiên.')
    state = fields.Selection([('upload', 'Chọn file'), ('preview', 'Xem trước'), ('done', 'Đã nhập')],
                             default='upload', required=True)
    line_ids = fields.One2many('edu.hr.quota.import.line', 'wizard_id', 'Chi tiết')
    count_create = fields.Integer(compute='_compute_counts')
    count_update = fields.Integer(compute='_compute_counts')
    count_archive = fields.Integer(compute='_compute_counts')
    count_nochange = fields.Integer(compute='_compute_counts')
    count_error = fields.Integer(compute='_compute_counts')

    def _compute_display_name(self):
        for rec in self:
            rec.display_name = _('Nhập tỷ lệ bậc và biên chế (Excel)')

    @api.depends('line_ids.action')
    def _compute_counts(self):
        for wiz in self:
            actions = wiz.line_ids.mapped('action')
            for name in ('create', 'update', 'archive', 'nochange', 'error'):
                wiz['count_' + name] = actions.count(name)

    def _check_manager(self):
        if not self.env.user.has_group(EDU_HR_MANAGER):
            raise AccessError(_('Chỉ người phụ trách nhân sự được nhập tỷ lệ bậc và biên chế.'))

    # ------------------------------------------------------------------
    # Đọc file
    # ------------------------------------------------------------------
    @staticmethod
    def _cell_value(cell):
        """(giá trị, là ô định dạng phần trăm). Ô rỗng ở chế độ chỉ đọc có thể không có thuộc tính `number_format`."""
        value = getattr(cell, 'value', None)
        if isinstance(value, str):
            value = value.strip()
        return value, '%' in (getattr(cell, 'number_format', '') or '')

    def _read_workbook(self):
        self.ensure_one()
        if not self.file:
            raise UserError(_('Hãy chọn file Excel (.xlsx) trước.'))
        data = base64.b64decode(self.file)
        if len(data) > MAX_FILE_BYTES:
            raise UserError(_('File quá lớn (tối đa 5 MB).'))
        try:
            import openpyxl
            workbook = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        except Exception as exc:  # noqa: BLE001 - mọi lỗi đọc file đều báo thân thiện
            raise UserError(_('Không đọc được file Excel (.xlsx): %s', exc))
        sheets = {norm_text(sheet.title): sheet for sheet in workbook.worksheets}
        if QUOTA_SHEET not in sheets and HEADCOUNT_SHEET not in sheets:
            workbook.close()
            raise UserError(_('File phải có sheet "Tỷ lệ bậc" và/hoặc "Biên chế". Hãy dùng file mẫu của hệ thống.'))
        result = {}
        for key in (QUOTA_SHEET, HEADCOUNT_SHEET):
            if key in sheets:
                rows = []
                for row_no, row in enumerate(sheets[key].iter_rows(), start=1):
                    rows.append((row_no, [self._cell_value(cell) for cell in row]))
                    if row_no > MAX_ROWS:
                        workbook.close()
                        raise UserError(_('Sheet "%(sheet)s" quá %(max)s dòng.', sheet=sheets[key].title, max=MAX_ROWS))
                result[key] = rows
        workbook.close()
        return result

    @staticmethod
    def _header(rows, known):
        """(chỉ số dòng tiêu đề, {cột: tên chuẩn hóa}): dòng đầu khớp ít nhất 2 tiêu đề đã biết."""
        for index, (row_no, cells) in enumerate(rows):
            names = {pos: norm_text(value) for pos, (value, _pct) in enumerate(cells) if value not in (None, '')}
            if sum(1 for name in names.values() if name in known or re.match(r'^20\d\d\b', name)) >= 2:
                return index, names
        return None, {}

    @staticmethod
    def _percent(value, is_percent_cell):
        """Tỷ lệ % từ ô: số (ô định dạng % thì nhân 100), chuỗi "5%" / "2,9%"; None nếu "-" hoặc trống. Sai thì ném ValueError."""
        if value is None or (isinstance(value, str) and value.strip() in EMPTY_MARKS):
            return None
        if isinstance(value, bool):
            raise ValueError(_('Giá trị "%s" không phải tỷ lệ.', value))
        if isinstance(value, (int, float)):
            number = float(value) * 100 if is_percent_cell else float(value)
            if not is_percent_cell and 0 < number < 1:
                raise ValueError(_('Tỷ lệ "%s" nhỏ hơn 1%%: có thể bạn ghi 0,05 thay cho 5%% (hãy ghi 5 hoặc 5%%).', value))
        else:
            text = str(value).strip().rstrip('%').strip().replace(',', '.')
            try:
                number = float(text)
            except ValueError:
                raise ValueError(_('Giá trị "%s" không phải tỷ lệ.', value))
        rounded = round(number, 1)
        if abs(number - rounded) > 1e-6:
            raise ValueError(_('Tỷ lệ "%s" có quá một chữ số thập phân.', value))
        if not 0 <= rounded <= 100:
            raise ValueError(_('Tỷ lệ %s%% ngoài khoảng 0 đến 100%%.', rounded))
        return rounded

    @staticmethod
    def _whole(value, what):
        if isinstance(value, bool) or value in (None, ''):
            raise ValueError(_('%s để trống.', what))
        if isinstance(value, (int, float)):
            if float(value) != int(value):
                raise ValueError(_('%(what)s "%(value)s" phải là số nguyên.', what=what, value=value))
            return int(value)
        match = re.fullmatch(r'(?:bac\s*)?(\d+)', norm_text(value))
        if not match:
            raise ValueError(_('%(what)s "%(value)s" không hợp lệ.', what=what, value=value))
        return int(match.group(1))

    # ------------------------------------------------------------------
    # Lập kế hoạch (dùng cho cả xem trước lẫn lưu; không ghi gì)
    # ------------------------------------------------------------------
    def _build_plan(self):
        self.ensure_one()
        version = (self.version or '').strip()
        if not version or len(version) > 100:
            raise UserError(_('Phiên bản tỷ lệ là bắt buộc (tối đa 100 ký tự).'))
        sheets = self._read_workbook()
        plan = {'lines': [], 'rates': {}, 'rows': {}, 'heads': {}, 'version': version}
        vtvls = {rec.code: rec for rec in self.env['edu.hr.vtvl'].sudo().search([])}
        if QUOTA_SHEET in sheets:
            self._plan_quotas(plan, sheets[QUOTA_SHEET], vtvls)
        if HEADCOUNT_SHEET in sheets:
            self._plan_headcounts(plan, sheets[HEADCOUNT_SHEET], vtvls)
        self._plan_database(plan, vtvls)
        return plan

    @staticmethod
    def _line(plan, sheet, row_no, key, action, diff='', message=''):
        plan['lines'].append({'sheet': sheet, 'row_no': row_no, 'key': key, 'action': action, 'diff': diff, 'message': message})

    def _plan_quotas(self, plan, rows, vtvls):
        sheet = _('Tỷ lệ bậc')
        index, names = self._header(rows, CODE_HEADERS | GRADE_HEADERS)
        if index is None:
            self._line(plan, sheet, 0, '', 'error', message=_('Không tìm thấy dòng tiêu đề (Mã VTVL, Bậc, 2026 ... 2031).'))
            return
        code_col = next((p for p, n in names.items() if n in CODE_HEADERS), None)
        grade_col = next((p for p, n in names.items() if n in GRADE_HEADERS), None)
        years = {}
        for pos, name in names.items():
            match = re.match(r'^(20\d\d)\b', name)
            if match:
                year = int(match.group(1))
                if not FIRST_YEAR <= year <= LAST_YEAR:
                    self._line(plan, sheet, rows[index][0], str(year), 'error',
                               message=_('Cột năm %(year)s ngoài lộ trình %(first)s-%(last)s.', year=year, first=FIRST_YEAR, last=LAST_YEAR))
                elif year in years.values():
                    self._line(plan, sheet, rows[index][0], str(year), 'error', message=_('Cột năm %s xuất hiện hai lần.', year))
                else:
                    years[pos] = year
        if code_col is None or grade_col is None or not years:
            self._line(plan, sheet, rows[index][0], '', 'error', message=_('Thiếu cột Mã VTVL, Bậc hoặc cột năm.'))
            return
        seen = {}
        for row_no, cells in rows[index + 1:]:
            if all(value in (None, '') for value, _pct in cells):
                continue
            code = (str(cells[code_col][0] or '').strip().upper()) if code_col < len(cells) else ''
            vtvl = vtvls.get(code)
            if not vtvl:
                self._line(plan, sheet, row_no, code, 'error', message=_('Mã VTVL "%s" không có trong danh mục.', code))
                continue
            if vtvl.vtvl_group == 'QL' or len(vtvl.grade_ids) < 2:
                self._line(plan, sheet, row_no, code, 'error',
                           message=_('VTVL %s không có bảng tỷ lệ bậc (quản lý, một bậc hoặc không áp dụng bậc).', code))
                continue
            try:
                level = self._whole(cells[grade_col][0] if grade_col < len(cells) else None, _('Bậc'))
            except ValueError as exc:
                self._line(plan, sheet, row_no, code, 'error', message=str(exc))
                continue
            key = '%s · bậc %s' % (code, level)
            if level not in vtvl.grade_ids.mapped('level'):
                self._line(plan, sheet, row_no, key, 'error', message=_('Bậc %(level)s không thuộc các bậc của VTVL %(code)s.', level=level, code=code))
                continue
            if (code, level) in seen:
                self._line(plan, sheet, row_no, key, 'error', message=_('Trùng với dòng %s của file.', seen[(code, level)]))
                continue
            seen[(code, level)] = row_no
            for pos, year in years.items():
                value, pct = cells[pos] if pos < len(cells) else (None, False)
                try:
                    rate = self._percent(value, pct)
                except ValueError as exc:
                    self._line(plan, sheet, row_no, '%s · %s' % (key, year), 'error', message=str(exc))
                    continue
                if rate is not None:
                    plan['rates'].setdefault((code, year), {})[level] = rate
                    plan['rows'][(code, level, year)] = row_no
        for (code, year), rates in sorted(plan['rates'].items()):
            first_row = min(plan['rows'][(code, level, year)] for level in rates)
            for issue in group_problems(code, year, rates, vtvls[code].grade_ids.mapped('level')):
                self._line(plan, sheet, first_row, '%s · %s' % (code, year), 'error', message=issue)

    def _plan_headcounts(self, plan, rows, vtvls):
        sheet = _('Biên chế')
        index, names = self._header(rows, CODE_HEADERS | HEADCOUNT_HEADERS)
        if index is None:
            self._line(plan, sheet, 0, '', 'error', message=_('Không tìm thấy dòng tiêu đề (Mã VTVL, Năm, Biên chế).'))
            return
        col = {kind: next((p for p, n in names.items() if n in known), None)
               for kind, known in (('code', CODE_HEADERS), ('year', YEAR_HEADERS), ('head', HEADCOUNT_HEADERS), ('source', SOURCE_HEADERS))}
        if None in (col['code'], col['year'], col['head']):
            self._line(plan, sheet, rows[index][0], '', 'error', message=_('Thiếu cột Mã VTVL, Năm hoặc Biên chế.'))
            return

        def cell(cells, kind):
            pos = col[kind]
            return cells[pos][0] if pos is not None and pos < len(cells) else None

        for row_no, cells in rows[index + 1:]:
            if all(value in (None, '') for value, _pct in cells):
                continue
            code = str(cell(cells, 'code') or '').strip().upper()
            vtvl = vtvls.get(code)
            if not vtvl:
                self._line(plan, sheet, row_no, code, 'error', message=_('Mã VTVL "%s" không có trong danh mục.', code))
                continue
            if vtvl.vtvl_group == 'QL' or len(vtvl.grade_ids) < 2:
                self._line(plan, sheet, row_no, code, 'error', message=_('VTVL %s không có bảng tỷ lệ bậc nên không có biên chế để tính chỉ tiêu.', code))
                continue
            try:
                year = self._whole(cell(cells, 'year'), _('Năm'))
                headcount = self._whole(cell(cells, 'head'), _('Biên chế'))
            except ValueError as exc:
                self._line(plan, sheet, row_no, code, 'error', message=str(exc))
                continue
            key = '%s · %s' % (code, year)
            if not FIRST_YEAR < year <= LAST_YEAR:
                self._line(plan, sheet, row_no, key, 'error',
                           message=_('Biên chế chỉ áp dụng cho %(first)s-%(last)s (2026 là thực trạng).', first=FIRST_YEAR + 1, last=LAST_YEAR))
                continue
            if headcount < 0:
                self._line(plan, sheet, row_no, key, 'error', message=_('Biên chế không được âm.'))
                continue
            if (code, year) in plan['heads']:
                self._line(plan, sheet, row_no, key, 'error', message=_('Trùng với dòng %s của file.', plan['heads'][(code, year)]['row']))
                continue
            source = str(cell(cells, 'source') or '').strip()
            if self.headcount_illustrative:
                source = source or ILLUSTRATIVE_LABEL
            else:
                source = source or (self.headcount_source or '').strip()
                if not source:
                    self._line(plan, sheet, row_no, key, 'error',
                               message=_('Biên chế thật phải ghi nguồn (số quyết định giao biên chế): điền cột Nguồn hoặc ô "Nguồn biên chế".'))
                    continue
            plan['heads'][(code, year)] = {'row': row_no, 'vtvl': vtvl, 'headcount': headcount, 'source': source}

    def _plan_database(self, plan, vtvls):
        """So với cơ sở dữ liệu để biết Tạo mới / Cập nhật / Lưu trữ / Không đổi cho từng dòng; chỉ khi file không có lỗi cú pháp."""
        if any(line['action'] == 'error' for line in plan['lines']):
            return
        Quota = self.env['edu.hr.grade.quota'].sudo().with_context(active_test=False)
        grades = {rec.level: rec for rec in self.env['edu.hr.grade'].sudo().search([])}
        plan['quota_ops'], plan['head_ops'] = [], []
        by_group = {}
        for rec in Quota.search([('vtvl_id', 'in', [vtvls[code].id for code, _y in plan['rates']] or [0])]):
            by_group.setdefault((rec.vtvl_id.code, rec.year), []).append(rec)
        for (code, year), rates in sorted(plan['rates'].items()):
            vtvl, existing = vtvls[code], by_group.get((code, year), [])
            same = {rec.grade_id.level: rec for rec in existing if rec.version == plan['version']}
            for level, rate in sorted(rates.items(), reverse=True):
                key, row = '%s · bậc %s · %s' % (code, level, year), plan['rows'][(code, level, year)]
                rec = same.get(level)
                if rec is None:
                    plan['quota_ops'].append(('create', None, {'vtvl_id': vtvl.id, 'grade_id': grades[level].id, 'year': year, 'rate': rate,
                                                               'kind': 'actual' if year == FIRST_YEAR else 'plan', 'version': plan['version']}))
                    self._line(plan, _('Tỷ lệ bậc'), row, key, 'create', '→ %s%%' % rate)
                elif rec.rate != rate or not rec.active:
                    plan['quota_ops'].append(('update', rec, {'rate': rate, 'active': True}))
                    self._line(plan, _('Tỷ lệ bậc'), row, key, 'update', '%s%% → %s%%' % (rec.rate, rate))
                else:
                    self._line(plan, _('Tỷ lệ bậc'), row, key, 'nochange', '%s%%' % rate)
            for rec in existing:
                level = rec.grade_id.level
                superseded = rec.active and (rec.version != plan['version'] or level not in rates)
                if superseded:
                    plan['quota_ops'].append(('archive', rec, {'active': False}))
                    why = _('phiên bản "%s" được thay bằng "%s"', rec.version, plan['version']) if rec.version != plan['version'] \
                        else _('không còn trong file')
                    self._line(plan, _('Tỷ lệ bậc'), 0, '%s · bậc %s · %s' % (code, level, year), 'archive', '%s%% → lưu trữ' % rec.rate, why)
        Head = self.env['edu.hr.vtvl.headcount'].sudo()
        current = {(rec.vtvl_id.code, rec.year): rec for rec in Head.search([])}
        for (code, year), item in sorted(plan['heads'].items()):
            rec, key = current.get((code, year)), '%s · %s' % (code, year)
            vals = {'vtvl_id': item['vtvl'].id, 'year': year, 'headcount': item['headcount'], 'source_label': item['source'],
                    'illustrative': bool(self.headcount_illustrative)}
            if rec is None:
                plan['head_ops'].append(('create', None, vals))
                self._line(plan, _('Biên chế'), item['row'], key, 'create', '→ %s' % item['headcount'])
            elif (rec.headcount, rec.source_label, rec.illustrative) != (item['headcount'], item['source'], bool(self.headcount_illustrative)):
                plan['head_ops'].append(('update', rec, vals))
                self._line(plan, _('Biên chế'), item['row'], key, 'update', '%s → %s' % (rec.headcount, item['headcount']),
                           _('Nguồn: %s', item['source']))
            else:
                self._line(plan, _('Biên chế'), item['row'], key, 'nochange', '%s' % item['headcount'])

    # ------------------------------------------------------------------
    # Các nút
    # ------------------------------------------------------------------
    def _write_lines(self, plan):
        self.line_ids.unlink()
        self.env['edu.hr.quota.import.line'].create([dict(line, wizard_id=self.id) for line in plan['lines']])

    def action_preview(self):
        self._check_manager()
        self.ensure_one()
        plan = self._build_plan()
        self._write_lines(plan)
        self.state = 'preview'
        return self._reopen()

    def action_confirm(self):
        """Lưu toàn bộ hoặc không lưu gì: chỉ khi file không có lỗi. Dựng lại kế hoạch từ file (không tin bản xem trước)."""
        self._check_manager()
        self.ensure_one()
        if self.state != 'preview':
            raise UserError(_('Hãy xem trước trước khi xác nhận.'))
        plan = self._build_plan()
        if any(line['action'] == 'error' for line in plan['lines']):
            self._write_lines(plan)
            raise UserError(_('File còn lỗi: không lưu gì. Sửa file rồi xem trước lại.'))
        for model, operations in ((self.env['edu.hr.grade.quota'], plan['quota_ops']), (self.env['edu.hr.vtvl.headcount'], plan['head_ops'])):
            for action, rec, vals in operations:
                if action == 'create':
                    model.create(vals)
                else:
                    rec.with_user(self.env.user).write(vals)
        counts = {name: sum(1 for line in plan['lines'] if line['action'] == name) for name in ('create', 'update', 'archive', 'nochange')}
        detail = '\n'.join('%s | dòng %s | %s | %s: %s%s' % (line['sheet'], line['row_no'] or '-', line['key'], dict(ACTIONS)[line['action']],
                                                             line['diff'], (' (%s)' % line['message']) if line['message'] else '')
                           for line in plan['lines'] if line['action'] != 'nochange')
        self.env['edu.hr.quota.import.history'].sudo().create({
            'version': plan['version'], 'filename': self.filename or '', 'user_id': self.env.user.id,
            'summary': _('%(c)s tạo, %(u)s sửa, %(a)s lưu trữ, %(n)s không đổi', c=counts['create'], u=counts['update'],
                         a=counts['archive'], n=counts['nochange']),
            'detail': detail})
        self._write_lines(plan)
        self.state = 'done'
        return self._reopen()

    def action_reset(self):
        self._check_manager()
        self.ensure_one()
        self.line_ids.unlink()
        self.state = 'upload'
        return self._reopen()

    def action_download_template(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_url', 'url': TEMPLATE_URL, 'target': 'self'}

    def _reopen(self):
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'current'}
