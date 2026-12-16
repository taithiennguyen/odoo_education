"""Đợt 2.21 (T2): lưu sheet "Vai và kiêm nhiệm" – toàn bộ tệp hoặc không gì, nguồn "Nhập Excel", nhập lại không trùng.

Có thêm test ĐỐI CHIẾU: cùng một tình huống, bộ kiểm thuần (xem trước) và đường ghi thật `_edu_assign` phải cho cùng kết
luận. Ba chỗ Excel cố ý chặt hơn Ma trận được ghi rõ trong bảng (không thay người, không tự thu hồi vai khác cùng đơn vị, hai
dòng mâu thuẫn trong tệp); bỏ một điều kiện của bộ kiểm thuần thì bảng này đỏ.
"""
from unittest.mock import patch

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import sd
from .test_import_roles import D0901, RoleImportCase, role_row


class _Rollback(Exception):
    pass


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleSheetSave(RoleImportCase):

    def confirm(self, data):
        wiz = self.preview(data)
        wiz.action_confirm()
        return wiz

    def test_confirm_saves_profiles_then_roles_with_all_derived_data(self):
        with_account = self.person(self.subject, user_id=self._make_user('ri_acc', [
            self.env.ref('base.group_user').id]).id)
        wiz = self.confirm(self.book(
            [self.staff_row('RIS01', unit='RI-BM2')],
            [role_row('RIS01', 'Trưởng bộ môn', 'RI-BM2', no='MH-01/QĐ'),
             role_row(with_account.staff_code, 'Phó đơn vị', 'RI-KHOA', no='MH-02/QĐ')]))
        self.assertEqual(wiz.state, 'done')
        self.assertEqual(set(wiz.line_ids.mapped('result')), {'done'})
        new = self.employee('RIS01')
        head = self.RA.search([('employee_id', '=', new.id)])
        self.assertEqual((head.role, head.department_id, head.source, head.decision_no, head.date_from),
                         ('head_subject', self.subject2, 'import', 'MH-01/QĐ', D0901))
        self.assertEqual(head.position_id, self.env.ref('edu_hr.position_truong_bo_mon'))
        self.assertEqual(head.state, 'waiting')                       # chưa có tài khoản: quyền sinh khi cấp tài khoản
        self.assertEqual(new.position_id, head.position_id)          # P3: chức vụ trên hồ sơ theo vai
        self.assertEqual((head.appointment_id.decision_no, head.appointment_id.assignment_id), ('MH-01/QĐ', head))
        self.assertIn('Nhập Excel', head.appointment_id.note)
        deputy = self.RA.search([('employee_id', '=', with_account.id)])
        self.assertEqual((deputy.role, deputy.state), ('deputy_faculty', 'effective'))
        self.assertTrue(deputy.grant_id.active)
        logs = self.env['edu.hr.audit.log'].sudo().search([('employee_id', 'in', (new | with_account).ids),
                                                          ('field_label', '=', 'Vai trò nhân sự (cấp)')])
        self.assertEqual(len(logs), 2)

    def test_one_bad_role_row_saves_nothing_not_even_the_profiles(self):
        before = self.counts()
        wiz = self.preview(self.book(
            [self.staff_row('RIS02')],
            [role_row('RIS02', 'Phó bộ môn', 'RI-BM1'), role_row('RIS02', 'Giám đốc', 'RI-BM1')]))
        with self.assertRaisesRegex(UserError, 'chỉ lưu khi cả tệp không còn dòng Lỗi hoặc Xung đột'):
            wiz.action_confirm()
        self.assertEqual(self.counts(), before)
        self.assertFalse(self.employee('RIS02'))

    def test_one_bad_profile_row_blocks_the_roles_too(self):
        person = self.person()
        before = self.counts()
        wiz = self.preview(self.book(
            [self.staff_row('RIS03', email='sai-email')],
            [role_row(person.staff_code, 'Phó bộ môn', 'RI-BM1')]))
        with self.assertRaisesRegex(UserError, 'Nhân sự dòng 2'):
            wiz.action_confirm()
        self.assertEqual(self.counts(), before)

    def test_the_plan_is_rebuilt_on_confirm(self):
        holder, newcomer = self.person(), self.person()
        wiz = self.preview(self.book(role_rows=[role_row(newcomer.staff_code, 'Trưởng bộ môn', 'RI-BM1')]))
        self.give(holder, 'head_subject', self.subject)              # ai đó vừa cấp ở Ma trận sau khi xem trước
        before = self.counts()
        with self.assertRaisesRegex(UserError, 'Vai và kiêm nhiệm dòng 2: .*Excel không thay người'):
            wiz.action_confirm()
        self.assertEqual(self.counts(), before)

    def test_a_failure_while_saving_rolls_back_the_whole_file(self):
        first, second = self.person(), self.person()
        before = self.counts()
        wiz = self.preview(self.book(
            [self.staff_row('RIS04')],
            [role_row(first.staff_code, 'Phó bộ môn', 'RI-BM1'), role_row(second.staff_code, 'Phó bộ môn', 'RI-BM2')]))
        original = type(self.RA)._edu_assign
        calls = []

        def flaky(model, vals, replace=False, end_decision_no=None):
            calls.append(vals['employee_id'])
            if len(calls) == 2:
                raise ValidationError('Lỗi giả lập khi lưu dòng thứ hai')
            return original(model, vals, replace=replace, end_decision_no=end_decision_no)

        with patch.object(type(self.RA), '_edu_assign', flaky):
            with self.assertRaisesRegex(UserError, 'Không lưu gì'):
                wiz.action_confirm()
        self.assertEqual(len(calls), 2)
        self.assertEqual(self.counts(), before)
        self.assertFalse(self.employee('RIS04'))

    def test_importing_the_same_file_again_changes_nothing(self):
        data = self.book([self.staff_row('RIS05', unit='RI-BM2')],
                         [role_row('RIS05', 'Trưởng bộ môn', 'RI-BM2'),
                          role_row('RIS05', 'Phó đơn vị', 'RI-PHONG', end='30/11/2026', end_no='QĐ-MN-5')])
        self.confirm(data)
        before = self.counts()
        wiz = self.preview(data)
        self.assertEqual(set(wiz.line_ids.mapped('action')), {'nochange'})
        wiz.action_confirm()
        self.assertEqual(self.counts(), before)

    def test_an_ended_role_is_history_only(self):
        person = self.person()
        self.confirm(self.book(role_rows=[
            role_row(person.staff_code, 'Phó đơn vị', 'RI-PHONG', end='30/11/2026', end_no='QĐ-MN-6')]))
        record = self.RA.search([('employee_id', '=', person.id)])
        self.assertEqual((record.state, record.end_decision_no, record.grant_id), ('ended', 'QĐ-MN-6', self.env['edu.hr.scope.grant']))
        self.assertEqual(record.appointment_id.date_to, sd(2026, 11, 30))
        self.assertFalse(person.position_id)

    def test_an_imported_role_can_be_cancelled_within_24_hours_like_the_matrix(self):
        person = self.person()
        self.confirm(self.book(role_rows=[role_row(person.staff_code, 'Phó bộ môn', 'RI-BM1')]))
        record = self.RA.search([('employee_id', '=', person.id)])
        appointment = record.appointment_id
        self.assertEqual(record._edu_cancel_problem(), '')
        record.with_user(self.admin2).action_cancel_mistaken('Nhập nhầm tệp')
        self.assertFalse(record.active)
        self.assertFalse(appointment.exists())
        self.assertFalse(person.position_id)

    def test_the_matrix_shows_the_import_source(self):
        person = self.person()
        self.confirm(self.book(role_rows=[role_row(person.staff_code, 'Phó bộ môn', 'RI-BM1')]))
        history = self.env['edu.hr.role.matrix'].with_user(self.admin2).get_history(person.id)
        labels = {item['source_label'] for item in history['items'] if item['source'] == 'import'}
        self.assertEqual(labels, {'Nhập Excel'})


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleSheetMatchesTheRealWritePath(RoleImportCase):
    """Bộ kiểm thuần (xem trước) và `_edu_assign` (đường ghi thật) cho cùng kết luận ở từng tình huống."""

    def preview_verdict(self, row):
        line = list(self.role_lines(self.preview(self.book(role_rows=[row]))).values())[0]
        return {'create': 'ok', 'nochange': 'ok', 'error': 'error', 'conflict': 'error'}[line.action]

    def assign_verdict(self, vals):
        """'ok', 'revokes' (ghi được nhưng thu hồi vai khác cùng đơn vị) hoặc 'error'. Không để lại gì."""
        outcome = None
        try:
            with self.env.cr.savepoint():
                employee = self.env['hr.employee'].browse(vals['employee_id'])
                revoked = self.RA._edu_revocations(employee, vals['role'], vals.get('department_id') or False,
                                                    vals['date_from'])
                self.RA.with_user(self.admin2)._edu_assign(dict(vals))
                outcome = 'revokes' if (revoked[0] or revoked[1]) else 'ok'
                raise _Rollback
        except _Rollback:
            pass
        except (ValidationError, UserError):
            outcome = 'error'
        self.env.invalidate_all()
        return outcome

    def vals(self, employee, role, unit=None, **extra):
        values = {'employee_id': employee.id, 'role': role, 'decision_no': 'QĐ-RI-1', 'date_from': D0901,
                  'department_id': unit.id if unit else False, 'source': 'import'}
        values.update(extra)
        return values

    def test_the_preview_and_the_write_path_agree(self):
        departed = self.person()
        departed.with_user(self.admin2).write({
            'work_status': 'resigned', 'work_status_date': sd(2026, 11, 1), 'work_status_reason': 'Thôi việc'})
        archived = self.person()
        archived.active = False
        holder, deputy_holder, other_role = self.person(), self.person(), self.person()
        self.give(holder, 'head_subject', self.subject2)
        self.give(other_role, 'deputy_faculty', self.faculty)
        ended = self.person()
        self.give(ended, 'head_faculty', self.faculty, date_from=sd(2026, 1, 1), date_to=sd(2026, 8, 31),
                  end_decision_no='QĐ-MN-0')
        one, two = self.person(), self.person()
        self.give(one, 'deputy_office', self.office)
        self.give(two, 'deputy_office', self.office)
        p = {key: self.person() for key in ('ok', 'many', 'elsewhere', 'after', 'type', 'nodec', 'dates', 'endno',
                                            'noend', 'replace', 'same')}
        self.give(p['elsewhere'], 'deputy_faculty', self.faculty)
        self.give(p['same'], 'deputy_subject', self.subject, decision_no='QĐ-KHÁC')
        # (tình huống, dòng Excel, giá trị cho _edu_assign, kết luận xem trước, kết luận đường ghi)
        cases = [
            ('hợp lệ', role_row(p['ok'].staff_code, 'Phó bộ môn', 'RI-BM1'),
             self.vals(p['ok'], 'deputy_subject', self.subject), 'ok', 'ok'),
            ('quá 2 Phó: chỉ cảnh báo', role_row(p['many'].staff_code, 'Phó đơn vị', 'RI-PHONG'),
             self.vals(p['many'], 'deputy_office', self.office), 'ok', 'ok'),
            ('vai ở đơn vị khác', role_row(p['elsewhere'].staff_code, 'Phó đơn vị', 'RI-PHONG'),
             self.vals(p['elsewhere'], 'deputy_office', self.office), 'ok', 'ok'),
            ('người giữ cũ đã kết thúc', role_row(p['after'].staff_code, 'Trưởng đơn vị', 'RI-KHOA'),
             self.vals(p['after'], 'head_faculty', self.faculty), 'ok', 'ok'),
            ('sai loại đơn vị', role_row(p['type'].staff_code, 'Trưởng bộ môn', 'RI-KHOA'),
             self.vals(p['type'], 'head_subject', self.faculty), 'error', 'error'),
            ('đã nghỉ việc', role_row(departed.staff_code, 'Phó bộ môn', 'RI-BM1'),
             self.vals(departed, 'deputy_subject', self.subject), 'error', 'error'),
            ('hồ sơ lưu trữ', role_row(archived.staff_code, 'Phó bộ môn', 'RI-BM1'),
             self.vals(archived, 'deputy_subject', self.subject), 'error', 'error'),
            ('thiếu số QĐ', role_row(p['nodec'].staff_code, 'Phó bộ môn', 'RI-BM1', no=''),
             self.vals(p['nodec'], 'deputy_subject', self.subject, decision_no=False), 'error', 'error'),
            ('kết thúc trước hiệu lực',
             role_row(p['dates'].staff_code, 'Phó bộ môn', 'RI-BM1', end='01/08/2026', end_no='QĐ-MN'),
             self.vals(p['dates'], 'deputy_subject', self.subject, date_to=sd(2026, 8, 1), end_decision_no='QĐ-MN'),
             'error', 'error'),
            ('có ngày kết thúc, thiếu QĐ miễn nhiệm', role_row(p['endno'].staff_code, 'Phó bộ môn', 'RI-BM1', end='01/10/2026'),
             self.vals(p['endno'], 'deputy_subject', self.subject, date_to=sd(2026, 10, 1)), 'error', 'error'),
            ('có QĐ miễn nhiệm, thiếu ngày kết thúc', role_row(p['noend'].staff_code, 'Phó bộ môn', 'RI-BM1', end_no='QĐ-MN'),
             self.vals(p['noend'], 'deputy_subject', self.subject, end_decision_no='QĐ-MN'), 'error', 'error'),
            ('cùng người đã có vai này (khác QĐ)', role_row(p['same'].staff_code, 'Phó bộ môn', 'RI-BM1'),
             self.vals(p['same'], 'deputy_subject', self.subject), 'error', 'error'),
            # Excel chặt hơn: Ma trận sẽ thay người (replace=True); Excel và `_edu_assign(replace=False)` đều từ chối.
            ('chức vụ một người đã có người giữ', role_row(p['replace'].staff_code, 'Trưởng bộ môn', 'RI-BM2'),
             self.vals(p['replace'], 'head_subject', self.subject2), 'error', 'error'),
            # Excel chặt hơn: đường ghi tự thu hồi vai khác cùng đơn vị, Excel báo lỗi.
            ('vai khác của cùng người ở cùng đơn vị', role_row(other_role.staff_code, 'Thư ký khoa', 'RI-KHOA'),
             self.vals(other_role, 'secretary_faculty', self.faculty), 'error', 'revokes'),
        ]
        for name, row, vals, expected_preview, expected_write in cases:
            with self.subTest(case=name):
                self.assertEqual(self.preview_verdict(row), expected_preview)
                self.assertEqual(self.assign_verdict(vals), expected_write)

    def test_two_conflicting_rows_in_the_file_fail_together(self):
        """Excel chặt hơn: đường ghi nhận dòng đầu rồi từ chối dòng sau; Excel báo lỗi cả hai, không đoán dòng nào đúng."""
        first, second = self.person(), self.person()
        wiz = self.preview(self.book(role_rows=[role_row(first.staff_code, 'Trưởng bộ môn', 'RI-BM1'),
                                                role_row(second.staff_code, 'Trưởng bộ môn', 'RI-BM1')]))
        self.assertEqual({line.action for line in self.role_lines(wiz).values()}, {'error'})
        try:
            with self.env.cr.savepoint():
                self.RA.with_user(self.admin2)._edu_assign(self.vals(first, 'head_subject', self.subject))
                with self.assertRaises(ValidationError):
                    with self.env.cr.savepoint():
                        self.RA.with_user(self.admin2)._edu_assign(self.vals(second, 'head_subject', self.subject))
                raise _Rollback
        except _Rollback:
            pass
