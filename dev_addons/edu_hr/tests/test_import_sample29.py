"""Đợt 2.21 (T9): tệp mẫu nhập nhân sự – mẫu có sheet "Vai và kiêm nhiệm" và tệp minh họa 29 người (Khoa Kinh tế, Ban Giám hiệu, Phòng
Quan hệ doanh nghiệp) với bảng vai A' đã được chủ dự án chốt (16–17/12/2026).

Tệp minh họa phải xem trước đúng số liệu thỏa thuận: 29 hồ sơ Tạo mới, 20 vai Tạo mới, 0 kiêm nhiệm, 1 loại cảnh báo (3 Phó Hiệu trưởng,
vượt mức khuyến nghị 2), 0 lỗi; xác nhận lưu đúng người giữ từng vai; nhập lại lần hai không tạo gì mới. Dữ liệu là giả: email
`@example.com`, không CCCD, không số tài khoản ngân hàng, không mã số thuế.
"""
import io
import os

import openpyxl

from odoo.tests import tagged

from .common import EduHrCase

SAMPLE = 'du_lieu_minh_hoa_29.xlsx'
ROLE_SHEET = 'Vai và kiêm nhiệm'
ROLE_HEADERS = ['Loại dòng', 'Mã nhân sự', 'Họ và tên', 'Vai', 'Mã đơn vị', 'Chức vụ kiêm nhiệm', 'Số quyết định',
                'Ngày hiệu lực', 'Ngày kết thúc', 'Số QĐ miễn nhiệm', 'Ghi chú']

# Bảng vai A' (chốt 16/12/2026; Thư ký khoa KT016 chốt 17/12/2026): (vai theo hệ thống, mã đơn vị) -> các mã nhân sự giữ vai.
EXPECTED_HOLDERS = {
    ('head_faculty', 'KHOA-KT'): ['KT001'],
    ('deputy_faculty', 'KHOA-KT'): ['KT002', 'KT003'],
    ('secretary_faculty', 'KHOA-KT'): ['KT016'],
    ('head_subject', 'BM-KT-QTKD'): ['KT007'], ('deputy_subject', 'BM-KT-QTKD'): ['KT013'],
    ('head_subject', 'BM-KT-KTTC'): ['KT008'], ('deputy_subject', 'BM-KT-KTTC'): ['KT014'],
    ('head_subject', 'BM-KT-LOGISTICS'): ['KT010'], ('deputy_subject', 'BM-KT-LOGISTICS'): ['KT004'],
    ('head_subject', 'BM-KT-KDQT'): ['KT011'],
    ('head_subject', 'BM-KT-QTNH'): ['KT006'],
    ('head_subject', 'BM-KT-TMDT'): ['KT009'],
    ('head_office', 'P-QHDN'): ['QHDN001'],
    ('deputy_office', 'P-QHDN'): ['KT002', 'QHDN002'],
    ('rector', False): ['BGH001'],
    ('vice_rector', False): ['BGH002', 'BGH003', 'BGH004'],
}
DEPARTMENTS = (
    ('KHOA-KT', 'Khoa Kinh tế', 'khoa', None),
    ('BM-KT-QTKD', 'Bộ môn Quản trị kinh doanh', 'bo_mon', 'KHOA-KT'),
    ('BM-KT-KTTC', 'Bộ môn Kế toán - Tài chính', 'bo_mon', 'KHOA-KT'),
    ('BM-KT-TMDT', 'Bộ môn Thương mại điện tử', 'bo_mon', 'KHOA-KT'),
    ('BM-KT-LOGISTICS', 'Bộ môn Logistics', 'bo_mon', 'KHOA-KT'),
    ('BM-KT-KDQT', 'Bộ môn Kinh doanh quốc tế', 'bo_mon', 'KHOA-KT'),
    ('BM-KT-QTNH', 'Bộ môn Quản trị nhà hàng', 'bo_mon', 'KHOA-KT'),
    ('BGH', 'Ban Giám hiệu', 'bgh', None),
    ('P-QHDN', 'Phòng Quan hệ Doanh nghiệp', 'phong', None),
)


class Sample29Case(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.admin2 = cls._make_user('s29_admin', [
            env.ref('edu_hr.group_edu_hr_manager').id, env.ref('base.group_system').id])
        units = {}
        for code, name, kind, parent in DEPARTMENTS:
            units[code] = env['hr.department'].create({
                'name': name, 'unit_code': code, 'company_id': env.company.id,
                'unit_type_id': env.ref('edu_hr.unit_type_' + kind).id,
                'parent_id': units[parent].id if parent else False})

    def workbook(self, name=SAMPLE):
        return openpyxl.load_workbook(io.BytesIO(self.sample(name)))

    def staff_rows(self, name=SAMPLE):
        sheet = self.workbook(name).worksheets[0]
        rows = list(sheet.iter_rows(values_only=True))
        return [dict(zip(rows[0], row)) for row in rows[1:] if row[1]]

    def preview(self):
        return self.run_import('staff', self.sample(SAMPLE), user=self.admin2, confirm=False)


@tagged('post_install', '-at_install', 'edu_hr')
class TestTemplateHasTheRoleSheet(Sample29Case):

    def test_the_template_carries_the_role_sheet_after_the_staff_sheet(self):
        workbook = self.workbook('mau_nhan_su.xlsx')
        self.assertEqual(workbook.sheetnames[:2], ['Nhân sự', ROLE_SHEET])
        sheet = workbook[ROLE_SHEET]
        self.assertEqual([cell.value for cell in sheet[1]], ROLE_HEADERS)
        self.assertEqual(sheet.max_row, 1)                                         # chỉ tiêu đề: nhập mẫu nguyên trạng không sinh lỗi
        headers = [cell.value for cell in workbook['Nhân sự'][1]]
        self.assertEqual(headers[-2:], ['Mã VTVL', 'Bậc'])

    def test_the_guide_explains_the_role_sheet(self):
        guide = '\n'.join(str(row[0]) for row in self.workbook('mau_nhan_su.xlsx')['Hướng dẫn'].iter_rows(values_only=True) if row[0])
        for needle in (ROLE_SHEET, 'Loại dòng', 'Kiêm nhiệm', 'Số quyết định', 'Ngày hiệu lực', 'Chuyên viên'):
            self.assertIn(needle, guide)

    def test_importing_the_untouched_template_still_works(self):
        self.import_units()
        wiz = self.run_import('staff', self.sample('mau_nhan_su.xlsx'), user=self.admin2, confirm=False)
        self.assertEqual(wiz.count_error + wiz.count_conflict, 0, wiz.line_ids.mapped('message'))


@tagged('post_install', '-at_install', 'edu_hr')
class TestSample29File(Sample29Case):

    def test_the_file_is_synthetic_and_carries_no_private_identifiers(self):
        rows = self.staff_rows()
        self.assertEqual(len(rows), 29)
        for row in rows:
            self.assertTrue(row['Email'].endswith('@example.com'), row['Mã nhân sự'])
            for column in ('CCCD', 'Số tài khoản', 'Tên ngân hàng', 'Điện thoại'):
                self.assertFalse(row.get(column), (row['Mã nhân sự'], column))
        self.assertEqual(len({row['Mã nhân sự'] for row in rows}), 29)
        self.assertEqual(len({row['Họ và tên'] for row in rows}), 29)                 # không trùng tên (BGH003 đã đổi tên)

    def test_the_staff_sheet_shape_follows_the_agreed_rules(self):
        rows = {row['Mã nhân sự']: row for row in self.staff_rows()}
        self.assertEqual(sorted(code[:2] for code in rows if code.startswith('KT')), ['KT'] * 20)
        self.assertEqual(sum(code.startswith('BGH') for code in rows), 4)
        self.assertEqual(sum(code.startswith('QHDN') for code in rows), 5)
        for code in ('BGH001', 'BGH002', 'BGH003', 'BGH004'):
            self.assertEqual((rows[code]['Mã đơn vị'], rows[code]['Mã VTVL'], rows[code]['Giảng viên']), ('BGH', 'CM76', 1))
        self.assertEqual([rows['BGH001']['Bậc'], rows['BGH002']['Bậc'], rows['BGH003']['Bậc'], rows['BGH004']['Bậc']], [5, 5, 4, 4])
        self.assertEqual(rows['BGH003']['Họ và tên'], 'Ông Văn Khải')
        for code in ('QHDN001', 'QHDN002', 'QHDN003', 'QHDN004', 'QHDN005'):
            self.assertEqual((rows[code]['Mã đơn vị'], rows[code]['Mã VTVL'], rows[code]['Chuyên viên'], rows[code]['Giảng viên']),
                             ('P-QHDN', 'HT34', 1, 0))
        # Thư ký khoa KT016: đơn vị chính là khoa (không bộ môn), là chuyên viên HT49 (Thiện chốt phương án b, 17/12/2026)
        self.assertEqual((rows['KT016']['Mã đơn vị'], rows['KT016']['Bộ môn'], rows['KT016']['Mã VTVL'], rows['KT016']['Chuyên viên']),
                         ('KHOA-KT', None, 'HT49', 1))
        # Trưởng/Phó bộ môn là giảng viên CM76 của chính bộ môn; chuyên viên không làm Trưởng/Phó bộ môn
        sheet = self.workbook()[ROLE_SHEET]
        header = [cell.value for cell in sheet[1]]
        self.assertEqual(header, ROLE_HEADERS)
        for values in sheet.iter_rows(min_row=2, values_only=True):
            line = dict(zip(header, values))
            if line['Vai'] in ('Trưởng bộ môn', 'Phó bộ môn'):
                person = rows[line['Mã nhân sự']]
                self.assertEqual((person['Giảng viên'], person['Mã VTVL'], person['Bộ môn']), (1, 'CM76', line['Mã đơn vị']),
                                 line['Mã nhân sự'])

    def test_the_role_sheet_has_twenty_role_rows_and_no_concurrent_row(self):
        sheet = self.workbook()[ROLE_SHEET]
        header = [cell.value for cell in sheet[1]]
        lines = [dict(zip(header, values)) for values in sheet.iter_rows(min_row=2, values_only=True) if values[1]]
        self.assertEqual(len(lines), 20)
        self.assertEqual({line['Loại dòng'] for line in lines}, {'Vai'})
        self.assertTrue(all(line['Số quyết định'] and line['Ngày hiệu lực'] for line in lines))
        self.assertEqual({line['Ngày hiệu lực'] for line in lines}, {'01/09/2026'})
        self.assertTrue(all(str(line['Số quyết định']).startswith('MH-') and str(line['Số quyết định']).endswith('/QĐ')
                            for line in lines))

    def test_the_copy_in_the_documentation_folder_is_identical(self):
        here = os.path.dirname(os.path.abspath(__file__))
        copy = os.path.normpath(os.path.join(here, '..', '..', '..', 'documentation', 'edu_hr', 'mau', SAMPLE))
        if not os.path.exists(copy):
            self.skipTest('Không có thư mục documentation cạnh mã (cài đặt tách rời).')
        with open(copy, 'rb') as handle:
            self.assertEqual(handle.read(), self.sample(SAMPLE))


@tagged('post_install', '-at_install', 'edu_hr')
class TestSample29Import(Sample29Case):

    def test_the_preview_matches_the_agreed_numbers(self):
        wiz = self.preview()
        staff = wiz.line_ids.filtered(lambda line: line.sheet == 'staff')
        roles = wiz.line_ids.filtered(lambda line: line.sheet == 'roles')
        self.assertEqual((len(staff), set(staff.mapped('action'))), (29, {'create'}), staff.mapped('message'))
        self.assertEqual((len(roles), set(roles.mapped('action'))), (20, {'create'}), roles.mapped('message'))
        self.assertEqual((wiz.count_error, wiz.count_conflict, wiz.count_update, wiz.count_nochange), (0, 0, 0, 0))
        warned = roles.filtered('message')
        self.assertEqual(sorted(warned.mapped('key')), ['BGH002', 'BGH003', 'BGH004'], warned.mapped('message'))
        self.assertEqual(len(set(warned.mapped('message'))), 1)                       # đúng MỘT loại cảnh báo
        self.assertIn('khuyến nghị tối đa 2', warned[0].message)
        # Sheet hồ sơ: trên DB chưa có danh mục (học hàm, chức danh…) chỉ có thông báo "Sẽ tạo mới danh mục/chức danh", không có
        # cảnh báo nào khác; thông báo này biến mất khi danh mục đã có (xem test nhập lại).
        for line in staff.filtered('message'):
            for text in line.message.splitlines():
                self.assertTrue(text.startswith('Sẽ tạo mới'), (line.key, text))
        self.assertFalse(self.env['edu.hr.concurrent.post'].sudo().search([]))          # xem trước không ghi gì

    def test_confirming_saves_the_agreed_holders_and_nothing_else(self):
        wiz = self.run_import('staff', self.sample(SAMPLE), user=self.admin2)
        self.assertEqual(wiz.state, 'done')
        self.assertEqual(set(wiz.line_ids.mapped('result')), {'done'})
        employees = self.env['hr.employee'].sudo().search([('staff_code', 'in', [r['Mã nhân sự'] for r in self.staff_rows()])])
        self.assertEqual(len(employees), 29)
        assignments = self.env['edu.hr.role.assignment'].sudo().search([])
        self.assertEqual(len(assignments), 20)
        holders = {}
        for rec in assignments:
            key = (rec.role, rec.department_id.unit_code or False)
            holders.setdefault(key, []).append(rec.employee_id.staff_code)
        self.assertEqual({key: sorted(value) for key, value in holders.items()}, EXPECTED_HOLDERS)
        self.assertEqual(set(assignments.mapped('source')), {'import'})
        self.assertEqual(len(assignments.appointment_id), 20)                          # mỗi vai sinh đúng một dòng Bổ nhiệm
        self.assertFalse(self.env['edu.hr.concurrent.post'].sudo().search([]))
        self.assertFalse(self.env['edu.hr.scope.grant'].sudo().search([]))             # chưa có tài khoản nào: quyền sinh khi cấp tài khoản
        secretary = employees.filtered(lambda e: e.staff_code == 'KT016')
        self.assertEqual((secretary.department_id.unit_code, secretary.is_staff, secretary.is_lecturer), ('KHOA-KT', True, False))

    def test_importing_the_same_file_again_creates_nothing_new(self):
        self.run_import('staff', self.sample(SAMPLE), user=self.admin2)
        again = self.run_import('staff', self.sample(SAMPLE), user=self.admin2, confirm=False)
        self.assertEqual((again.count_create, again.count_error, again.count_conflict), (0, 0, 0),
                         again.line_ids.filtered(lambda line: line.action != 'nochange').mapped('message'))
        self.assertFalse(again.line_ids.filtered(lambda line: line.sheet == 'staff' and line.message))   # danh mục đã có: hết thông báo
        self.assertEqual(self.env['edu.hr.role.assignment'].sudo().search_count([]), 20)
