"""Đợt 2.21 (T1): sheet "Vai và kiêm nhiệm" của tệp nhập nhân sự – đọc, kiểm, xem trước.

Xem trước chỉ đọc dữ liệu (không ghi bảng nghiệp vụ, CLAUDE.md §6). Mỗi lỗi/cảnh báo của đặc tả (doc 04) có một ca; các ca ghi
dữ liệu (xác nhận, toàn bộ hoặc không gì, nhập lại) nằm ở `test_import_roles_apply.py`, dòng kiêm nhiệm ở
`test_import_roles_posts.py`.
"""
import io

import openpyxl

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import EduHrCase, STAFF_HEADERS, sd

ROLE_SHEET = 'Vai và kiêm nhiệm'
ROLE_HEADERS = ['Loại dòng', 'Mã nhân sự', 'Họ và tên', 'Vai', 'Mã đơn vị', 'Chức vụ kiêm nhiệm', 'Số quyết định',
                'Ngày hiệu lực', 'Ngày kết thúc', 'Số QĐ miễn nhiệm', 'Ghi chú']
START = '01/09/2026'
D0901 = sd(2026, 9, 1)


def role_row(code, role='', unit='', no='QĐ-RI-1', start=START, end='', end_no='', name='', kind='Vai', post='',
             note=''):
    return [kind, code, name, role, unit, post, no, start, end, end_no, note]


class RoleImportCase(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.admin2 = cls._make_user('ri_admin_two', [
            env.ref('edu_hr.group_edu_hr_manager').id, env.ref('base.group_system').id])
        company = env.company.id

        def unit(code, name, kind, parent=None):
            return env['hr.department'].create({
                'name': name, 'unit_code': code, 'company_id': company,
                'unit_type_id': env.ref('edu_hr.unit_type_' + kind).id, 'parent_id': parent.id if parent else False})

        cls.faculty = unit('RI-KHOA', 'Khoa RI', 'khoa')
        cls.subject = unit('RI-BM1', 'Bộ môn RI 1', 'bo_mon', cls.faculty)
        cls.subject2 = unit('RI-BM2', 'Bộ môn RI 2', 'bo_mon', cls.faculty)
        cls.office = unit('RI-PHONG', 'Phòng RI', 'phong')
        cls.closed = unit('RI-DONG', 'Phòng RI đã đóng', 'phong')
        cls.closed.active = False
        cls.RA = env['edu.hr.role.assignment']
        cls.Post = env['edu.hr.concurrent.post']
        cls.other_position = env['edu.hr.position'].create({'name': 'Chuyên viên RI', 'permission_hint': 'khac'})
        cls.counter = 0

    # ---- dữ liệu ----
    @classmethod
    def person(cls, unit=None, **extra):
        cls.counter += 1
        code = 'RI%03d' % cls.counter
        return cls.env['hr.employee'].create({
            'name': 'Nhân sự %s' % code, 'staff_code': code, 'is_lecturer': True,
            'department_id': (unit or cls.subject).id, **extra})

    @classmethod
    def give(cls, employee, role, unit=None, **extra):
        values = {'employee_id': employee.id, 'role': role, 'decision_no': 'QĐ-CŨ-%d' % employee.id, 'date_from': D0901}
        if role not in ('rector', 'vice_rector'):
            values['department_id'] = (unit or cls.faculty).id
        values.update(extra)
        return cls.RA.with_user(cls.admin2).create(values)

    @staticmethod
    def staff_row(code, name=None, unit='RI-BM1', gv=1, cv=0, email=None):
        return [code, name or 'Người %s' % code, email or '%s@example.com' % code.lower(), unit, '', '', gv, cv]

    @staticmethod
    def book(staff_rows=(), role_rows=None, role_headers=ROLE_HEADERS, role_title=ROLE_SHEET, roles_first=False):
        workbook = openpyxl.Workbook()
        staff = workbook.active
        staff.title = 'Nhân sự'
        staff.append(STAFF_HEADERS)
        for row in staff_rows:
            staff.append(row)
        if role_rows is not None:
            sheet = workbook.create_sheet(role_title, 0 if roles_first else None)
            sheet.append(role_headers)
            for row in role_rows:
                sheet.append(row)
        buffer = io.BytesIO()
        workbook.save(buffer)
        return buffer.getvalue()

    def preview(self, data, user=None):
        return self.run_import('staff', data, user=user or self.admin2, confirm=False)

    @staticmethod
    def role_lines(wiz):
        return {line.row_no: line for line in wiz.line_ids if line.sheet == 'roles'}

    def counts(self):
        env = self.env
        return {
            model: env[model].sudo().with_context(active_test=False).search_count([])
            for model in ('hr.employee', 'edu.hr.role.assignment', 'edu.hr.scope.grant', 'edu.hr.appointment',
                          'edu.hr.concurrent.post', 'edu.hr.audit.log', 'res.users', 'mail.mail')
        }


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleSheetReading(RoleImportCase):

    def test_a_file_without_the_role_sheet_behaves_as_before(self):
        wiz = self.preview(self.book([self.staff_row('RIA01')]))
        self.assertEqual(wiz.line_ids.mapped('sheet'), ['staff'])
        self.assertEqual(wiz.line_ids.action, 'create')

    def test_the_sheet_is_found_by_its_name_ignoring_accents_and_case(self):
        employee = self.person()
        wiz = self.preview(self.book(role_rows=[role_row(employee.staff_code, 'Phó bộ môn', 'RI-BM1')],
                                     role_title='VAI VA KIEM NHIEM'))
        self.assertEqual([line.action for line in self.role_lines(wiz).values()], ['create'])

    def test_the_role_sheet_cannot_be_the_first_sheet(self):
        data = self.book([self.staff_row('RIA02')], role_rows=[], roles_first=True)
        with self.assertRaisesRegex(UserError, 'sheet đầu'):
            self.preview(data)

    def test_missing_required_columns_are_named(self):
        headers = [h for h in ROLE_HEADERS if h not in ('Số quyết định', 'Ngày hiệu lực')]
        with self.assertRaisesRegex(UserError, 'Số quyết định.*Ngày hiệu lực'):
            self.preview(self.book(role_rows=[['Vai', 'X', '', 'Phó bộ môn', 'RI-BM1']], role_headers=headers))

    def test_an_empty_role_sheet_changes_nothing(self):
        wiz = self.preview(self.book([self.staff_row('RIA03')], role_rows=[]))
        self.assertFalse(self.role_lines(wiz))

    def test_only_the_hr_admin_may_import_role_rows(self):
        employee = self.person()
        data = self.book(role_rows=[role_row(employee.staff_code, 'Phó bộ môn', 'RI-BM1')])
        with self.assertRaisesRegex(UserError, 'Admin kiêm Phụ trách'):
            self.preview(data, user=self.manager)
        # Tệp không có dòng vai thì Phụ trách (không phải Admin) vẫn nhập hồ sơ như cũ.
        self.assertEqual(self.preview(self.book([self.staff_row('RIA04')]), user=self.manager).line_ids.action, 'create')


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleSheetPreview(RoleImportCase):

    def test_valid_rows_are_planned_and_the_preview_writes_nothing(self):
        existing = self.person(self.subject)
        before = self.counts()
        wiz = self.preview(self.book(
            [self.staff_row('RIN01', unit='RI-BM2')],
            [role_row('RIN01', 'Trưởng đơn vị', 'RI-KHOA'),
             role_row(existing.staff_code, 'Phó bộ môn', 'RI-BM1'),
             role_row(existing.staff_code, 'Hiệu trưởng'),
             role_row('RIN01', 'Trưởng bộ môn', 'RI-BM2', end='30/11/2026', end_no='QĐ-MN-1')]))
        lines = self.role_lines(wiz)
        self.assertEqual([lines[row].action for row in sorted(lines)], ['create'] * 4, [l.message for l in lines.values()])
        self.assertEqual(self.counts(), before)

    def test_every_row_error_has_its_own_message(self):
        departed = self.person()
        departed.with_user(self.admin2).write({          # cửa nghỉ việc trực tiếp: chỉ Admin kiêm Phụ trách
            'work_status': 'resigned', 'work_status_date': sd(2026, 11, 1), 'work_status_reason': 'Thôi việc'})
        archived = self.person()
        archived.active = False
        ok = self.person()
        code = ok.staff_code
        cases = [
            (role_row(code, 'Phó bộ môn', 'RI-BM1', kind='Chức vụ'), 'Loại dòng phải là'),
            (role_row('', 'Phó bộ môn', 'RI-BM1'), 'Thiếu Mã nhân sự'),
            (role_row('KHONGCO', 'Phó bộ môn', 'RI-BM1'), 'Không tìm thấy nhân sự mã "KHONGCO"'),
            (role_row('RIERR', 'Phó bộ môn', 'RI-BM1'), 'đang lỗi'),
            (role_row(departed.staff_code, 'Phó bộ môn', 'RI-BM1'), 'đã nghỉ việc/nghỉ hưu hoặc hồ sơ đã lưu trữ'),
            (role_row(archived.staff_code, 'Phó bộ môn', 'RI-BM1'), 'đã nghỉ việc/nghỉ hưu hoặc hồ sơ đã lưu trữ'),
            (role_row(code, 'Giám đốc', 'RI-BM1'), 'Vai "Giám đốc" không hợp lệ'),
            (role_row(code, 'Hiệu trưởng', 'RI-KHOA'), 'để trống Mã đơn vị'),
            (role_row(code, 'Trưởng bộ môn', ''), 'Thiếu Mã đơn vị'),
            (role_row(code, 'Trưởng bộ môn', 'RI-KHONG'), 'Không tìm thấy đơn vị mã "RI-KHONG"'),
            (role_row(code, 'Trưởng đơn vị', 'RI-DONG'), 'ngừng hoạt động'),
            (role_row(code, 'Trưởng bộ môn', 'RI-KHOA'), 'không dùng được'),
            (role_row(code, 'Thư ký khoa', 'RI-PHONG'), 'không dùng được'),
            (role_row(code, 'Phó đơn vị', 'RI-PHONG', no=''), 'Thiếu Số quyết định'),
            (role_row(code, 'Phó đơn vị', 'RI-PHONG', start=''), 'Thiếu Ngày hiệu lực'),
            (role_row(code, 'Phó đơn vị', 'RI-PHONG', start='31/02/2026'), 'không hợp lệ'),
            (role_row(code, 'Phó đơn vị', 'RI-PHONG', end='01/08/2026', end_no='QĐ-MN'), 'Ngày kết thúc phải từ ngày hiệu lực'),
            (role_row(code, 'Phó đơn vị', 'RI-PHONG', end='01/10/2026'), 'Số QĐ miễn nhiệm'),
            (role_row(code, 'Phó đơn vị', 'RI-PHONG', end_no='QĐ-MN'), 'Số QĐ miễn nhiệm'),
            (role_row(code, 'Phó đơn vị', 'RI-PHONG', post='Chuyên viên RI'), 'Dòng Vai không ghi Chức vụ kiêm nhiệm'),
        ]
        staff_rows = [self.staff_row('RIERR', email='khong-hop-le')]          # dòng hồ sơ lỗi (email sai)
        wiz = self.preview(self.book(staff_rows, [row for row, _msg in cases]))
        lines = self.role_lines(wiz)
        for index, (row, expected) in enumerate(cases):
            line = lines[index + 2]
            with self.subTest(row=row, expected=expected):
                self.assertEqual(line.action, 'error')
                self.assertIn(expected, line.message)

    def test_a_numeric_staff_code_cell_is_an_error(self):
        employee = self.person()
        employee.staff_code = '0123'
        wiz = self.preview(self.book(role_rows=[role_row(123, 'Phó bộ môn', 'RI-BM1')]))
        line = list(self.role_lines(wiz).values())[0]
        self.assertEqual(line.action, 'error')
        self.assertIn('ô số', line.message)


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleSheetRules(RoleImportCase):
    """Các quy tắc của vai quản lý: Excel chặt hơn Ma trận (không thay người, không tự thu hồi)."""

    def test_two_heads_of_the_same_unit_in_the_file_are_both_errors(self):
        a, b = self.person(), self.person()
        wiz = self.preview(self.book(role_rows=[
            role_row(a.staff_code, 'Trưởng bộ môn', 'RI-BM1'), role_row(b.staff_code, 'Trưởng bộ môn', 'RI-BM1')]))
        for line in self.role_lines(wiz).values():
            self.assertEqual(line.action, 'error')
            self.assertIn('chức vụ này chỉ có một người', line.message)

    def test_heads_of_the_same_unit_that_do_not_overlap_are_fine(self):
        a, b = self.person(), self.person()
        wiz = self.preview(self.book(role_rows=[
            role_row(a.staff_code, 'Trưởng bộ môn', 'RI-BM1', end='30/09/2026', end_no='QĐ-MN-A'),
            role_row(b.staff_code, 'Trưởng bộ môn', 'RI-BM1', start='01/10/2026')]))
        self.assertEqual({line.action for line in self.role_lines(wiz).values()}, {'create'})

    def test_excel_does_not_replace_the_current_holder(self):
        holder, newcomer = self.person(), self.person()
        self.give(holder, 'head_subject', self.subject)
        wiz = self.preview(self.book(role_rows=[role_row(newcomer.staff_code, 'Trưởng bộ môn', 'RI-BM1')]))
        line = list(self.role_lines(wiz).values())[0]
        self.assertEqual(line.action, 'error')
        self.assertIn('Excel không thay người', line.message)
        self.assertIn(holder.name, line.message)

    def test_a_holder_that_ended_before_the_new_date_is_not_in_the_way(self):
        holder, newcomer = self.person(), self.person()
        self.give(holder, 'head_subject', self.subject, date_from=sd(2026, 1, 1), date_to=sd(2026, 8, 31),
                  end_decision_no='QĐ-MN-CŨ')
        wiz = self.preview(self.book(role_rows=[role_row(newcomer.staff_code, 'Trưởng bộ môn', 'RI-BM1')]))
        self.assertEqual(list(self.role_lines(wiz).values())[0].action, 'create')

    def test_two_management_roles_of_one_person_at_one_unit_in_the_file(self):
        person = self.person()
        wiz = self.preview(self.book(role_rows=[
            role_row(person.staff_code, 'Phó đơn vị', 'RI-KHOA'), role_row(person.staff_code, 'Thư ký khoa', 'RI-KHOA')]))
        for line in self.role_lines(wiz).values():
            self.assertEqual(line.action, 'error')
            self.assertIn('hai vai quản lý tại', line.message)

    def test_excel_does_not_revoke_another_role_of_the_same_person_at_the_same_unit(self):
        person = self.person()
        self.give(person, 'deputy_faculty', self.faculty)
        wiz = self.preview(self.book(role_rows=[role_row(person.staff_code, 'Thư ký khoa', 'RI-KHOA')]))
        line = list(self.role_lines(wiz).values())[0]
        self.assertEqual(line.action, 'error')
        self.assertIn('Excel không tự thu hồi', line.message)

    def test_a_role_at_another_unit_is_not_in_the_way(self):
        person = self.person()
        self.give(person, 'deputy_faculty', self.faculty)
        wiz = self.preview(self.book(role_rows=[role_row(person.staff_code, 'Phó đơn vị', 'RI-PHONG')]))
        self.assertEqual(list(self.role_lines(wiz).values())[0].action, 'create')

    def test_the_same_role_already_saved_is_nochange_and_a_different_one_is_a_conflict(self):
        person, other = self.person(), self.person()
        self.give(person, 'deputy_subject', self.subject, decision_no='QĐ-RI-1')
        self.give(other, 'deputy_subject', self.subject2, decision_no='QĐ-KHÁC')
        wiz = self.preview(self.book(role_rows=[
            role_row(person.staff_code, 'Phó bộ môn', 'RI-BM1'),
            role_row(other.staff_code, 'Phó bộ môn', 'RI-BM2')]))
        lines = self.role_lines(wiz)
        self.assertEqual(lines[2].action, 'nochange')
        self.assertEqual(lines[3].action, 'conflict')
        self.assertIn('Excel không sửa vai đã ghi', lines[3].message)

    def test_more_than_two_deputies_is_a_warning_not_an_error(self):
        first, second, third = self.person(), self.person(), self.person()
        self.give(first, 'deputy_faculty', self.faculty)
        self.give(second, 'deputy_faculty', self.faculty)
        wiz = self.preview(self.book(role_rows=[role_row(third.staff_code, 'Phó đơn vị', 'RI-KHOA')]))
        line = list(self.role_lines(wiz).values())[0]
        self.assertEqual(line.action, 'create')
        self.assertIn('3 người giữ', line.message)

    def test_three_vice_rectors_in_the_file_each_warn(self):
        people = [self.person() for _i in range(3)]
        wiz = self.preview(self.book(role_rows=[role_row(p.staff_code, 'Phó Hiệu trưởng') for p in people]))
        for line in self.role_lines(wiz).values():
            self.assertEqual(line.action, 'create')
            self.assertIn('khuyến nghị tối đa 2', line.message)

    def test_a_different_name_is_only_a_warning(self):
        person = self.person()
        wiz = self.preview(self.book(role_rows=[role_row(person.staff_code, 'Phó bộ môn', 'RI-BM1', name='Tên Khác')]))
        line = list(self.role_lines(wiz).values())[0]
        self.assertEqual(line.action, 'create')
        self.assertIn('khác tên trên hồ sơ', line.message)

    def test_an_account_with_wide_rights_is_told_the_role_will_be_suspended(self):
        wide = self._make_user('ri_wide_rights', [self.env.ref('base.group_system').id])
        person = self.person(user_id=wide.id)
        wiz = self.preview(self.book(role_rows=[role_row(person.staff_code, 'Phó bộ môn', 'RI-BM1')]))
        line = list(self.role_lines(wiz).values())[0]
        self.assertEqual(line.action, 'create')
        self.assertIn('Tạm treo', line.message)

    def test_a_person_created_by_the_same_file_can_hold_a_role(self):
        wiz = self.preview(self.book([self.staff_row('RIF01', unit='RI-BM2')],
                                     [role_row('RIF01', 'Trưởng bộ môn', 'RI-BM2')]))
        self.assertEqual(list(self.role_lines(wiz).values())[0].action, 'create')
