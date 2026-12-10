"""Tab NCKH trên Trang cá nhân, phần giao diện: tour trong trình duyệt thật (kê khai, gửi duyệt, duyệt)."""
from datetime import date

from odoo import Command
from odoo.tests import tagged
from odoo.tests.common import HttpCase


class ResearchUiCase(HttpCase):
    """Dữ liệu chung cho các tour: năm học, loại hoạt động, nhân sự kê khai và Trưởng khoa (không có test riêng)."""

    @classmethod
    def setUpClass(cls):
        try:
            import websocket  # noqa: F401
        except ImportError:
            raise AssertionError(
                'Thiếu websocket-client nên tour trình duyệt sẽ bị bỏ qua âm thầm (xem test_dashboard_ui.py).') from None
        super().setUpClass()
        env = cls.env
        groups = [env.ref('base.group_user').id, env.ref('edu_hr.group_edu_hr_lecturer').id]
        cls.year = env['edu.hr.academic.year'].create({
            'name': '2026-2027', 'date_start': date(2026, 8, 22), 'date_end': date(2027, 7, 15)})
        group = env['edu.hr.research.group'].create({'name': 'Nhóm tour'})
        cls.activity = env['edu.hr.research.activity'].create({
            'group_id': group.id, 'name': 'Bài báo thử tour', 'standard_hours': 800,
            'split_method': 'main_shared', 'main_ratio': 0.3, 'main_label': 'TGC', 'member_label': 'DTG'})
        faculty = env['hr.department'].create({
            'name': 'Khoa tour', 'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        subject = env['hr.department'].create({
            'name': 'Bộ môn tour', 'unit_type_id': env.ref('edu_hr.unit_type_bo_mon').id, 'parent_id': faculty.id})
        users = env['res.users'].with_context(no_reset_password=True, tracking_disable=True)
        cls.staff_user = users.create({
            'name': 'u_research_ui', 'login': 'u_research_ui', 'email': 'u_research_ui@test.local',
            'password': 'u_research_ui', 'group_ids': [Command.set(groups)]})
        cls.head_user = users.create({
            'name': 'u_research_head', 'login': 'u_research_head', 'email': 'u_research_head@test.local',
            'password': 'u_research_head', 'group_ids': [Command.set(groups)]})
        cls.staff = env['hr.employee'].create({
            'name': 'Nhân sự kê khai tour', 'staff_code': 'RS-UI1', 'is_lecturer': True,
            'department_id': subject.id, 'user_id': cls.staff_user.id, 'work_email': cls.staff_user.email})
        env['hr.employee'].create({
            'name': 'Trưởng khoa tour', 'staff_code': 'RS-UI2', 'is_lecturer': True, 'department_id': faculty.id,
            'user_id': cls.head_user.id, 'work_email': cls.head_user.email})
        env['edu.hr.scope.grant'].create({
            'user_id': cls.head_user.id, 'role': 'head_faculty', 'department_id': faculty.id})
        env.flush_all()


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestResearchUi(ResearchUiCase):

    def test_staff_declares_and_submits(self):
        self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_research_declare',
                        login=self.staff_user.login)
        record = self.env['edu.hr.research.record'].search([('name', '=', 'Bài báo kiểm thử tour')])
        self.assertEqual((record.state, record.declarant_id, record.create_uid), ('submitted', self.staff, self.staff_user))
        self.assertAlmostEqual(record.participant_ids.counted_hours, 800)

    def test_head_approves_in_unit(self):
        service = self.env['edu.hr.research.service'].with_user(self.staff_user)
        detail = service.save_record({
            'year_id': self.year.id, 'activity_id': self.activity.id, 'name': 'Bài báo chờ trưởng khoa duyệt',
            'total_people': 1, 'participants': [{'employee_id': self.staff.id, 'role': 'main'}]})
        service.submit_record(detail['id'])
        self.env.flush_all()
        self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_research_approve',
                        login=self.head_user.login)
        record = self.env['edu.hr.research.record'].browse(detail['id'])
        self.assertEqual((record.state, record.approved_by), ('approved', self.head_user))


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestResearchSummaryUi(ResearchUiCase):
    """Thẻ tổng hợp của nhân sự và màn thống kê của Trưởng khoa (GĐ3)."""

    def _approved_with_quota(self):
        service = self.env['edu.hr.research.service'].with_user(self.staff_user)
        detail = service.save_record({
            'year_id': self.year.id, 'activity_id': self.activity.id, 'name': 'Bài báo đã duyệt cho thống kê',
            'total_people': 1, 'participants': [{'employee_id': self.staff.id, 'role': 'main'}]})
        service.submit_record(detail['id'])
        admin = self.env.ref('base.user_admin')
        self.env['edu.hr.research.service'].with_user(admin).approve_record(detail['id'])
        row = self.env['edu.hr.research.summary'].with_user(admin).search([
            ('employee_id', '=', self.staff.id), ('year_id', '=', self.year.id)])
        row.write({'quota': 500})
        self.env.flush_all()

    def test_staff_sees_own_summary_card(self):
        self._approved_with_quota()
        self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_research_summary_card',
                        login=self.staff_user.login)

    def test_head_opens_report(self):
        self._approved_with_quota()
        self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_research_report',
                        login=self.head_user.login)


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestResearchRectorUi(ResearchUiCase):
    """Hiệu trưởng chỉ thấy số liệu tổng hợp theo Khoa/Viện: không danh sách từng người, không kê khai (GĐ4)."""

    def test_rector_sees_summary_only(self):
        env = self.env
        users = env['res.users'].with_context(no_reset_password=True, tracking_disable=True)
        rector_user = users.create({
            'name': 'u_research_rector', 'login': 'u_research_rector', 'email': 'u_research_rector@test.local',
            'password': 'u_research_rector',
            'group_ids': [Command.set([env.ref('base.group_user').id, env.ref('edu_hr.group_edu_hr_lecturer').id])]})
        office = env['hr.department'].create({
            'name': 'Ban Giám hiệu tour', 'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        env['hr.employee'].create({
            'name': 'Hiệu trưởng tour', 'staff_code': 'RS-UI3', 'is_lecturer': True, 'department_id': office.id,
            'user_id': rector_user.id, 'work_email': rector_user.email})
        env['edu.hr.scope.grant'].create({'user_id': rector_user.id, 'role': 'rector'})
        service = env['edu.hr.research.service'].with_user(self.staff_user)
        detail = service.save_record({
            'year_id': self.year.id, 'activity_id': self.activity.id, 'name': 'Bài báo đã duyệt cho Hiệu trưởng xem',
            'total_people': 1, 'participants': [{'employee_id': self.staff.id, 'role': 'main'}]})
        service.submit_record(detail['id'])
        env['edu.hr.research.service'].with_user(env.ref('base.user_admin')).approve_record(detail['id'])
        env.flush_all()
        self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_research_rector_report',
                        login=rector_user.login)
