"""B4 – Sơ đồ tổ chức đồng bộ với Vai trò nhân sự (không còn nhận dạng theo chữ của tên chức vụ).

Đợt 2.21 (T8, P3b): nhóm và nhãn của một thành viên chỉ có hai nguồn: 1) Vai trò nhân sự đang hiệu lực tại đơn vị (hoặc vai toàn
trường); 2) Loại nhân sự (cờ Giảng viên / Chuyên viên). Chức vụ trong danh mục KHÔNG còn quyết định nhóm (nhánh dự phòng theo mã QL
và gợi ý quyền đã bỏ). Người giữ vai tại một đơn vị hiện trong đơn vị đó dù đơn vị công tác chính ở nơi khác. Mỗi test đọc kết quả
thật từ `get_branch`.
"""
from unittest.mock import patch

from odoo.tests import tagged

from .common import sd
from .test_role_assignment import D09, D10, D11, RoleCase


class ChartRoleCase(RoleCase):

    def member(self, employee, unit=None):
        unit = unit or self.faculty
        chart = self.env['edu.hr.organization.chart'].with_user(self.admin2)
        found = [m for m in chart.get_branch(unit.id)['members'] if m['id'] == employee.id]
        self.assertEqual(len(found), 1, found)
        return found[0]

    def group_of(self, employee, unit=None):
        return self.member(employee, unit)['group']

    def listed(self, employee, unit):
        chart = self.env['edu.hr.organization.chart'].with_user(self.admin2)
        return employee.id in [m['id'] for m in chart.get_branch(unit.id)['members']]


@tagged('post_install', '-at_install', 'edu_hr')
class TestChartFollowsRoleAssignments(ChartRoleCase):

    def test_an_assignment_makes_the_member_head_deputy_or_secretary(self):
        for role, expected in (('head_faculty', 'head'), ('deputy_faculty', 'deputy'), ('secretary_faculty', 'secretary')):
            with self.subTest(role=role):
                person = self._person(self.faculty)
                self.assertEqual(self.group_of(person), 'lecturer')
                self.assign(person, role)
                self.assertEqual(self.group_of(person), expected)

    def test_a_person_without_an_account_is_still_listed_as_the_holder(self):
        person = self._person(self.faculty, with_user=False)
        self.assign(person, 'head_faculty')
        self.assertFalse(person.user_id)
        self.assertEqual(self.group_of(person), 'head')

    def test_the_assignment_decides_not_the_catalog_position(self):
        person = self._person(self.faculty)
        person.sudo().position_id = self.env.ref('edu_hr.position_pho_khoa')           # chức vụ Phó ghi tay, chưa có vai
        self.assertEqual(self.group_of(person), 'lecturer')                              # T8: không còn theo danh mục
        self.assign(person, 'head_faculty')
        person.sudo().position_id = self.env.ref('edu_hr.position_pho_khoa')
        self.assertEqual(self.group_of(person), 'head')                                  # có vai: theo vai
        self.assertEqual(self.member(person)['title'], 'Trưởng khoa')                    # nhãn theo vai, không theo chức vụ ghi tay

    def test_a_role_not_yet_started_or_already_ended_does_not_count(self):
        future = self._person(self.faculty)
        self.assign(future, 'head_faculty', date_from=D11)
        self.assertEqual(self.group_of(future), 'lecturer')
        past = self._person(self.faculty)
        record = self.assign(past, 'deputy_faculty', date_from=sd(2026, 12, 1))
        self.RA.browse(record.id).action_end(D09, 'QĐ-HẾT-B4')
        self.assertEqual(self.group_of(past), 'lecturer')

    def test_a_cancelled_role_is_gone_from_the_chart(self):
        person = self._person(self.faculty)
        record = self.assign(person, 'head_faculty')
        self.assertEqual(self.group_of(person), 'head')
        record.action_cancel_mistaken('Nhập nhầm')
        self.assertEqual(self.group_of(person), 'lecturer')

    def test_a_role_in_another_unit_does_not_make_the_member_head_here(self):
        person = self._person(self.faculty)
        self.assign(person, 'head_center', unit=self.center)
        self.assertEqual(self.group_of(person), 'lecturer')

    def test_a_school_wide_role_applies_in_the_unit_the_person_belongs_to(self):
        rector, vice = self._person(self.faculty), self._person(self.faculty)
        self.assign(rector, 'rector')
        self.assign(vice, 'vice_rector')
        self.assertEqual((self.group_of(rector), self.group_of(vice)), ('head', 'deputy'))

    def test_the_highest_of_several_roles_in_a_unit_wins(self):
        person = self._person(self.faculty)
        self.assign(person, 'secretary_faculty')
        self.assign(person, 'deputy_faculty', decision_no='QĐ-PHÓ-B4')                    # cùng đơn vị: vai trước bị thu hồi
        self.assertEqual(self.group_of(person), 'deputy')

    def test_a_hand_made_grant_alone_does_not_change_the_chart(self):
        person = self._person(self.faculty)
        self.Grant.create({'user_id': person.user_id.id, 'role': 'head_faculty',
                           'department_id': self.faculty.id, 'date_from': D09})
        self.assertEqual(self.group_of(person), 'lecturer')                              # nguồn duy nhất là Vai trò nhân sự

    def test_a_title_that_only_looks_like_a_manager_is_no_longer_recognised(self):
        Position = self.env['edu.hr.position']
        for name in ('Trưởng khoa (tên lạ)', 'Phó trưởng bộ môn mới', 'Hiệu trưởng danh dự'):
            with self.subTest(name=name):
                person = self._person(self.faculty)
                person.sudo().position_id = Position.create({'name': name})
                self.assertEqual(self.group_of(person), 'lecturer')

    def test_a_catalog_position_without_a_role_does_not_decide(self):
        head = self._person(self.faculty)
        head.sudo().position_id = self.env.ref('edu_hr.position_truong_bo_mon')
        deputy = self._person(self.faculty, is_lecturer=False, is_staff=True)
        deputy.sudo().position_id = self.env.ref('edu_hr.position_pho_bo_mon')
        self.assertEqual((self.group_of(head), self.group_of(deputy)), ('lecturer', 'staff'))
        self.assertEqual((self.member(head)['title'], self.member(deputy)['title']), ('Giảng viên', 'Chuyên viên'))

    def test_without_a_role_the_flags_decide(self):
        lecturer = self._person(self.faculty)
        staff = self._person(self.faculty, is_lecturer=False, is_staff=True)
        self.assertEqual((self.group_of(lecturer), self.group_of(staff)), ('lecturer', 'staff'))


@tagged('post_install', '-at_install', 'edu_hr')
class TestChartListsRoleHoldersWhereTheyHoldTheRole(ChartRoleCase):
    """P3b (Đợt 2.21): vai gắn với đơn vị giữ chức; nhãn theo vai, không có vai thì theo công việc/Loại nhân sự."""

    def test_a_holder_whose_main_unit_is_elsewhere_is_listed_in_the_unit_of_the_role(self):
        person = self._person(self.faculty)                                             # đơn vị công tác chính là khoa
        self.assertFalse(self.listed(person, self.center))
        self.assign(person, 'head_center', unit=self.center)
        member = self.member(person, self.center)
        self.assertEqual((member['group'], member['title'], member['concurrent']), ('head', 'Giám đốc Trung tâm', False))
        self.assertEqual(self.member(person)['group'], 'lecturer')                       # ở khoa vẫn là giảng viên bình thường
        self.assertFalse(self.listed(person, self.faculty2))

    def test_in_the_main_unit_a_role_elsewhere_does_not_rename_the_member(self):
        person = self._person(self.faculty)
        self.assign(person, 'head_center', unit=self.center)
        person.sudo().write({'job_id': self.env['hr.job'].create({'name': 'Giảng viên chính T8'}).id})
        self.assertEqual(self.member(person)['title'], 'Giảng viên chính T8')            # công việc, không phải chức danh của vai ở nơi khác
        person.sudo().write({'job_id': False})
        self.assertEqual(self.member(person)['title'], 'Giảng viên')

    def test_the_label_without_a_role_follows_the_job_then_the_staff_type(self):
        job = self.env['hr.job'].create({'name': 'Chuyên viên chính T8'})
        lecturer = self._person(self.faculty)
        staff = self._person(self.faculty, is_lecturer=False, is_staff=True)
        both = self._person(self.faculty, is_staff=True)
        with_job = self._person(self.faculty, job_id=job.id)
        self.assertEqual([self.member(rec)['title'] for rec in (lecturer, staff, both, with_job)],
                         ['Giảng viên', 'Chuyên viên', 'Giảng viên kiêm chuyên viên', 'Chuyên viên chính T8'])

    def test_a_school_wide_role_lists_the_holder_only_in_the_main_unit(self):
        rector = self._person(self.faculty)
        self.assign(rector, 'rector')
        member = self.member(rector)
        self.assertEqual((member['group'], member['title']), ('head', 'Hiệu trưởng'))
        self.assertFalse(self.listed(rector, self.faculty2))
        self.assertFalse(self.listed(rector, self.center))

    def test_a_role_not_yet_started_or_ended_lists_nobody_in_the_unit(self):
        future = self._person(self.faculty)
        self.assign(future, 'head_center', unit=self.center, date_from=D11)
        self.assertFalse(self.listed(future, self.center))
        past = self._person(self.faculty)
        record = self.assign(past, 'deputy_center', unit=self.center, date_from=sd(2026, 12, 1))
        self.assertTrue(self.listed(past, self.center))
        record.with_user(self.admin2).action_end(D09, 'QĐ-HẾT-P3B')
        self.assertFalse(self.listed(past, self.center))

    def test_a_holder_without_an_account_is_listed_and_not_twice(self):
        person = self._person(self.faculty, with_user=False)
        self.assign(person, 'head_center', unit=self.center)
        self.assign(person, 'deputy_faculty', unit=self.faculty)
        chart = self.env['edu.hr.organization.chart'].with_user(self.admin2)
        in_center = [m for m in chart.get_branch(self.center.id)['members'] if m['id'] == person.id]
        in_faculty = [m for m in chart.get_branch(self.faculty.id)['members'] if m['id'] == person.id]
        self.assertEqual([(m['group'], m['title']) for m in in_center], [('head', 'Giám đốc Trung tâm')])
        self.assertEqual([(m['group'], m['title']) for m in in_faculty], [('deputy', 'Phó Trưởng khoa')])

    def test_a_concurrent_member_who_also_holds_a_role_there_is_listed_once_with_the_role(self):
        person = self._person(self.faculty)
        self.env['edu.hr.concurrent.post'].with_user(self.manager).create({
            'employee_id': person.id, 'department_id': self.center.id, 'date_from': D10,
            'position_id': self.env.ref('edu_hr.position_chuyen_vien').id, 'decision_no': 'QĐ-P3B-KN'})
        self.assertEqual(self.member(person, self.center)['title'], 'Chuyên viên')
        self.assign(person, 'head_center', unit=self.center)
        member = self.member(person, self.center)                                         # đúng một dòng (member() kiểm)
        self.assertEqual((member['group'], member['title']), ('head', 'Giám đốc Trung tâm'))

    def test_the_profile_of_a_holder_opens_in_the_unit_of_the_role(self):
        person = self._person(self.faculty)
        self.assign(person, 'head_center', unit=self.center)
        chart = self.env['edu.hr.organization.chart'].with_user(self.admin2)
        profile = chart.get_member_profile(self.center.id, person.id)
        self.assertEqual(profile['title'], 'Giám đốc Trung tâm')
        self.denied(lambda: chart.get_member_profile(self.faculty2.id, person.id))      # đơn vị không liên quan: không mở được


@tagged('post_install', '-at_install', 'edu_hr')
class TestChartRoleQueries(ChartRoleCase):

    def count_role_searches(self, unit):
        calls = []
        original = type(self.RA).search

        def spy(model, *args, **kwargs):
            if model._name == 'edu.hr.role.assignment':
                calls.append(len(args))
            return original(model, *args, **kwargs)

        chart = self.env['edu.hr.organization.chart'].with_user(self.admin2)
        with patch.object(type(self.RA), 'search', spy):
            chart.get_branch(unit.id)
        return len(calls)

    def test_the_branch_reads_roles_in_one_batch_whatever_the_number_of_members(self):
        self.assertEqual(self.count_role_searches(self.faculty), 1)
        for _ in range(6):
            self.assign(self._person(self.faculty), 'deputy_faculty')
        self.assertEqual(self.count_role_searches(self.faculty), 1)                      # không tăng theo số người

    def test_an_empty_unit_still_reads_the_roles_of_the_unit_in_one_batch(self):
        """P3b: đơn vị chưa có ai công tác vẫn có thể có người giữ vai ở đó, nên luôn đọc vai đúng một lần (không theo số người)."""
        empty = self.env['hr.department'].create({'name': 'Khoa trống B4', 'company_id': self.env.company.id,
                                                  'unit_type_id': self.env.ref('edu_hr.unit_type_khoa').id})
        self.assertEqual(self.count_role_searches(empty), 1)
