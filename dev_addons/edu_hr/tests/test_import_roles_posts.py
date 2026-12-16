"""Đợt 2.21 (T3): dòng "Kiêm nhiệm" của sheet "Vai và kiêm nhiệm" – xem trước (K01–K07), lưu, thu hồi khi kết thúc.

Dòng Kiêm nhiệm chỉ dành cho giảng viên kiêm chuyên viên (Q20): ghi qua đúng `edu.hr.concurrent.post.create`, nên khi có
hiệu lực hệ thống bật loại Chuyên viên và nhóm Chuyên viên, khi kết thúc thì thu hồi (ngoại lệ Q2). Có bảng ĐỐI CHIẾU xem
trước với đường ghi thật như dòng Vai; chỗ Excel cố ý chặt hơn mô hình được ghi rõ.
"""
from unittest.mock import patch

from freezegun import freeze_time

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import sd, st
from .test_import_roles import D0901, START, RoleImportCase, role_row

STAFF = 'edu_hr.group_edu_hr_staff'


def post_row(code, unit='RI-PHONG', post='Chuyên viên RI', no='QĐ-KN-1', start=START, end='', end_no='', name='',
             role='', note=''):
    return role_row(code, role, unit, no=no, start=start, end=end, end_no=end_no, name=name, kind='Kiêm nhiệm',
                    post=post, note=note)


class _Rollback(Exception):
    pass


class PostImportCase(RoleImportCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.old_position = cls.env['edu.hr.position'].create({'name': 'Chức vụ RI cũ', 'permission_hint': 'khac'})
        cls.old_position.active = False

    def post_line(self, data):
        lines = self.role_lines(self.preview(data))
        self.assertEqual(len(lines), 1)
        return list(lines.values())[0]

    def existing_post(self, employee, unit=None, **extra):
        values = {'employee_id': employee.id, 'department_id': (unit or self.office).id, 'date_from': D0901,
                  'position_id': self.other_position.id, 'decision_no': 'QĐ-KN-1'}
        values.update(extra)
        return self.Post.with_user(self.admin2).create(values)

    def confirmed_transfer(self, employee, unit, day):
        transfer = self.env['edu.hr.transfer'].with_user(self.admin2).create({
            'employee_id': employee.id, 'department_to': unit.id, 'effective_date': day, 'decision_no': 'QĐ-ĐC-RI'})
        transfer.with_user(self.admin2).action_confirm()
        self.assertEqual(transfer.state, 'confirmed')
        return transfer

    def departed(self):
        person = self.person()
        person.with_user(self.admin2).write({
            'work_status': 'resigned', 'work_status_date': sd(2026, 11, 1), 'work_status_reason': 'Thôi việc'})
        return person


@tagged('post_install', '-at_install', 'edu_hr')
class TestPostRowPreview(PostImportCase):

    def test_a_valid_post_row_is_planned_as_create_and_writes_nothing(self):
        person = self.person()
        before = self.counts()
        line = self.post_line(self.book(role_rows=[post_row(person.staff_code)]))
        self.assertEqual(line.action, 'create')
        self.assertIn('bật loại Chuyên viên', line.message)          # K07 (thông tin)
        self.assertEqual(self.counts(), before)

    def test_no_activation_note_for_someone_already_staff(self):
        person = self.person(is_staff=True)
        line = self.post_line(self.book(role_rows=[post_row(person.staff_code)]))
        self.assertEqual(line.action, 'create')
        self.assertNotIn('bật loại Chuyên viên', line.message)

    def test_each_rule_of_a_post_row(self):
        cases = [
            ('K01 không phải giảng viên', post_row(self.person(is_lecturer=False, is_staff=True).staff_code),
             'không phải giảng viên'),
            ('K02 trùng đơn vị chính', post_row(self.person().staff_code, unit='RI-BM1'),
             'trùng đơn vị công tác chính'),
            ('K03 thiếu chức vụ', post_row(self.person().staff_code, post=''), 'Thiếu Chức vụ kiêm nhiệm'),
            ('K03 chức vụ lạ', post_row(self.person().staff_code, post='Không có thật'),
             'Không có chức vụ "Không có thật" trong danh mục'),
            ('K03 chức vụ ngừng dùng', post_row(self.person().staff_code, post='Chức vụ RI cũ'), 'đã ngừng dùng'),
            ('K04 chức vụ quản lý', post_row(self.person().staff_code, post='Trưởng phòng'), 'là chức vụ quản lý'),
            ('K04 Thư ký khoa là vai', post_row(self.person().staff_code, post='Thư ký khoa'), 'là chức vụ quản lý'),
            ('dòng kiêm nhiệm ghi Vai', post_row(self.person().staff_code, role='Phó đơn vị'), 'để trống cột Vai'),
            ('thiếu đơn vị', post_row(self.person().staff_code, unit=''), 'Thiếu Mã đơn vị'),
            ('đơn vị lạ', post_row(self.person().staff_code, unit='RI-KHONG'), 'Không tìm thấy đơn vị mã "RI-KHONG"'),
            ('đơn vị đã đóng', post_row(self.person().staff_code, unit='RI-DONG'), 'đã ngừng hoạt động'),
            ('thiếu số QĐ', post_row(self.person().staff_code, no=''), 'Thiếu Số quyết định'),
            ('thiếu ngày hiệu lực', post_row(self.person().staff_code, start=''), 'Thiếu Ngày hiệu lực'),
            ('kết thúc trước hiệu lực', post_row(self.person().staff_code, end='01/08/2026'),
             'Ngày kết thúc phải từ ngày hiệu lực trở đi'),
            ('đã nghỉ việc', post_row(self.departed().staff_code), 'đã nghỉ việc'),
        ]
        for name, row, expected in cases:
            with self.subTest(case=name):
                line = self.post_line(self.book(role_rows=[row]))
                self.assertEqual(line.action, 'error')
                self.assertIn(expected, line.message)

    def test_the_position_name_ignores_accents_and_case_like_the_role_column(self):
        line = self.post_line(self.book(role_rows=[post_row(self.person().staff_code, post='  chuyen VIEN ri ')]))
        self.assertEqual(line.action, 'create')

    def test_two_positions_equal_without_accents_make_the_row_an_error(self):
        Position = self.env['edu.hr.position']
        Position.create({'name': 'Cán sự RI', 'permission_hint': 'khac'})
        Position.create({'name': 'Can su RI', 'permission_hint': 'khac'})
        line = self.post_line(self.book(role_rows=[post_row(self.person().staff_code, post='Cán sự RI')]))
        self.assertEqual(line.action, 'error')
        self.assertIn('trùng nhau khi bỏ dấu', line.message)
        self.assertIn('Can su RI', line.message)

    def test_an_archived_twin_does_not_make_the_name_ambiguous(self):
        Position = self.env['edu.hr.position']
        Position.create({'name': 'Kỹ thuật viên RI', 'permission_hint': 'khac'})
        Position.create({'name': 'Ky thuat vien RI', 'permission_hint': 'khac', 'active': False})
        line = self.post_line(self.book(role_rows=[post_row(self.person().staff_code, post='ky thuat vien ri')]))
        self.assertEqual(line.action, 'create')

    def test_a_dismissal_number_is_ignored_with_a_warning(self):
        line = self.post_line(self.book(role_rows=[post_row(self.person().staff_code, end_no='QĐ-MN')]))
        self.assertEqual(line.action, 'create')
        self.assertIn('bỏ qua', line.message)

    def test_people_from_the_profile_sheet_of_the_same_file(self):
        wiz = self.preview(self.book(
            [self.staff_row('RIP01'), self.staff_row('RIP02', gv=0, cv=1), self.staff_row('RIP03', unit='RI-PHONG')],
            [post_row('RIP01'), post_row('RIP02'), post_row('RIP03')]))
        lines = self.role_lines(wiz)
        self.assertEqual(lines[2].action, 'create')
        self.assertEqual(lines[3].action, 'error')
        self.assertIn('không phải giảng viên', lines[3].message)
        self.assertEqual(lines[4].action, 'error')
        self.assertIn('trùng đơn vị công tác chính', lines[4].message)

    def test_an_existing_post_is_nochange_when_identical_and_a_conflict_otherwise(self):
        person = self.person()
        self.existing_post(person, note='Có sẵn')
        same = self.post_line(self.book(role_rows=[post_row(person.staff_code)]))
        self.assertEqual(same.action, 'nochange')
        other = self.post_line(self.book(role_rows=[post_row(person.staff_code, no='QĐ-KN-2')]))
        self.assertEqual(other.action, 'conflict')
        self.assertIn('Đã có kiêm nhiệm tại', other.message)
        parent_faculty = self.post_line(self.book(role_rows=[post_row(person.staff_code, unit='RI-KHOA')]))
        self.assertEqual(parent_faculty.action, 'create')            # khoa chứa bộ môn chính: được kiêm nhiệm

    def test_a_confirmed_transfer_to_the_unit_blocks_an_overlapping_post(self):
        person = self.person()
        self.confirmed_transfer(person, self.office, sd(2027, 2, 1))
        open_ended = self.post_line(self.book(role_rows=[post_row(person.staff_code)]))
        self.assertEqual(open_ended.action, 'error')
        self.assertIn('quyết định điều chuyển đã xác nhận', open_ended.message)
        before = self.post_line(self.book(role_rows=[post_row(person.staff_code, end='31/12/2026')]))
        self.assertEqual(before.action, 'create')

    def test_two_overlapping_post_rows_in_the_file_fail_together(self):
        person = self.person()
        wiz = self.preview(self.book(role_rows=[post_row(person.staff_code), post_row(person.staff_code, no='QĐ-KN-2'),
                                                post_row(person.staff_code, unit='RI-KHOA')]))
        lines = self.role_lines(wiz)
        self.assertEqual((lines[2].action, lines[3].action, lines[4].action), ('error', 'error', 'create'))
        self.assertIn('trùng thời gian', lines[2].message)


@tagged('post_install', '-at_install', 'edu_hr')
class TestPostRowSave(PostImportCase):

    def confirm(self, data):
        wiz = self.preview(data)
        wiz.action_confirm()
        return wiz

    def test_confirm_creates_the_post_and_turns_on_the_staff_role(self):
        user = self._make_user('rip_acc', [self.env.ref('edu_hr.group_edu_hr_lecturer').id])
        person = self.person(user_id=user.id)
        wiz = self.confirm(self.book(
            [self.staff_row('RIP10', unit='RI-BM2')],
            [role_row('RIP10', 'Phó bộ môn', 'RI-BM2'),
             post_row(person.staff_code, no='QĐ-KN-10', note='Kiêm nhiệm từ Excel'),
             post_row('RIP10', unit='RI-PHONG', no='QĐ-KN-11')]))
        self.assertEqual(set(wiz.line_ids.mapped('result')), {'done'})
        post = self.Post.search([('employee_id', '=', person.id)])
        self.assertEqual((post.department_id, post.position_id, post.decision_no, post.date_from, post.date_to, post.note),
                         (self.office, self.other_position, 'QĐ-KN-10', D0901, False, 'Kiêm nhiệm từ Excel'))
        self.assertEqual(post.state, 'running')
        self.assertTrue(post.staff_role_granted and post.staff_group_granted)
        self.assertTrue(person.sudo().is_staff and person.sudo().is_lecturer)
        self.assertTrue(user.sudo().has_group(STAFF))
        new = self.employee('RIP10')
        self.assertEqual(self.Post.search([('employee_id', '=', new.id)]).department_id, self.office)
        self.assertTrue(new.sudo().is_staff)
        self.assertTrue(self.RA.search([('employee_id', '=', new.id), ('source', '=', 'import')]))

    def test_a_position_written_without_accents_is_saved_as_the_catalog_record(self):
        person = self.person()
        self.confirm(self.book(role_rows=[post_row(person.staff_code, post='chuyen vien ri')]))
        self.assertEqual(self.Post.search([('employee_id', '=', person.id)]).position_id, self.other_position)

    def test_a_future_post_waits_and_an_ended_post_changes_nothing(self):
        waiting, ended = self.person(), self.person()
        self.confirm(self.book(role_rows=[
            post_row(waiting.staff_code, start='01/01/2027'),
            post_row(ended.staff_code, start='01/01/2026', end='30/11/2026')]))
        self.assertEqual(self.Post.search([('employee_id', '=', waiting.id)]).state, 'pending')
        self.assertFalse(waiting.sudo().is_staff)
        self.assertEqual(self.Post.search([('employee_id', '=', ended.id)]).state, 'ended')
        self.assertFalse(ended.sudo().is_staff)

    def test_the_staff_role_is_withdrawn_when_the_imported_post_ends(self):
        user = self._make_user('rip_end', [self.env.ref('edu_hr.group_edu_hr_lecturer').id])
        person = self.person(user_id=user.id)
        self.confirm(self.book(role_rows=[post_row(person.staff_code, end='15/12/2026')]))
        post = self.Post.search([('employee_id', '=', person.id)])
        self.assertEqual(post.state, 'running')
        self.assertTrue(user.sudo().has_group(STAFF))
        with freeze_time(st('2026-12-15 17:00:00')):                 # 00:00 ngày 16/12 giờ Bangkok
            self.Post._cron_sync_states()
        self.assertEqual(post.state, 'ended')
        self.assertFalse(person.sudo().is_staff)
        self.assertFalse(user.sudo().has_group(STAFF))

    def test_importing_the_same_posts_again_changes_nothing(self):
        person = self.person()
        data = self.book([self.staff_row('RIP12')],
                         [post_row(person.staff_code), post_row('RIP12', end='30/11/2026', end_no='QĐ-MN')])
        self.confirm(data)
        before = self.counts()
        wiz = self.preview(data)
        self.assertEqual(set(wiz.line_ids.mapped('action')), {'nochange'})
        wiz.action_confirm()
        self.assertEqual(self.counts(), before)

    def test_a_failure_while_saving_a_post_rolls_back_the_whole_file(self):
        person = self.person()
        before = self.counts()
        wiz = self.preview(self.book([self.staff_row('RIP13')],
                                     [role_row('RIP13', 'Phó bộ môn', 'RI-BM1'), post_row(person.staff_code)]))

        def broken(model, vals_list):
            raise ValidationError('Lỗi giả lập khi lưu kiêm nhiệm')

        with patch.object(type(self.Post), 'create', broken):
            with self.assertRaisesRegex(UserError, 'Không lưu gì'):
                wiz.action_confirm()
        self.assertEqual(self.counts(), before)
        self.assertFalse(self.employee('RIP13'))

    def test_a_file_with_only_post_rows_is_still_all_or_nothing(self):
        good, bad = self.person(), self.person()
        before = self.counts()
        wiz = self.preview(self.book(role_rows=[post_row(good.staff_code),
                                                post_row(bad.staff_code, post='Không có thật')]))
        with self.assertRaisesRegex(UserError, 'chỉ lưu khi cả tệp không còn dòng Lỗi hoặc Xung đột'):
            wiz.action_confirm()
        self.assertEqual(self.counts(), before)


@tagged('post_install', '-at_install', 'edu_hr')
class TestPostRowMatchesTheRealWritePath(PostImportCase):
    """Bộ kiểm thuần (xem trước) và `edu.hr.concurrent.post.create` (đường ghi thật) cho cùng kết luận."""

    def preview_verdict(self, row):
        line = self.post_line(self.book(role_rows=[row]))
        return {'create': 'ok', 'nochange': 'ok', 'error': 'error', 'conflict': 'error'}[line.action]

    def create_verdict(self, vals):
        outcome = None
        try:
            with self.env.cr.savepoint():
                self.Post.with_user(self.admin2).create(dict(vals))
                outcome = 'ok'
                raise _Rollback
        except _Rollback:
            pass
        except (ValidationError, UserError):
            outcome = 'error'
        self.env.invalidate_all()
        return outcome

    def vals(self, employee, unit=None, **extra):
        values = {'employee_id': employee.id, 'department_id': (unit or self.office).id, 'date_from': D0901,
                  'position_id': self.other_position.id, 'decision_no': 'QĐ-KN-1'}
        values.update(extra)
        return values

    def test_the_preview_and_the_write_path_agree(self):
        p = {key: self.person() for key in ('ok', 'unit', 'nodec', 'dates', 'nopos', 'same', 'transfer', 'manage')}
        staff_only = self.person(is_lecturer=False, is_staff=True)
        gone = self.departed()
        self.existing_post(p['same'], decision_no='QĐ-KHÁC')
        self.confirmed_transfer(p['transfer'], self.office, sd(2027, 2, 1))
        head = self.env.ref('edu_hr.position_truong_phong')
        # (tình huống, dòng Excel, giá trị cho create, kết luận xem trước, kết luận đường ghi)
        cases = [
            ('hợp lệ', post_row(p['ok'].staff_code), self.vals(p['ok']), 'ok', 'ok'),
            ('không phải giảng viên', post_row(staff_only.staff_code), self.vals(staff_only), 'error', 'error'),
            ('trùng đơn vị chính', post_row(p['unit'].staff_code, unit='RI-BM1'), self.vals(p['unit'], self.subject),
             'error', 'error'),
            ('thiếu số QĐ', post_row(p['nodec'].staff_code, no=''), self.vals(p['nodec'], decision_no=False),
             'error', 'error'),
            ('kết thúc trước hiệu lực', post_row(p['dates'].staff_code, end='01/08/2026'),
             self.vals(p['dates'], date_to=sd(2026, 8, 1)), 'error', 'error'),
            ('thiếu chức vụ', post_row(p['nopos'].staff_code, post=''), self.vals(p['nopos'], position_id=False),
             'error', 'error'),
            ('đã có kiêm nhiệm chồng lấn', post_row(p['same'].staff_code), self.vals(p['same']), 'error', 'error'),
            ('điều chuyển đã xác nhận tới đơn vị', post_row(p['transfer'].staff_code), self.vals(p['transfer']),
             'error', 'error'),
            # Excel chặt hơn: mô hình kiêm nhiệm không kiểm nhân sự đã nghỉ việc (chỉ không kích hoạt vai Chuyên viên).
            ('đã nghỉ việc', post_row(gone.staff_code), self.vals(gone), 'error', 'ok'),
            # Excel chặt hơn: mô hình chưa chặn chức vụ quản lý ở kiêm nhiệm (P4b, T6, sẽ chặn).
            ('chức vụ quản lý', post_row(p['manage'].staff_code, post='Trưởng phòng'),
             self.vals(p['manage'], position_id=head.id), 'error', 'ok'),
        ]
        for name, row, vals, expected_preview, expected_write in cases:
            with self.subTest(case=name):
                self.assertEqual(self.preview_verdict(row), expected_preview)
                self.assertEqual(self.create_verdict(vals), expected_write)
