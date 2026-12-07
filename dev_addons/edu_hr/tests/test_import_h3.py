"""Đợt H3: nhập Excel nhân sự với tiếng Việt thật (Unicode NFC/NFD), dòng lỗi lẫn dòng đúng, nhập lại, xuất dữ liệu.

Excel do macOS/một số phần mềm gõ tiếng Việt ghi dấu ở dạng tổ hợp (NFD: chữ + dấu rời). Nếu lưu nguyên, cùng một tên
có hai dạng mã hóa khác nhau: nhập lại bị coi là "Cập nhật", tìm kiếm theo tên gõ trong trình duyệt (NFC) không thấy."""
import base64
import logging
import unicodedata
from unittest.mock import patch

import freezegun.api as freezegun_api

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from ..wizard import import_utils as U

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


BATCH_HEADERS = STAFF_HEADERS + ['Số tài khoản', 'Tên ngân hàng']
BAD_NAME = 'Lỗi Cố Ý'


@tagged('post_install', '-at_install', 'edu_hr')
class TestImportBatchH3(EduHrCase):
    """Nhập theo lô: nhanh hơn nhưng không mất lịch sử, nhật ký hay hành vi từng dòng."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.run_import(cls, 'unit', cls.sample('du_lieu_don_vi_mau.xlsx'))

    def rows(self, count, prefix='BT', blank_code_every=0, bank_every=0):
        rows = []
        for i in range(count):
            code = '' if blank_code_every and i % blank_code_every == 0 else '%s-%03d' % (prefix, i)
            bank = ['TK%06d' % i, 'Ngân hàng Á Châu'] if bank_every and i % bank_every == 0 else ['', '']
            rows.append([code, 'Nhân sự Lô %03d' % i, '%s%03d@t.vn' % (prefix.lower(), i), 'K_KT', 'K_KT', '', 1, 0] + bank)
        return rows

    def staff(self, rows, confirm=True):
        return self.run_import('staff', self.xlsx(BATCH_HEADERS, rows), confirm=confirm)

    def spy_audit(self):
        Emp = type(self.env['hr.employee'])
        original, calls = Emp._edu_audit_log, []

        def spy(rec, action, changes=None):
            calls.append(action)
            return original(rec, action, changes)
        return patch.object(Emp, '_edu_audit_log', spy), calls

    # ---------------------------------------------------------------- tạo theo lô
    def test_new_rows_are_created_in_chunks_not_one_by_one(self):
        patcher, calls = self.spy_audit()
        with patcher:
            wiz = self.staff(self.rows(120))
        self.assertEqual(wiz.line_ids.mapped('result').count('done'), 120)
        self.assertLessEqual(calls.count('create'), 5, 'mỗi lần gọi create xử lý cả một lô dòng')

    def test_a_chunk_loses_nothing_that_a_single_row_would_keep(self):
        rows = self.rows(120, blank_code_every=7, bank_every=10)
        wiz = self.staff(rows)
        self.assertEqual(wiz.line_ids.mapped('result').count('done'), 120)
        emps = self.env['hr.employee'].sudo().search([('work_email', '=like', 'bt%@t.vn')])
        self.assertEqual(len(emps), 120)
        audit = self.env['edu.hr.audit.log'].sudo().search([('employee_id', 'in', emps.ids), ('action', '=', 'create')])
        self.assertEqual(len(audit), 120, 'mỗi hồ sơ một dòng nhật ký tạo')
        self.assertEqual(set(audit.mapped('source')), {'import'})
        versions = self.env['hr.version'].sudo().search([('employee_id', 'in', emps.ids)])
        self.assertEqual(len(versions), 120)
        self.assertEqual(set(versions.mapped('department_id.unit_code')), {'K_KT'})
        self.assertTrue(all(emp.work_contact_id for emp in emps))
        self.assertEqual(set(emps.mapped('is_lecturer')), {True})
        banked = emps.filtered('bank_account_ids')
        self.assertEqual(len(banked), len(range(0, 120, 10)))
        self.assertEqual(banked.bank_account_ids.bank_id.mapped('name'), ['Ngân hàng Á Châu'])
        messages = self.env['mail.message'].sudo().search_count([
            ('model', '=', 'hr.employee'), ('res_id', 'in', emps.ids), ('tracking_value_ids', '!=', False)])
        self.assertEqual(messages, 0, 'nhập Excel vốn không ghi tin nhắn theo dõi; không được đổi')

    def test_generated_codes_are_unique_and_skip_codes_given_elsewhere_in_the_file(self):
        taken = int(self.env['hr.employee']._edu_next_staff_code()) + 1          # mã số kế tiếp sau mã sinh đầu tiên
        rows = self.rows(6, blank_code_every=1)
        rows[3][0] = '%04d' % taken                                              # dòng khác nêu rõ đúng mã đó
        wiz = self.staff(rows)
        self.assertEqual(wiz.line_ids.mapped('result').count('done'), 6, wiz.line_ids.mapped('message'))
        codes = self.env['hr.employee'].sudo().search([('work_email', '=like', 'bt%@t.vn')]).mapped('staff_code')
        self.assertEqual(len(codes), len(set(codes)))
        self.assertEqual(len([c for c in codes if c == '%04d' % taken]), 1)

    # ---------------------------------------------------------------- lỗi giữa lô
    def test_one_failing_row_in_a_chunk_is_reported_and_the_rest_are_saved(self):
        rows = self.rows(40, bank_every=4)
        rows[17][1] = BAD_NAME
        Emp = type(self.env['hr.employee'])
        original = Emp._edu_clean_vals

        def clean(rec, vals):
            if vals.get('name') == BAD_NAME:
                raise ValidationError('Lỗi cố ý của test')
            return original(rec, vals)
        with patch.object(Emp, '_edu_clean_vals', clean):
            wiz = self.staff(rows)
        by_row = {line.row_no: line for line in wiz.line_ids}
        self.assertEqual(by_row[19].result, 'failed')                            # dòng dữ liệu thứ 18 = dòng Excel 19
        self.assertIn('Lỗi cố ý của test', by_row[19].message)
        self.assertEqual([r for r, line in by_row.items() if line.result == 'done'],
                         [r for r in range(2, 42) if r != 19])
        self.assertFalse(self.env['hr.employee'].sudo().search([('name', '=', BAD_NAME)]))
        self.assertFalse(self.env['res.partner'].sudo().search([('name', '=', BAD_NAME)]), 'không để lại liên hệ mồ côi')
        self.assertEqual(self.env['hr.employee'].sudo().search_count([('work_email', '=like', 'bt%@t.vn')]), 39)

    # ---------------------------------------------------------------- số dòng tối đa mỗi tệp
    def test_a_file_over_the_row_limit_is_refused_with_a_clear_message(self):
        with patch.object(U, 'MAX_STAFF_ROWS', 20):
            self.staff(self.rows(20), confirm=False)                              # đúng giới hạn: được
            with self.assertRaises(UserError) as caught:
                self.staff(self.rows(21, prefix='XX'), confirm=False)
        message = str(caught.exception)
        for part in ('21', '20', 'chia'):
            self.assertIn(part, message)
        self.assertFalse(self.env['hr.employee'].sudo().search_count([('work_email', '=like', 'xx%@t.vn')]))


_logger = logging.getLogger(__name__)
PREVIEW_LIMIT = 30.0        # giây
REAL_TIME_LIMIT = 120       # `limit_time_real` trong cấu hình thật; quá mức này dịch vụ (chế độ không worker) khởi động lại
CONFIRM_LIMIT = 0.75 * REAL_TIME_LIMIT      # ở đúng cỡ giới hạn dòng, lưu phải xong trong 3/4 thời gian cho phép


@tagged('post_install', '-at_install', '-standard', 'edu_hr_perf')
class TestImportLargeFileH3(EduHrCase):
    """Tệp lớn tiếng Việt có dấu (chạy: `run_edu_hr_tests.ps1 -Tags edu_hr_perf`). 5.000 dòng: scripts/perf_edu_hr.ps1 -Step Import."""

    def run_big(self, count, confirm_limit, user=None):
        self.import_units()
        ho = ['Nguyễn', 'Trần', 'Lê', 'Phạm', 'Đặng', 'Vũ']
        ten = ['Thị Hương', 'Văn Đức', 'Quốc Việt', 'Thùy Linh', 'Ngọc Ánh', 'Hữu Phước']
        rows = [['BG-%05d' % i, unicodedata.normalize('NFD', '%s %s %d' % (ho[i % 6], ten[(i // 6) % 6], i)),
                 'bg%05d@t.vn' % i, 'K_KT', 'K_KT', '', 1, 0] for i in range(count)]
        data = base64.b64encode(self.xlsx(STAFF_HEADERS, rows))
        clock = freezegun_api.real_perf_counter

        def new_wizard():
            return self.env['edu.hr.import.wizard'].with_user(user or self.manager).create({
                'import_type': 'staff', 'file': data, 'filename': 'big.xlsx'})

        def timed(func):
            started = clock()
            func()
            return clock() - started
        wiz = new_wizard()
        preview = timed(wiz.action_preview)
        self.assertEqual(wiz.count_create, count)
        confirm = timed(wiz.action_confirm)
        self.assertEqual(wiz.count_done, count)
        again = new_wizard()
        rerun = timed(again.action_preview)
        self.assertEqual(again.count_nochange, count)
        self.assertEqual(self.env['hr.employee'].search_count([('staff_code', '=like', 'BG-%')]), count)
        _logger.info('H3 – %d dòng: xem trước %.1fs, lưu %.1fs, nhập lại %.1fs', count, preview, confirm, rerun)
        self.assertLess(preview, PREVIEW_LIMIT)
        self.assertLess(rerun, PREVIEW_LIMIT)
        self.assertLess(confirm, confirm_limit)

    def test_1000_rows(self):
        self.run_big(1000, CONFIRM_LIMIT)

    def test_a_file_at_the_row_limit_saves_well_inside_the_server_time_limit(self):
        self.run_big(U.MAX_STAFF_ROWS, CONFIRM_LIMIT)

    def test_the_administrator_at_the_row_limit_saves_inside_the_server_time_limit(self):
        """Odoo sinh sẵn ảnh đại diện (10 tệp/hồ sơ) khi người có quyền ghi `ir.ui.view` tạo hồ sơ (`hr_employee.py` 1424):
        trên bản sao dữ liệu thật Administrator lưu chậm khoảng 3 lần Phụ trách thường. Giới hạn dòng phải tính theo ca chậm nhất."""
        admin = self.env.ref('base.user_admin')
        admin.group_ids = [(4, self.env.ref('edu_hr.group_edu_hr_manager').id)]
        self.run_big(U.MAX_STAFF_ROWS, CONFIRM_LIMIT, user=admin)
