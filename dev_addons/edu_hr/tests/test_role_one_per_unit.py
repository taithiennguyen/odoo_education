"""Quy tắc "một vai quản lý mỗi người ở mỗi đơn vị" (chủ dự án chốt 15/12/2026) cho Ma trận phân quyền.

Cấp vai quản lý mới thì mọi vai quản lý KHÁC của chính người đó ở CÙNG đơn vị (kể cả dòng quyền cấp tay) tự kết thúc ở
ngày hiệu lực mới - 1, dùng số quyết định của vai mới, trong cùng một transaction. Vai ở đơn vị khác và cờ Giảng viên/
Chuyên viên không bị đụng. Mỗi test kiểm tra trạng thái thật (ngày, nhật ký, quyền), không chỉ giá trị trả về.
"""
from freezegun import freeze_time

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .common import sd, st
from .test_role_assignment import D09, D10
from .test_role_matrix_write import WriteCase

LABEL = 'Vai trò nhân sự (thu hồi do cấp vai quản lý mới cùng đơn vị)'
START = sd(2026, 12, 1)


class OneRoleCase(WriteCase):

    def workspace_roles(self, employee):
        return sorted(item['role'] for item in
                      self.env['edu.hr.scoped.profile'].with_user(employee.user_id).get_workspace())

    def audit(self, employee, label=LABEL):
        return self.env['edu.hr.audit.log'].sudo().search([
            ('employee_id', '=', employee.id), ('field_label', '=', label)])


@tagged('post_install', '-at_install', 'edu_hr')
class TestOneRolePerUnit(OneRoleCase):

    def test_head_replaces_deputy_in_the_same_unit(self):
        employee = self._person(self.faculty)
        deputy = self.assign(employee, 'deputy_faculty', date_from=START)
        self.assertEqual(self.workspace_roles(employee), ['Phó Trưởng khoa'])
        result = self.confirm(self.values(employee, 'head_unit', decision_no='QĐ-TRƯỞNG'))
        head = self.RA.browse(result['assignment_id'])
        self.assertEqual((deputy.date_to, deputy.end_decision_no, deputy.state), (D09, 'QĐ-TRƯỞNG', 'ended'))
        self.assertTrue(deputy.active)                                   # không xóa, không lưu trữ: giữ lịch sử
        self.assertEqual((head.role, head.state), ('head_faculty', 'effective'))
        self.assertEqual([item['text'] for item in result['revoked']], ['Phó Trưởng khoa · Khoa I4'])
        self.assertEqual(result['revoked'][0]['source_label'], 'ma trận')
        self.assertEqual(self.workspace_roles(employee), ['Trưởng khoa'])  # quyền của vai cũ mất thật
        self.assertEqual((deputy.grant_id.date_to, deputy.grant_id.effective_state), (D09, 'expired'))
        self.assertTrue(head.grant_id.active)
        self.assertEqual(len(self.audit(employee)), 1)
        self.assertEqual(self.RA.search_count([('employee_id', '=', employee.id), ('active', '=', True)]), 2)

    def test_deputy_replaces_head_in_the_same_unit(self):
        employee = self._person(self.faculty)
        head = self.assign(employee, 'head_faculty', date_from=START)
        result = self.confirm(self.values(employee, 'deputy_unit', decision_no='QĐ-PHÓ'))
        deputy = self.RA.browse(result['assignment_id'])
        self.assertEqual((head.date_to, head.end_decision_no, head.state), (D09, 'QĐ-PHÓ', 'ended'))
        self.assertEqual(deputy.state, 'effective')
        self.assertEqual(self.workspace_roles(employee), ['Phó Trưởng khoa'])
        self.assertEqual(head.grant_id.effective_state, 'expired')
        # Chức vụ trên hồ sơ theo vai đang hiệu lực, không còn Trưởng khoa.
        self.assertEqual(employee.position_id.name, 'Phó Trưởng khoa')

    def test_secretary_is_a_management_role_and_is_swapped_too(self):
        employee = self._person(self.faculty)
        deputy = self.assign(employee, 'deputy_faculty', date_from=START)
        result = self.confirm(self.values(employee, 'secretary_faculty', decision_no='QĐ-TKK'))
        self.assertEqual(deputy.state, 'ended')
        self.assertEqual(self.RA.browse(result['assignment_id']).role, 'secretary_faculty')
        secretary = self.RA.browse(result['assignment_id'])
        # Chiều ngược lại: Phó thay Thư ký khoa.
        self.confirm(self.values(employee, 'deputy_unit', decision_no='QĐ-PHÓ-LẠI', date_from=str(sd(2026, 12, 12))))
        self.assertEqual(secretary.date_to, sd(2026, 12, 11))            # hết đúng ngày 11, vai Phó thay từ ngày 12

    def test_the_form_lists_what_will_end_before_anything_is_saved(self):
        employee = self._person(self.faculty)
        deputy = self.assign(employee, 'deputy_faculty', date_from=START)
        before = self.count()
        data = self.Matrix.with_user(self.admin2).prepare_assign(employee.id, 'head_unit', self.faculty.id)
        self.assertEqual([item['text'] for item in data['revocations']], ['Phó Trưởng khoa · Khoa I4'])
        self.assertEqual((data['revocations'][0]['kind'], data['revocations'][0]['source_label']), ('assignment', 'ma trận'))
        self.assertEqual(self.count(), before)
        self.assertFalse(deputy.date_to)                                  # xem trước không ghi gì
        # Cột khác/đơn vị khác không có gì để thu hồi.
        other = self.Matrix.with_user(self.admin2).prepare_assign(employee.id, 'head_unit', self.faculty2.id)
        self.assertEqual(other['revocations'], [])

    def test_the_preview_follows_the_effective_date(self):
        employee = self._person(self.faculty)
        self.assign(employee, 'deputy_faculty', date_from=START, date_to=sd(2026, 12, 15), end_decision_no='QĐ-HẾT')
        matrix = self.Matrix.with_user(self.admin2)
        early = matrix.prepare_assign(employee.id, 'head_unit', self.faculty.id, str(D10))
        late = matrix.prepare_assign(employee.id, 'head_unit', self.faculty.id, str(sd(2026, 12, 20)))
        self.assertEqual(len(early['revocations']), 1)
        self.assertEqual(late['revocations'], [])                         # vai cũ đã hết hạn trước ngày đó
        self.denied(lambda: matrix.prepare_assign(employee.id, 'head_unit', self.faculty.id, '10/12/2026'), UserError)

    def test_roles_in_other_units_are_never_touched(self):
        employee = self._person(self.faculty)
        elsewhere = self.assign(employee, 'deputy_faculty', unit=self.faculty2, date_from=START)
        subject = self.assign(employee, 'head_subject', unit=self.subject, date_from=START)
        center = self.assign(employee, 'head_center', unit=self.center, date_from=START)
        manual = self.Grant.create({'user_id': employee.user_id.id, 'role': 'deputy_faculty',
                                    'department_id': self.faculty2.id, 'date_from': START})
        result = self.confirm(self.values(employee, 'head_unit', unit=self.faculty))
        self.assertEqual(result['revoked'], [])
        for rec in (elsewhere, subject, center):
            self.assertEqual((rec.active, rec.date_to, rec.state), (True, False, 'effective'))
            self.assertTrue(rec.grant_id.active)
            self.assertFalse(rec.grant_id.date_to)
        self.assertEqual((manual.active, manual.date_to), (True, False))
        self.assertEqual(len(self.audit(employee)), 0)

    def test_the_specialist_flags_and_posts_are_never_touched(self):
        employee = self._person(self.faculty, is_staff=True)
        self.assign(employee, 'deputy_faculty', date_from=START)
        self.confirm(self.values(employee, 'head_unit'))
        employee.invalidate_recordset()
        self.assertTrue(employee.is_lecturer and employee.is_staff)
        self.assertEqual(employee.work_status, 'active')

    def test_a_hand_made_grant_in_the_same_unit_ends_too_with_its_source_named(self):
        employee = self._person(self.faculty)
        manual = self.Grant.create({'user_id': employee.user_id.id, 'role': 'deputy_faculty',
                                    'department_id': self.faculty.id, 'date_from': START})
        data = self.Matrix.with_user(self.admin2).prepare_assign(employee.id, 'head_unit', self.faculty.id)
        self.assertEqual([(i['kind'], i['source_label'], i['text']) for i in data['revocations']],
                         [('grant', 'cấp tay', 'Phó Trưởng khoa · Khoa I4')])
        result = self.confirm(self.values(employee, 'head_unit', decision_no='QĐ-CẤP-TAY'))
        self.assertEqual([(i['kind'], i['source_label']) for i in result['revoked']], [('grant', 'cấp tay')])
        self.assertEqual((manual.active, manual.date_to, manual.effective_state), (True, D09, 'expired'))
        rows = self.audit(employee)
        self.assertEqual(len(rows), 1)
        self.assertIn('cấp tay', rows.old_value)
        self.assertIn('QĐ-CẤP-TAY', rows.new_value)
        self.assertEqual(self.workspace_roles(employee), ['Trưởng khoa'])

    def test_a_role_linked_to_a_hand_grant_ends_both(self):
        employee = self._person(self.faculty)
        manual = self.Grant.create({'user_id': employee.user_id.id, 'role': 'deputy_faculty',
                                    'department_id': self.faculty.id, 'date_from': START})
        linked = self.assign(employee, 'deputy_faculty', date_from=START)
        self.assertEqual((linked.grant_id, linked.grant_created), (manual, False))
        result = self.confirm(self.values(employee, 'head_unit'))
        self.assertEqual(linked.state, 'ended')
        self.assertEqual(manual.date_to, D09)                              # dòng cấp tay cũ cũng bị kết thúc
        self.assertEqual(len(result['revoked']), 2)                        # vai + dòng cấp tay đang liên kết

    def test_a_hand_grant_of_another_role_in_another_unit_stays(self):
        employee = self._person(self.faculty)
        manual = self.Grant.create({'user_id': employee.user_id.id, 'role': 'head_center',
                                    'department_id': self.center.id, 'date_from': START})
        self.confirm(self.values(employee, 'head_unit'))
        self.assertEqual((manual.active, manual.date_to), (True, False))

    def test_the_old_role_ends_exactly_the_day_before(self):
        employee = self._person(self.faculty)
        deputy = self.assign(employee, 'deputy_faculty', date_from=START)
        new_day = sd(2026, 12, 14)
        result = self.confirm(self.values(employee, 'head_unit', date_from=str(new_day), decision_no='QĐ-NGÀY'))
        head = self.RA.browse(result['assignment_id'])
        self.assertEqual(deputy.date_to, sd(2026, 12, 13))
        with freeze_time(st('2026-12-13 03:00:00')):                       # còn hiệu lực đến hết ngày 13
            deputy.invalidate_recordset(); head.invalidate_recordset()
            self.assertEqual((deputy.state, head.state), ('effective', 'pending'))
            self.assertEqual(deputy.grant_id.effective_state, 'effective')
        with freeze_time(st('2026-12-14 03:00:00')):                       # ngày 14: vai mới thay hoàn toàn
            deputy.invalidate_recordset(); head.invalidate_recordset()
            deputy.grant_id.invalidate_recordset(); head.grant_id.invalidate_recordset()
            self.assertEqual((deputy.state, head.state), ('ended', 'effective'))
            self.assertEqual((deputy.grant_id.effective_state, head.grant_id.effective_state), ('expired', 'effective'))

    def test_a_role_that_starts_on_or_after_the_new_day_is_archived_not_deleted(self):
        employee = self._person(self.faculty)
        same_day = self.assign(employee, 'deputy_faculty', date_from=D10)
        self.confirm(self.values(employee, 'head_unit'))
        self.assertTrue(same_day.exists())
        self.assertFalse(same_day.active)                                   # không thể kết thúc trước ngày bắt đầu
        self.assertFalse(same_day.grant_id.active)

    def test_failure_rolls_everything_back(self):
        employee = self._person(self.faculty)
        deputy = self.assign(employee, 'deputy_faculty', date_from=START)
        before = self.count()
        # Ngày kết thúc trước ngày bắt đầu: vai mới bị từ chối SAU bước thu hồi, vai cũ phải còn nguyên.
        self.denied(lambda: self.confirm(self.values(employee, 'head_unit', date_to=str(D09), end_decision_no='QĐ-X')),
                    ValidationError)
        self.assertEqual((deputy.date_to, deputy.state, deputy.grant_id.date_to), (False, 'effective', False))
        self.assertEqual(self.count(), before)
        self.assertEqual(len(self.audit(employee)), 0)

    def test_the_same_role_twice_is_still_refused_and_the_existing_one_stays(self):
        employee = self._person(self.faculty)
        head = self.assign(employee, 'head_faculty', date_from=START)
        self.assertEqual(self.confirm(self.values(employee, 'head_unit'))['status'], 'conflict')    # chính mình đang giữ
        self.denied(lambda: self.confirm(self.values(employee, 'head_unit', replace=True)), ValidationError)
        self.assertEqual((head.date_to, head.state), (False, 'effective'))

    def test_replacing_a_person_and_swapping_ones_own_role_happen_together(self):
        old_head = self._person(self.faculty)
        old = self.assign(old_head, 'head_faculty', date_from=START)
        newcomer = self._person(self.faculty)
        deputy = self.assign(newcomer, 'deputy_faculty', date_from=START)
        data = self.Matrix.with_user(self.admin2).prepare_assign(newcomer.id, 'head_unit', self.faculty.id)
        self.assertEqual(len(data['holders']), 1)
        self.assertEqual(len(data['revocations']), 1)
        result = self.confirm(self.values(newcomer, 'head_unit', replace=True, decision_no='QĐ-ĐỒNG-THỜI'))
        new = self.RA.browse(result['assignment_id'])
        self.assertEqual((old.date_to, old.replaced_by_id), (D09, new))
        self.assertEqual((deputy.date_to, deputy.end_decision_no), (D09, 'QĐ-ĐỒNG-THỜI'))
        self.assertEqual(new.state, 'effective')

    def test_a_school_role_swap_leaves_unit_roles_alone(self):
        employee = self._person(self.faculty)
        rector = self.assign(employee, 'vice_rector', date_from=START)
        unit_role = self.assign(employee, 'deputy_faculty', date_from=START)
        result = self.confirm(self.values(employee, 'rector', decision_no='QĐ-HT'))
        self.assertEqual((rector.state, rector.date_to), ('ended', D09))
        self.assertEqual((unit_role.state, unit_role.date_to), ('effective', False))
        self.assertEqual([item['text'] for item in result['revoked']], ['Phó Hiệu trưởng · toàn trường'])

    def test_a_role_from_a_transfer_is_ended_and_named_as_such(self):
        employee = self._person(self.faculty)
        auto = self.assign(employee, 'deputy_faculty', date_from=START, source='transfer')
        data = self.Matrix.with_user(self.admin2).prepare_assign(employee.id, 'head_unit', self.faculty.id)
        self.assertEqual(data['revocations'][0]['source_label'], 'điều chuyển')
        self.confirm(self.values(employee, 'head_unit'))
        self.assertEqual(auto.state, 'ended')

    def test_only_the_hr_admin_can_use_the_service_and_nothing_changes_for_others(self):
        employee = self._person(self.faculty)
        deputy = self.assign(employee, 'deputy_faculty', date_from=START)
        for user in (self.manager, self.plain, employee.user_id, self.system_only):
            with self.subTest(user=user.login):
                self.denied(lambda: self.RA.with_user(user)._edu_assign(self.vals(employee, 'head_faculty')),
                            AccessError)
                self.denied(lambda: self.Matrix.with_user(user).prepare_assign(employee.id, 'head_unit', self.faculty.id))
                self.denied(lambda: self.Matrix.with_user(user).confirm_assign(self.values(employee, 'head_unit')))
        self.assertEqual((deputy.date_to, deputy.state), (False, 'effective'))
