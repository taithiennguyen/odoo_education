"""Đợt 2.21 (T6): chức vụ "Chuyên viên" (P4) dành cho kiêm nhiệm chuyên viên, và quy tắc P4b.

P4: chức vụ nền `position_chuyen_vien` (gợi ý quyền "Khác", không mã QL) KHÔNG được sinh ra bất cứ thứ gì thuộc quản lý: không vai, không
quyền theo phạm vi, không Bổ nhiệm, không xuất hiện ở danh sách chức danh quản lý của Ma trận, không vào nhóm QL của thống kê VTVL,
không xếp người vào nhóm Trưởng/Phó của sơ đồ.

P4b (Thiện duyệt 16/12/2026, G5): kiêm nhiệm mới (hoặc đổi chức vụ kiêm nhiệm) chỉ nhận chức vụ KHÔNG quản lý; quyết định "Lên chức vụ"
không nhận "Chuyên viên" (chức vụ này chỉ dùng cho kiêm nhiệm, tránh `position_id` = "Chuyên viên" xuất hiện trên hồ sơ mà không có vai).
Kiêm nhiệm có từ trước (ghi bằng thao tác hệ thống/migration) không bị quét lại.
"""
from odoo.exceptions import ValidationError
from odoo.tests import tagged

from ..models.process import system_operation
from .common import sd
from .test_role_assignment import D10, RoleCase


class ChuyenVienCase(RoleCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.other = env['hr.department'].create({
            'name': 'Phòng CV T6', 'company_id': env.company.id, 'unit_type_id': env.ref('edu_hr.unit_type_phong').id})

    @property
    def chuyen_vien(self):
        return self.env.ref('edu_hr.position_chuyen_vien')

    def post_vals(self, employee, position, **extra):
        values = {'employee_id': employee.id, 'department_id': self.other.id, 'position_id': position.id,
                  'date_from': D10, 'decision_no': 'QĐ-T6-%d' % employee.id}
        values.update(extra)
        return values

    def create_post(self, employee, position, user=None, **extra):
        return self.env['edu.hr.concurrent.post'].with_user(user or self.manager).create(
            self.post_vals(employee, position, **extra))

    def business_counts(self):
        names = ('edu.hr.role.assignment', 'edu.hr.scope.grant', 'edu.hr.appointment')
        return {name: self.env[name].sudo().with_context(active_test=False).search_count([]) for name in names}


@tagged('post_install', '-at_install', 'edu_hr')
class TestChuyenVienIsNotAManagementPosition(ChuyenVienCase):

    def test_the_base_position_is_plain_and_noupdate(self):
        position = self.chuyen_vien
        self.assertEqual((position.name, position.permission_hint, position.active), ('Chuyên viên', 'khac', True))
        self.assertFalse(position.sudo().vtvl_id)
        self.assertFalse(position._edu_is_management())
        data = self.env['ir.model.data'].search([
            ('module', '=', 'edu_hr'), ('model', '=', 'edu.hr.position'), ('name', '=', 'position_chuyen_vien')])
        self.assertTrue(data.noupdate)

    def test_it_never_maps_to_a_role_in_any_unit(self):
        auto = self.env['edu.hr.scope.auto']
        for unit in (self.faculty, self.subject, self.center, self.other, self.school):
            with self.subTest(unit=unit.name):
                self.assertEqual(auto._role_for(self.chuyen_vien, unit), (None, None))
        self.assertEqual(auto._role_for(self.chuyen_vien, self.env['hr.department']), (None, None))

    def test_no_role_can_be_created_with_it(self):
        employee = self._person(self.faculty)
        before = self.business_counts()
        self.denied(lambda: self.RA.with_user(self.admin2).create({
            'employee_id': employee.id, 'position_id': self.chuyen_vien.id, 'department_id': self.faculty.id,
            'decision_no': 'QĐ-T6-A', 'date_from': D10}), ValidationError)
        self.denied(lambda: self.RA.with_user(self.admin2).create({
            'employee_id': employee.id, 'role': 'head_faculty', 'position_id': self.chuyen_vien.id,
            'department_id': self.faculty.id, 'decision_no': 'QĐ-T6-B', 'date_from': D10}), ValidationError)
        self.assertEqual(self.business_counts(), before)

    def test_the_matrix_does_not_list_it_among_the_management_positions(self):
        rows = self.env['edu.hr.role.matrix'].with_user(self.admin2).get_positions()
        self.assertNotIn(self.chuyen_vien.id, [row['id'] for row in rows])
        self.assertNotIn('Chuyên viên', [row['name'] for row in rows])

    def test_a_concurrent_post_with_it_creates_no_role_grant_or_appointment(self):
        employee = self._person(self.faculty)
        stats = self.env['edu.hr.vtvl.stats'].with_user(self.admin2)
        before_stats = {row['group']: row['positions'] for row in stats.get_stats(2027, False, False)['groups']}
        before = self.business_counts()
        post = self.create_post(employee, self.chuyen_vien)
        self.assertTrue(post.exists())
        self.assertEqual(self.business_counts(), before)                       # không vai, không quyền, không Bổ nhiệm
        self.assertFalse(employee.position_id)                                  # chức vụ chính của hồ sơ không đổi
        after_stats = {row['group']: row['positions'] for row in stats.get_stats(2027, False, False)['groups']}
        self.assertEqual(after_stats, before_stats)                             # không vào nhóm QL của thống kê VTVL
        self.assertFalse(self.grants_of(employee).filtered('active'))

    def test_the_chart_does_not_put_such_a_person_among_heads_or_deputies(self):
        employee = self._person(self.faculty)
        self.create_post(employee, self.chuyen_vien)
        branch = self.env['edu.hr.organization.chart'].with_user(self.admin2).get_branch(self.other.id)
        member = next(item for item in branch['members'] if item['id'] == employee.id)
        self.assertTrue(member['concurrent'])
        self.assertEqual(member['title'], 'Chuyên viên')
        self.assertNotIn(member['group'], ('head', 'deputy', 'secretary'))


@tagged('post_install', '-at_install', 'edu_hr')
class TestConcurrentPostsAcceptOnlyNonManagementPositions(ChuyenVienCase):

    def test_a_management_position_is_refused_for_a_new_concurrent_post(self):
        employee = self._person(self.faculty)
        for xmlid in ('position_truong_khoa', 'position_pho_khoa', 'position_hieu_truong', 'position_thu_ky_khoa'):
            with self.subTest(position=xmlid):
                self.denied(lambda: self.create_post(employee, self.env.ref('edu_hr.' + xmlid)), ValidationError)
        hinted = self.env['edu.hr.position'].create({'name': 'Chức vụ có gợi ý T6', 'permission_hint': 'truong_don_vi'})
        self.denied(lambda: self.create_post(employee, hinted), ValidationError)
        self.assertFalse(self.env['edu.hr.concurrent.post'].sudo().search([('employee_id', '=', employee.id)]))

    def test_non_management_positions_are_accepted(self):
        employee = self._person(self.faculty)
        plain = self.env['edu.hr.position'].create({'name': 'Chức vụ thường T6', 'permission_hint': 'khac'})
        self.assertTrue(self.create_post(employee, self.chuyen_vien).exists())
        self.assertTrue(self.create_post(employee, plain, department_id=self.center.id,
                                         decision_no='QĐ-T6-THƯỜNG').exists())

    def test_changing_the_position_of_an_existing_post_to_a_management_one_is_refused(self):
        employee = self._person(self.faculty)
        post = self.create_post(employee, self.chuyen_vien)
        self.denied(lambda: post.with_user(self.manager).write(
            {'position_id': self.env.ref('edu_hr.position_truong_khoa').id}), ValidationError)
        self.assertEqual(post.position_id, self.chuyen_vien)

    def test_an_older_post_with_a_management_position_stays_editable(self):
        """Kiêm nhiệm có từ trước (ghi bằng thao tác hệ thống/migration) không bị quét lại: sửa ghi chú không bị chặn."""
        employee = self._person(self.faculty)
        with system_operation(self.env):
            old = self.env['edu.hr.concurrent.post'].sudo().create(
                self.post_vals(employee, self.env.ref('edu_hr.position_truong_khoa'), date_from=sd(2025, 1, 1)))
        old.with_user(self.manager).write({'note': 'Ghi chú sau này'})
        self.assertEqual(old.note, 'Ghi chú sau này')

    def test_the_error_names_the_position_and_points_to_the_right_place(self):
        employee = self._person(self.faculty)
        with self.assertRaises(ValidationError) as caught, self.env.cr.savepoint():
            self.create_post(employee, self.env.ref('edu_hr.position_truong_khoa'))
        message = str(caught.exception)
        self.assertIn('Trưởng khoa', message)
        self.assertIn('quản lý', message)
        self.assertIn('Vai', message)


@tagged('post_install', '-at_install', 'edu_hr')
class TestPositionTransferRefusesChuyenVien(ChuyenVienCase):

    def test_up_position_decision_refuses_chuyen_vien(self):
        employee = self._person(self.faculty)
        with self.assertRaises(ValidationError) as caught, self.env.cr.savepoint():
            self.Transfer.with_user(self.manager).create({
                'employee_id': employee.id, 'effective_date': D10, 'decision_no': 'QĐ-T6-LCV',
                'transfer_type': 'position', 'position_to_id': self.chuyen_vien.id})
        self.assertIn('kiêm nhiệm', str(caught.exception))

    def test_changing_a_draft_position_decision_to_chuyen_vien_is_refused(self):
        employee = self._person(self.faculty)
        draft = self.Transfer.with_user(self.manager).create({
            'employee_id': employee.id, 'effective_date': D10, 'decision_no': 'QĐ-T6-LCV2',
            'transfer_type': 'position', 'position_to_id': self.hint['khac'].id})
        self.denied(lambda: draft.with_user(self.manager).write({'position_to_id': self.chuyen_vien.id}), ValidationError)
        self.assertEqual(draft.position_to_id, self.hint['khac'])

    def test_other_non_management_positions_still_work_for_up_position(self):
        employee = self._person(self.faculty)
        decision = self.Transfer.with_user(self.manager).create({
            'employee_id': employee.id, 'effective_date': D10, 'decision_no': 'QĐ-T6-OK',
            'transfer_type': 'position', 'position_to_id': self.hint['khac'].id})
        self.assertTrue(decision.exists())

    def test_a_unit_transfer_is_unaffected(self):
        employee = self._person(self.faculty)
        decision = self.Transfer.with_user(self.manager).create({
            'employee_id': employee.id, 'effective_date': D10, 'decision_no': 'QĐ-T6-ĐV',
            'transfer_type': 'unit', 'department_to': self.faculty2.id})
        self.assertTrue(decision.exists())
