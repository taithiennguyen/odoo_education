"""Đợt H3: nhập Excel nhân sự với tiếng Việt thật (Unicode NFC/NFD), dòng lỗi lẫn dòng đúng, nhập lại, xuất dữ liệu.

Excel do macOS/một số phần mềm gõ tiếng Việt ghi dấu ở dạng tổ hợp (NFD: chữ + dấu rời). Nếu lưu nguyên, cùng một tên
có hai dạng mã hóa khác nhau: nhập lại bị coi là "Cập nhật", tìm kiếm theo tên gõ trong trình duyệt (NFC) không thấy."""
import base64
import logging
import unicodedata

import freezegun.api as freezegun_api

from odoo.tests import tagged

from .common import STAFF_HEADERS, EduHrCase

NAME = 'Nguyễn Thị Hương Ơ'
PLACE = 'Thừa Thiên Huế'
NATIVE = 'Bà Rịa – Vũng Tàu'
DEGREE = 'Cử nhân Đặc biệt'
EXTRA = ['Nơi sinh', 'Quê quán', 'Học vị']


def form(text, kind):
    return unicodedata.normalize(kind, text)


@tagged('post_install', '-at_install', 'edu_hr')
class TestImportH3(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.run_import(cls, 'unit', cls.sample('du_lieu_don_vi_mau.xlsx'))

    def row(self, code, kind='NFC', name=NAME, email=None, unit='K_KT', gv=1, cv=0, place=PLACE, native=NATIVE,
            degree=DEGREE):
        base = [code, form(name, kind), email or '%s@t.vn' % code.lower(), unit, unit if unit else '', '', gv, cv]
        return base + [form(place, kind), form(native, kind), form(degree, kind)]

    def staff(self, rows, confirm=True):
        return self.run_import('staff', self.xlsx(STAFF_HEADERS + EXTRA, rows), confirm=confirm)

    # ---------------------------------------------------------------- dạng Unicode
    def test_the_two_unicode_forms_really_differ(self):
        self.assertNotEqual(form(NAME, 'NFC'), form(NAME, 'NFD'))
        self.assertGreater(len(form(NAME, 'NFD')), len(form(NAME, 'NFC')))      # dạng NFD có dấu rời thật

    def test_decomposed_cells_are_stored_in_composed_form(self):
        self.staff([self.row('H3-1', 'NFD')])
        emp = self.employee('H3-1')
        for value, expected in ((emp.name, NAME), (emp.place_of_birth, PLACE), (emp.native_place, NATIVE),
                                (emp.degree_id.name, DEGREE)):
            self.assertEqual(value, form(expected, 'NFC'))
            self.assertEqual(value, unicodedata.normalize('NFC', value))

    def test_reimport_in_the_other_form_is_unchanged(self):
        self.staff([self.row('H3-2', 'NFC')])
        for kind in ('NFD', 'NFC'):
            with self.subTest(kind=kind):
                wiz = self.staff([self.row('H3-2', kind)], confirm=False)
                self.assertEqual(wiz.line_ids.action, 'nochange', wiz.line_ids.diff)

    def test_catalog_is_not_duplicated_by_the_other_unicode_form(self):
        self.staff([self.row('H3-3', 'NFD'), self.row('H3-4', 'NFC', email='h3-4@t.vn')])
        degrees = self.env['edu.hr.degree'].search([('name', 'ilike', 'Đặc biệt')]).filtered(
            lambda d: unicodedata.normalize('NFC', d.name) == form(DEGREE, 'NFC'))
        self.assertEqual(len(degrees), 1)
        self.assertEqual(degrees.name, form(DEGREE, 'NFC'))
        self.assertEqual(self.employee('H3-3').degree_id, self.employee('H3-4').degree_id)

    def test_vietnamese_letters_survive_import_and_export(self):
        letters = 'Đặng Ngô Quỳnh Ưng Ơn Ẩn Ỹ ăâêôơư đ'
        self.staff([self.row('H3-5', 'NFD', name=letters)])
        emp = self.employee('H3-5')
        self.assertEqual(emp.name, form(letters, 'NFC'))
        self.allow_export(self.manager)
        exported = emp.with_user(self.manager).export_data(['staff_code', 'name'])['datas']
        self.assertEqual(exported, [['H3-5', form(letters, 'NFC')]])

    def test_search_by_name_typed_in_composed_form_finds_decomposed_import(self):
        self.staff([self.row('H3-6', 'NFD')])
        found = self.env['hr.employee'].with_user(self.manager).search([('name', 'ilike', form('Thị Hương', 'NFC'))])
        self.assertIn(self.employee('H3-6'), found)

    # ---------------------------------------------------------------- dòng lỗi lẫn dòng đúng
    def test_invalid_rows_do_not_block_valid_rows_and_rerun_changes_nothing(self):
        rows = [self.row('H3-B%03d' % i) for i in range(60)]
        bad = {7: dict(email='khong-hop-le'), 15: dict(unit='KHONGCO'), 22: dict(gv=0, cv=0),
               31: dict(email=rows[30][2]), 44: dict(code='H3-B000')}            # email trùng dòng khác, mã trùng dòng đầu
        for index, change in bad.items():
            row = self.row(change.pop('code', 'H3-B%03d' % index), **change)
            rows[index] = row
        wiz = self.staff(rows)
        actions = wiz.line_ids.mapped('action')
        # Lỗi: email sai (7), đơn vị lạ (15), thiếu loại (22), hai dòng trùng email (30, 31), hai dòng trùng mã (0, 44).
        self.assertEqual({line.row_no for line in wiz.line_ids if line.action == 'error'},
                         {index + 2 for index in (0, 7, 15, 22, 30, 31, 44)})
        self.assertEqual(actions.count('create'), 53)
        created = self.env['hr.employee'].search_count([('staff_code', '=like', 'H3-B%')])
        self.assertEqual(created, actions.count('create'))
        self.assertTrue(all(line.result == 'done' for line in wiz.line_ids if line.action == 'create'))
        before = self.env['hr.employee'].with_context(active_test=False).search_count([])
        again = self.staff(rows, confirm=False)
        self.assertEqual(again.line_ids.mapped('action').count('create'), 0)
        self.assertEqual(again.line_ids.mapped('action').count('nochange'), created)
        self.assertEqual(self.env['hr.employee'].with_context(active_test=False).search_count([]), before)

    # ---------------------------------------------------------------- xuất dữ liệu
    def allow_export(self, *users):
        """Quyền xuất dữ liệu của Odoo là một nhóm riêng (`base.group_allow_export`), không kèm theo nhóm nhân sự nào."""
        self.env.ref('base.group_allow_export').user_ids = [(4, user.id) for user in users]

    def test_export_needs_the_standard_export_group_even_for_the_hr_manager(self):
        self.staff([self.row('H3-7')])
        emp = self.employee('H3-7')
        self.assertDenied(lambda: emp.with_user(self.manager).export_data(['staff_code']), 'chưa có nhóm xuất dữ liệu')
        self.allow_export(self.manager)
        self.assertEqual(emp.with_user(self.manager).export_data(['staff_code'])['datas'], [['H3-7']])

    def test_export_group_does_not_open_hr_data_to_plain_users(self):
        self.staff([self.row('H3-8')])
        emp = self.employee('H3-8')
        self.allow_export(self.manager, self.plain)
        self.assertDenied(lambda: emp.with_user(self.plain).export_data(['staff_code']), 'có nhóm xuất nhưng không có quyền đọc')
        self.assertDenied(lambda: emp.with_user(self.plain).export_data(['identification_id', 'private_phone']), 'trường riêng')


_logger = logging.getLogger(__name__)
BIG_ROWS = 1000
PREVIEW_LIMIT = 30.0        # giây, ngưỡng do tôi đặt (chưa được duyệt riêng)
CONFIRM_LIMIT = 180.0       # giây cho 1.000 dòng; đo thực tế khoảng 35 giây (xem STATUS.md)


@tagged('post_install', '-at_install', '-standard', 'edu_hr_perf')
class TestImportLargeFileH3(EduHrCase):
    """Tệp 1.000 dòng tiếng Việt có dấu (chạy: `run_edu_hr_tests.ps1 -Tags edu_hr_perf`). 5.000 dòng: scripts\perf_edu_hr.ps1 -Step Import."""

    def test_large_file_preview_save_and_rerun(self):
        self.import_units()
        ho = ['Nguyễn', 'Trần', 'Lê', 'Phạm', 'Đặng', 'Vũ']
        ten = ['Thị Hương', 'Văn Đức', 'Quốc Việt', 'Thùy Linh', 'Ngọc Ánh', 'Hữu Phước']
        rows = [[ 'BG-%05d' % i, unicodedata.normalize('NFD', '%s %s %d' % (ho[i % 6], ten[(i // 6) % 6], i)),
                 'bg%05d@t.vn' % i, 'K_KT', 'K_KT', '', 1, 0] for i in range(BIG_ROWS)]
        data = self.xlsx(STAFF_HEADERS, rows)
        clock = freezegun_api.real_perf_counter

        def timed(func):
            started = clock()
            func()
            return clock() - started

        wiz = self.env['edu.hr.import.wizard'].with_user(self.manager).create({
            'import_type': 'staff', 'file': base64.b64encode(data), 'filename': 'big.xlsx'})
        preview = timed(wiz.action_preview)
        self.assertEqual(wiz.count_create, BIG_ROWS)
        confirm = timed(wiz.action_confirm)
        self.assertEqual(wiz.count_done, BIG_ROWS)
        again = self.env['edu.hr.import.wizard'].with_user(self.manager).create({
            'import_type': 'staff', 'file': base64.b64encode(data), 'filename': 'big.xlsx'})
        rerun = timed(again.action_preview)
        self.assertEqual(again.count_nochange, BIG_ROWS)
        self.assertEqual(self.env['hr.employee'].search_count([('staff_code', '=like', 'BG-%')]), BIG_ROWS)
        _logger.info('H3 – %d dòng: xem trước %.1fs, lưu %.1fs, nhập lại %.1fs', BIG_ROWS, preview, confirm, rerun)
        self.assertLess(preview, PREVIEW_LIMIT)
        self.assertLess(rerun, PREVIEW_LIMIT)
        self.assertLess(confirm, CONFIRM_LIMIT)
