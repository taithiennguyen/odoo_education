"""Mục 5 – Nhập tỷ lệ bậc và biên chế bằng Excel: kiểm chặt như CSV nền, bộ tỷ lệ có phiên bản, nạp lại không mất lịch sử.

Mỗi test dựng file .xlsx thật trong bộ nhớ, đi qua wizard (xem trước rồi xác nhận) và kiểm trạng thái thật trong cơ sở dữ liệu:
một lỗi bất kỳ thì KHÔNG lưu gì; phiên bản mới lưu trữ (không xóa) tỷ lệ cũ; báo cáo kiểm tra đọc đúng dữ liệu mới.
"""
import base64
import io

import openpyxl

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools import file_open

from .test_grade_quota import QuotaCase

V9 = 'Phụ lục II v9 (dự thảo)'
V10 = 'Phụ lục II v10 (thử)'
QUOTA_HEADER = ['Mã VTVL', 'Bậc', '2026', '2027', '2028', '2029', '2030', '2031']


def workbook_bytes(quota_rows=None, head_rows=None, quota_header=None, head_header=None, formats=None):
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = 'Tỷ lệ bậc'
    if quota_rows is not None:
        sheet.append(quota_header or QUOTA_HEADER)
        for row in quota_rows:
            sheet.append(row)
        for address, fmt in (formats or {}).items():
            sheet[address].number_format = fmt
    else:
        book.remove(sheet)
    if head_rows is not None:
        heads = book.create_sheet('Biên chế')
        heads.append(head_header or ['Mã VTVL', 'Năm', 'Biên chế', 'Nguồn'])
        for row in head_rows:
            heads.append(row)
    stream = io.BytesIO()
    book.save(stream)
    return stream.getvalue()


class ImportCase(QuotaCase):

    def wizard(self, data, user=None, **values):
        vals = {'file': base64.b64encode(data), 'filename': 'thu.xlsx'}
        vals.update(values)
        return self.env['edu.hr.quota.import.wizard'].with_user(user or self.manager).create(vals)

    def preview(self, data, **values):
        wizard = self.wizard(data, **values)
        wizard.action_preview()
        return wizard

    def run_import(self, data, **values):
        wizard = self.preview(data, **values)
        self.assertEqual(wizard.count_error, 0, wizard.line_ids.mapped('message'))
        wizard.action_confirm()
        return wizard

    def snapshot(self):
        Quota = self.Quota.sudo().with_context(active_test=False)
        return (sorted(Quota.search([]).mapped(lambda r: (r.id, r.rate, r.active, r.version))),
                sorted(self.Head.sudo().search([]).mapped(lambda r: (r.id, r.headcount, r.source_label, r.illustrative))),
                self.env['edu.hr.quota.import.history'].sudo().search_count([]))

    def db_rates(self, vtvl, year, version=None, active=True):
        domain = [('vtvl_id', '=', vtvl.id), ('year', '=', year)]
        if version:
            domain.append(('version', '=', version))
        recs = self.Quota.sudo().with_context(active_test=False).search(domain).filtered(lambda r: r.active == active)
        return {rec.grade_id.level: rec.rate for rec in recs}


@tagged('post_install', '-at_install', 'edu_hr')
class TestQuotaImportFile(ImportCase):

    def test_the_shipped_template_matches_the_loaded_data_exactly(self):
        with file_open('edu_hr/static/xls/mau_ty_le_bac.xlsx', 'rb') as handle:
            data = handle.read()
        before = self.snapshot()
        wizard = self.preview(data)
        actions = wizard.line_ids.mapped('action')
        self.assertEqual((actions.count('error'), actions.count('create'), actions.count('update'), actions.count('archive')), (0, 0, 0, 0))
        self.assertEqual(actions.count('nochange'), 328 + 125)
        self.assertEqual(self.snapshot(), before)                                       # xem trước không ghi gì
        wizard.action_confirm()
        self.assertEqual(wizard.state, 'done')
        after = self.snapshot()
        self.assertEqual(after[:2], before[:2])                                         # nạp lại cùng bản: dữ liệu y nguyên
        self.assertEqual(after[2], before[2] + 1)                                       # nhưng có một dòng lịch sử

    def test_a_percent_formatted_cell_and_text_rates_are_read_as_percent(self):
        group = self.group_rates(self.ht49, 2028)
        rows = self.rows_of(self.ht49, {2028: self.shift(group)})
        data = workbook_bytes(rows, formats={})
        # ô định dạng % của Excel lưu 0.05 cho "5%": nhân 100; chữ "5%" và "2,9%" cũng được đọc
        book = openpyxl.load_workbook(io.BytesIO(data))
        sheet = book.active
        column = QUOTA_HEADER.index('2028') + 1
        first = sheet.cell(row=2, column=column)
        value = first.value
        first.value = value / 100.0
        first.number_format = '0%'
        sheet.cell(row=3, column=column).value = '%s%%' % str(sheet.cell(row=3, column=column).value).replace('.', ',')
        stream = io.BytesIO()
        book.save(stream)
        wizard = self.preview(stream.getvalue(), version=V10)
        self.assertEqual(wizard.count_error, 0, wizard.line_ids.mapped('message'))
        wizard.action_confirm()
        self.assertEqual(self.db_rates(self.ht49, 2028, V10), self.shift(group))

    # ---- tiện ích dựng dữ liệu hợp lệ từ chính cơ sở dữ liệu ----
    def group_rates(self, vtvl, year):
        return self.db_rates(vtvl, year, V9)

    def shift(self, rates):
        """Chuyển 5% từ bậc cao nhất có thể sang bậc thấp nhất (vẫn tổng 100%, vẫn trong trần khoản 4 với HT49)."""
        out = dict(rates)
        levels = sorted(out)
        out[levels[0]] += 5
        out[levels[-1]] -= 5
        return out

    def rows_of(self, vtvl, changes=None):
        """Các dòng sheet Tỷ lệ bậc của một VTVL: dữ liệu hiện có, năm nào có trong `changes` thì thay bằng giá trị mới."""
        changes = changes or {}
        levels = sorted(vtvl.grade_ids.mapped('level'), reverse=True)
        rows = []
        for level in levels:
            row = [vtvl.code, level]
            for year in (2026, 2027, 2028, 2029, 2030, 2031):
                rates = changes.get(year) or self.db_rates(vtvl, year, V9)
                row.append(rates.get(level, '-'))
            rows.append(row)
        return rows


@tagged('post_install', '-at_install', 'edu_hr')
class TestQuotaImportVersioning(ImportCase):

    def test_a_new_version_archives_the_old_rows_of_the_same_vtvl_and_year_and_keeps_the_rest(self):
        old = self.db_rates(self.ht49, 2028, V9)
        other = self.db_rates(self.ht50, 2028, V9)
        new = dict(old)
        levels = sorted(new)
        new[levels[0]] += 5
        new[levels[-1]] -= 5
        rows = []
        for level in sorted(self.ht49.grade_ids.mapped('level'), reverse=True):
            rows.append(['HT49', level, '-', '-', new.get(level, '-'), '-', '-', '-'])
        self.run_import(workbook_bytes(rows), version=V10)
        self.assertEqual(self.db_rates(self.ht49, 2028, V10), new)                      # bản mới đang dùng
        self.assertEqual(self.db_rates(self.ht49, 2028, V9, active=False), old)         # bản cũ còn đó, đã lưu trữ
        self.assertEqual(self.db_rates(self.ht49, 2028, V9, active=True), {})
        self.assertEqual(self.db_rates(self.ht50, 2028, V9), other)                     # VTVL khác không bị đụng
        self.assertEqual(self.db_rates(self.ht49, 2029, V9), self.db_rates(self.ht49, 2029, V9, active=True))  # năm khác giữ nguyên
        self.assertTrue(self.db_rates(self.ht49, 2029, V9))
        history = self.env['edu.hr.quota.import.history'].sudo().search([], limit=1)
        self.assertEqual((history.version, history.user_id, history.filename), (V10, self.manager, 'thu.xlsx'))
        self.assertIn('HT49', history.detail)
        self.assertIn('lưu trữ', history.detail)

    def test_the_report_reads_only_the_active_version_after_an_import(self):
        old = self.db_rates(self.ht49, 2028, V9)
        new = dict(old)
        levels = sorted(new)
        new[levels[0]] += 5
        new[levels[-1]] -= 5
        rows = [['HT49', level, '-', '-', new.get(level, '-'), '-', '-', '-'] for level in sorted(self.ht49.grade_ids.mapped('level'), reverse=True)]
        self.run_import(workbook_bytes(rows), version=V10)
        lines = [line for line in self.Quota._edu_lines(2028) if line['vtvl_id'] == self.ht49.id and line['grade_id']]
        self.assertEqual(len(lines), len(new))                                           # không nhân đôi do bản lưu trữ
        self.assertEqual({self.env['edu.hr.grade'].browse(l['grade_id']).level: l['rate'] for l in lines}, new)

    def test_reimporting_the_same_version_edits_in_place_and_archives_rows_no_longer_in_the_file(self):
        before = self.Quota.sudo().search([('vtvl_id', '=', self.ht49.id), ('year', '=', 2028)])
        ids = {rec.grade_id.level: rec.id for rec in before}
        old = {rec.grade_id.level: rec.rate for rec in before}
        levels = sorted(old)
        new = dict(old)
        new[levels[0]] += 5
        new[levels[-1]] -= 5
        rows = [['HT49', level, '-', '-', new.get(level, '-'), '-', '-', '-'] for level in sorted(self.ht49.grade_ids.mapped('level'), reverse=True)]
        wizard = self.run_import(workbook_bytes(rows), version=V9)
        self.assertEqual(wizard.count_update, 2)
        for level, rec_id in ids.items():
            self.assertEqual(self.Quota.browse(rec_id).rate, new[level])                # cùng bản ghi, đổi tại chỗ
        # file thiếu một bậc (tổng vẫn 100%, trong trần): bậc đó được lưu trữ, không xóa
        middle = levels[1]
        smaller = {levels[0]: 95.0, levels[-1]: 5.0}
        self.assertEqual(sum(smaller.values()), 100)
        rows = [['HT49', level, '-', '-', smaller.get(level, '-'), '-', '-', '-'] for level in sorted(self.ht49.grade_ids.mapped('level'), reverse=True)]
        wizard = self.run_import(workbook_bytes(rows), version=V9)
        self.assertEqual(wizard.count_archive, 1)
        dropped = self.Quota.sudo().with_context(active_test=False).browse(ids[middle])
        self.assertTrue(dropped.exists())
        self.assertFalse(dropped.active)
        self.assertEqual(self.db_rates(self.ht49, 2028, V9), smaller)


@tagged('post_install', '-at_install', 'edu_hr')
class TestQuotaImportStrictness(ImportCase):

    def valid_rows(self):
        return [['HT49', level, '-', '-', rate, '-', '-', '-'] for level, rate in zip((3, 2, 1), (5, 90, 5))
                if level in self.ht49.grade_ids.mapped('level')]

    def expect_error(self, data, snippet, **values):
        before = self.snapshot()
        wizard = self.preview(data, **values)
        self.assertGreaterEqual(wizard.count_error, 1, 'phải có lỗi: %s' % snippet)
        messages = ' | '.join(wizard.line_ids.filtered(lambda l: l.action == 'error').mapped('message'))
        self.assertIn(snippet, messages)
        with self.assertRaises(UserError):
            wizard.action_confirm()
        self.assertEqual(self.snapshot(), before, 'một lỗi thì không lưu gì')

    def test_every_kind_of_bad_cell_is_rejected_and_nothing_is_saved(self):
        grades = sorted(self.ht49.grade_ids.mapped('level'), reverse=True)
        top, low = grades[0], grades[-1]
        cases = {
            'không có trong danh mục': workbook_bytes([['HT999', 3, '-', 100, '-', '-', '-', '-']]),
            'không có bảng tỷ lệ': workbook_bytes([['QL10', 1, '-', 100, '-', '-', '-', '-']]),
            'không thuộc các bậc': workbook_bytes([['HT49', 9, '-', 100, '-', '-', '-', '-']]),
            'khác 100%': workbook_bytes([['HT49', top, '-', 50, '-', '-', '-', '-'], ['HT49', low, '-', 45, '-', '-', '-', '-']]),
            'không là bội của 5%': workbook_bytes([['HT49', top, '-', 12, '-', '-', '-', '-'], ['HT49', low, '-', 88, '-', '-', '-', '-']]),
            'vượt giới hạn khoản 4': workbook_bytes([['CM76', 5, '-', 50, '-', '-', '-', '-'], ['CM76', 3, '-', 50, '-', '-', '-', '-']]),
            'Trùng với dòng': workbook_bytes([['HT49', top, '-', 100, '-', '-', '-', '-'], ['HT49', top, '-', 100, '-', '-', '-', '-']]),
            'ngoài lộ trình': workbook_bytes([['HT49', top, '-', 100, '-', '-', '-', '-']], quota_header=QUOTA_HEADER + ['2032']),
            'nhỏ hơn 1%': workbook_bytes([['HT49', top, '-', 0.05, '-', '-', '-', '-']]),
            'không phải tỷ lệ': workbook_bytes([['HT49', top, '-', 'nhiều', '-', '-', '-', '-']]),
            'ngoài khoảng 0 đến 100': workbook_bytes([['HT49', top, '-', 120, '-', '-', '-', '-']]),
            'quá một chữ số thập phân': workbook_bytes([['HT49', top, 33.33, '-', '-', '-', '-', '-']]),
            'Bậc': workbook_bytes([['HT49', None, '-', 100, '-', '-', '-', '-']]),
        }
        for snippet, data in cases.items():
            with self.subTest(snippet=snippet):
                self.expect_error(data, snippet, version=V10)

    def test_headcount_rules(self):
        cases = {
            'không có trong danh mục': ([['HT999', 2028, 10, '']], {}),
            'không có bảng tỷ lệ': ([['QL10', 2028, 1, '']], {}),
            'chỉ áp dụng cho': ([['HT49', 2026, 10, '']], {}),
            'không được âm': ([['HT49', 2028, -1, '']], {}),
            'phải là số nguyên': ([['HT49', 2028, 10.5, '']], {}),
            'Trùng với dòng': ([['HT49', 2028, 10, ''], ['HT49', 2028, 11, '']], {}),
            'phải ghi nguồn': ([['HT49', 2028, 10, '']], {'headcount_illustrative': False}),
        }
        for snippet, (rows, values) in cases.items():
            with self.subTest(snippet=snippet):
                self.expect_error(workbook_bytes(head_rows=rows), snippet, version=V10, **values)

    def test_one_error_among_valid_rows_saves_nothing(self):
        rows = self.valid_rows() + [['HT999', 3, '-', 100, '-', '-', '-', '-']]
        self.expect_error(workbook_bytes(rows, head_rows=[['HT49', 2028, 7, '']]), 'HT999', version=V10)

    def test_a_file_without_the_expected_sheets_or_with_junk_is_refused(self):
        book = openpyxl.Workbook()
        book.active.title = 'Linh tinh'
        stream = io.BytesIO()
        book.save(stream)
        for data in (stream.getvalue(), b'khong phai xlsx'):
            with self.assertRaises(UserError):
                self.preview(data)
        with self.assertRaises(UserError):
            self.wizard(workbook_bytes(self.valid_rows()), version='   ').action_preview()


@tagged('post_install', '-at_install', 'edu_hr')
class TestQuotaImportHeadcount(ImportCase):

    def test_headcount_changes_the_report_cap_and_keeps_the_label_rules(self):
        year = 2028
        before = self.Head.sudo().search([('vtvl_id', '=', self.ht49.id), ('year', '=', year)])
        self.assertTrue(before.illustrative)
        self.run_import(workbook_bytes(head_rows=[['HT49', year, 200, 'QĐ 123/QĐ-ĐHSPKT']]), headcount_illustrative=False)
        before.invalidate_recordset()
        self.assertEqual((before.headcount, before.illustrative, before.source_label), (200, False, 'QĐ 123/QĐ-ĐHSPKT'))
        top = max(self.ht49.grade_ids.mapped('level'))
        line = self.line(self.ht49, top, year)
        self.assertEqual((line['headcount'], line['cap']), (200, int(line['rate'] * 200 / 100)))

    def test_an_illustrative_import_keeps_the_illustrative_label(self):
        self.run_import(workbook_bytes(head_rows=[['HT49', 2029, 40, '']]))
        rec = self.Head.sudo().search([('vtvl_id', '=', self.ht49.id), ('year', '=', 2029)])
        self.assertEqual((rec.headcount, rec.illustrative), (40, True))
        self.assertIn('MINH HỌA', rec.source_label)

    def test_a_new_row_is_created_only_when_missing(self):
        self.Head.sudo().search([('vtvl_id', '=', self.ht49.id), ('year', '=', 2030)]).unlink()
        wizard = self.run_import(workbook_bytes(head_rows=[['HT49', 2030, 9, '']]))
        self.assertEqual((wizard.count_create, wizard.count_update), (1, 0))
        self.assertEqual(self.Head.sudo().search_count([('vtvl_id', '=', self.ht49.id), ('year', '=', 2030)]), 1)


@tagged('post_install', '-at_install', 'edu_hr')
class TestQuotaImportAccess(ImportCase):

    def test_only_the_hr_manager_group_may_use_the_wizard_and_the_history_is_read_only(self):
        data = workbook_bytes(head_rows=[['HT49', 2028, 7, '']])
        for user in (self.plain,):
            with self.subTest(user=user.login):
                with self.assertRaises(AccessError):
                    self.wizard(data, user=user)
        wizard = self.wizard(data)
        wizard.action_preview()
        wizard.action_confirm()
        history = self.env['edu.hr.quota.import.history'].with_user(self.manager).search([], limit=1)
        self.assertTrue(history)
        for action in (lambda: history.write({'summary': 'x'}), lambda: history.unlink(),
                       lambda: self.env['edu.hr.quota.import.history'].with_user(self.manager).create({'version': 'x'})):
            with self.assertRaises(AccessError), self.env.cr.savepoint():
                action()
        with self.assertRaises(AccessError):
            self.env['edu.hr.quota.import.history'].with_user(self.plain).search([])

    def test_confirm_requires_a_preview_first(self):
        wizard = self.wizard(workbook_bytes(head_rows=[['HT49', 2028, 7, '']]))
        with self.assertRaises(UserError):
            wizard.action_confirm()

    def test_the_views_and_menus_load_for_the_manager(self):
        for model in ('edu.hr.quota.import.wizard', 'edu.hr.quota.import.history'):
            with self.subTest(model=model):
                self.assertTrue(self.env[model].with_user(self.manager).get_view(view_type='form')['arch'])
        for xmlid in ('menu_edu_hr_cat_quota_import', 'menu_edu_hr_cat_quota_import_history'):
            self.assertTrue(self.env.ref('edu_hr.' + xmlid).exists(), xmlid)
        self.assertTrue(self.env.ref('edu_hr.action_quota_import').with_user(self.manager).exists())
