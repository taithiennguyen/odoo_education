"""Yêu cầu v2 mục 4.4 (VTVL và bậc nghề nghiệp, đặt tên riêng):

- Bổ nhiệm một chức vụ quản lý (vai quản lý) KHÔNG tự nâng bậc và KHÔNG đổi VTVL của người đó.
- Kết thúc chức vụ quản lý (bỏ tick, thay người, thu hồi do vai mới cùng đơn vị) KHÔNG làm mất VTVL hay bậc.

VTVL chuyên môn/hỗ trợ và bậc là dữ liệu hồ sơ; vai quản lý là `edu.hr.role.assignment`. Hai thứ độc lập.
"""
from odoo.tests import tagged

from .test_role_assignment import D09, D10, D11
from .test_role_matrix import MatrixCase


class KeepCase(MatrixCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.cm76 = cls.env.ref('edu_hr.vtvl_cm76')
        cls.ht46 = cls.env.ref('edu_hr.vtvl_ht46')
        cls.grade = {level: cls.env.ref('edu_hr.grade_%d' % level) for level in range(1, 6)}
        # Chức danh "Giảng viên chính" sẽ GỢI Ý bậc 4 cho CM76: bậc đang có là 3, nên nếu hệ thống tự nâng bậc khi bổ nhiệm
        # thì kết quả sẽ khác 3 và test báo đỏ.
        cls.job = cls.env['hr.job'].search([('name', '=', 'Giảng viên chính')], limit=1) or \
            cls.env['hr.job'].create({'name': 'Giảng viên chính'})

    @classmethod
    def lecturer(cls, vtvl=None, grade=None):
        employee = cls._person(cls.faculty)
        employee.write({'job_id': cls.job.id})
        if vtvl:
            employee.write({'vtvl_id': vtvl.id, 'grade_id': grade.id if grade else False})
        return employee

    def snapshot(self, employee):
        """(VTVL, bậc, số dòng nhật ký đổi VTVL/bậc, số quyết định Xếp bậc): bốn thứ này không được đổi chỉ vì vai quản lý đổi."""
        employee.invalidate_recordset()
        logs = self.env['edu.hr.audit.log'].sudo().search_count([
            ('employee_id', '=', employee.id), ('field_name', 'in', ['vtvl_id', 'grade_id', 'version.vtvl_id', 'version.grade_id'])])
        decisions = self.env['edu.hr.grade.decision'].sudo().search_count([('employee_id', '=', employee.id)])
        return employee.vtvl_id, employee.grade_id, logs, decisions


@tagged('post_install', '-at_install', 'edu_hr')
class TestManagementRoleKeepsVtvlAndGrade(KeepCase):

    def test_appointing_a_management_role_does_not_raise_or_change_the_vtvl_or_the_grade(self):
        person = self.lecturer(self.cm76, self.grade[3])
        before = self.snapshot(person)
        self.assertEqual(before[:2], (self.cm76, self.grade[3]))
        record = self.assign(person, 'head_faculty', date_from=D10)             # bổ nhiệm Trưởng khoa (QL31)
        self.assertEqual(record.state, 'effective')
        self.assertEqual(self.snapshot(person), before, 'bổ nhiệm Trưởng khoa không được đổi VTVL, bậc, nhật ký hay Xếp bậc')

    def test_ticking_a_role_in_the_matrix_and_a_manual_appointment_change_neither_vtvl_nor_grade(self):
        person = self.lecturer(self.ht46, self.grade[2])
        before = self.snapshot(person)
        result = self.Matrix.with_user(self.admin2).confirm_assign({
            'employee_id': person.id, 'column': 'deputy_unit', 'unit_id': self.faculty.id,
            'decision_no': 'QĐ-GIỮ-VTVL', 'date_from': str(D10)})
        self.assertEqual(result['status'], 'ok')
        self.env['edu.hr.appointment'].with_user(self.manager).create({
            'employee_id': person.id, 'department_id': self.faculty.id, 'position_id': self.pos_head_faculty.id,
            'date_from': D10, 'decision_no': 'QĐ-TAY-GIỮ'})
        self.assertEqual(self.snapshot(person), before)

    def test_a_person_without_vtvl_does_not_get_one_from_a_management_role(self):
        person = self.lecturer()
        self.assertEqual(self.snapshot(person)[:2], (self.env['edu.hr.vtvl'], self.env['edu.hr.grade']))
        self.assign(person, 'head_faculty', date_from=D10)
        after = self.snapshot(person)
        self.assertFalse(after[0] or after[1], 'vai quản lý (QL31) không được gán VTVL hay bậc thay cho người chưa có')

    def test_the_management_vtvl_code_is_shown_but_never_stored_as_the_persons_vtvl(self):
        person = self.lecturer(self.cm76, self.grade[4])
        record = self.assign(person, 'head_faculty', date_from=D10)
        self.assertEqual(record.vtvl_code, 'QL31')
        self.assertEqual(person.vtvl_id.code, 'CM76')
        self.assertEqual(person.vtvl_id.vtvl_group, 'CM')


@tagged('post_install', '-at_install', 'edu_hr')
class TestEndingAManagementRoleKeepsVtvlAndGrade(KeepCase):

    def test_unticking_a_role_keeps_the_vtvl_and_the_grade(self):
        person = self.lecturer(self.cm76, self.grade[4])
        record = self.assign(person, 'head_faculty', date_from=D09)
        before = self.snapshot(person)
        self.Matrix.with_user(self.admin2).confirm_end(record.id, str(D10), 'QĐ-MIỄN-NHIỆM-GIỮ')
        self.assertEqual(record.date_to, D10)
        self.assertEqual(self.snapshot(person), before, 'bỏ tick vai quản lý không được làm mất VTVL/bậc')
        self.assertEqual((person.vtvl_id, person.grade_id), (self.cm76, self.grade[4]))

    def test_being_replaced_as_head_keeps_the_old_holders_vtvl_and_grade(self):
        old = self.lecturer(self.cm76, self.grade[5])
        new = self.lecturer(self.cm76, self.grade[3])
        self.assign(old, 'head_faculty', date_from=D09)
        before_old, before_new = self.snapshot(old), self.snapshot(new)
        self.Matrix.with_user(self.admin2).confirm_assign({
            'employee_id': new.id, 'column': 'head_unit', 'unit_id': self.faculty.id,
            'decision_no': 'QĐ-THAY-GIỮ', 'date_from': str(D11), 'replace': True})
        ended = self.RA.search([('employee_id', '=', old.id), ('role', '=', 'head_faculty')])
        self.assertEqual(ended.date_to, D10, 'người cũ đã kết thúc vai')
        self.assertEqual(self.snapshot(old), before_old)
        self.assertEqual(self.snapshot(new), before_new, 'người mới nhận chức cũng không bị đổi VTVL/bậc')

    def test_a_role_revoked_by_a_new_role_in_the_same_unit_keeps_the_vtvl_and_the_grade(self):
        person = self.lecturer(self.ht46, self.grade[3])
        deputy = self.assign(person, 'deputy_faculty', date_from=D09)
        before = self.snapshot(person)
        self.Matrix.with_user(self.admin2).confirm_assign({
            'employee_id': person.id, 'column': 'head_unit', 'unit_id': self.faculty.id,
            'decision_no': 'QĐ-LÊN-TRƯỞNG', 'date_from': str(D11)})
        deputy.invalidate_recordset()
        self.assertEqual(deputy.date_to, D10, 'vai Phó cũ tự kết thúc theo quy tắc một vai mỗi đơn vị')
        self.assertEqual(self.snapshot(person), before)

    def test_ending_every_role_of_a_person_leaves_the_profile_intact(self):
        person = self.lecturer(self.cm76, self.grade[5])
        first = self.assign(person, 'head_faculty', date_from=D09)
        second = self.assign(person, 'deputy_faculty', unit=self.faculty2, date_from=D09)
        before = self.snapshot(person)
        for record in (first, second):
            self.Matrix.with_user(self.admin2).confirm_end(record.id, str(D10), 'QĐ-HẾT-%d' % record.id)
        self.assertEqual(self.snapshot(person), before)
        self.assertEqual((person.vtvl_id.code, person.grade_id.level), ('CM76', 5))
