"""Tab KPIs trên Trang cá nhân, phần giao diện (GĐ6a): tour trong trình duyệt thật.

Nhân sự tự đánh giá và gửi; Trưởng khoa đánh giá, trả lại; xem báo cáo trong khoa; Hiệu trưởng chỉ thấy số liệu tổng hợp.
"""
from datetime import date

from odoo import Command
from odoo.tests import tagged
from odoo.tests.common import HttpCase


class KpiUiCase(HttpCase):

    @classmethod
    def setUpClass(cls):
        try:
            import websocket  # noqa: F401
        except ImportError:
            raise AssertionError(
                'Thiếu websocket-client nên tour trình duyệt sẽ bị bỏ qua âm thầm (xem test_dashboard_ui.py).') from None
        super().setUpClass()
        env = cls.env
        cls.admin = env.ref('base.user_admin')
        groups = [env.ref('base.group_user').id, env.ref('edu_hr.group_edu_hr_lecturer').id]
        cls.year = env['edu.hr.academic.year'].create({
            'name': '2026-2027', 'date_start': date(2026, 8, 22), 'date_end': date(2027, 7, 15)})
        faculty = env['hr.department'].create({
            'name': 'Khoa tour KPI', 'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        subject = env['hr.department'].create({
            'name': 'Bộ môn tour KPI', 'unit_type_id': env.ref('edu_hr.unit_type_bo_mon').id, 'parent_id': faculty.id})
        office = env['hr.department'].create({
            'name': 'Ban Giám hiệu tour KPI', 'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        users = env['res.users'].with_context(no_reset_password=True, tracking_disable=True)

        def make_user(login):
            return users.create({
                'name': login, 'login': login, 'email': '%s@test.local' % login, 'password': login,
                'group_ids': [Command.set(groups)]})
        cls.staff_user = make_user('u_kpi_staff')
        cls.head_user = make_user('u_kpi_head')
        cls.rector_user = make_user('u_kpi_rector')
        cls.other_user = make_user('u_kpi_other')
        employees = env['hr.employee']
        cls.staff = employees.create({
            'name': 'Nhân sự KPI tour', 'staff_code': 'KP-UI1', 'is_lecturer': True, 'department_id': subject.id,
            'user_id': cls.staff_user.id, 'work_email': cls.staff_user.email})
        cls.other = employees.create({
            'name': 'Nhân sự khác KPI', 'staff_code': 'KP-UI4', 'is_lecturer': True, 'department_id': subject.id,
            'user_id': cls.other_user.id, 'work_email': cls.other_user.email})
        employees.create({
            'name': 'Trưởng khoa KPI tour', 'staff_code': 'KP-UI2', 'is_lecturer': True, 'department_id': faculty.id,
            'user_id': cls.head_user.id, 'work_email': cls.head_user.email})
        employees.create({
            'name': 'Hiệu trưởng KPI tour', 'staff_code': 'KP-UI3', 'is_lecturer': True, 'department_id': office.id,
            'user_id': cls.rector_user.id, 'work_email': cls.rector_user.email})
        grants = env['edu.hr.scope.grant']
        grants.create({'user_id': cls.head_user.id, 'role': 'head_faculty', 'department_id': faculty.id})
        grants.create({'user_id': cls.rector_user.id, 'role': 'rector'})
        template = env['edu.hr.kpi.template'].with_user(cls.admin).create({
            'name': 'KPI Giảng viên tour', 'staff_group': 'lecturer',
            'band_ids': [Command.create({'name': name, 'score_from': low, 'score_to': high})
                         for name, low, high in (('Xuất sắc', 90, 100), ('Tốt', 70, 89.99), ('Đạt', 50, 69.99),
                                                 ('Chưa đạt', 0, 49.99))],
            'criterion_ids': [
                Command.create({'code': 'GD', 'name': 'Hướng dẫn đề tài', 'weight': 60, 'measure': 'count',
                                'target': 2.0, 'source': 'manual', 'sequence': 10}),
                Command.create({'code': 'KL', 'name': 'Chấp hành quy chế', 'weight': 40, 'measure': 'pass_fail',
                                'target': 0.0, 'source': 'manual', 'sequence': 20})]})
        template.action_publish()
        cls.period = env['edu.hr.kpi.period'].with_user(cls.admin).create({'year_id': cls.year.id, 'name': 'Kỳ KPI tour'})
        cls.period.action_open()
        env.flush_all()

    def sheet(self, employee):
        return self.env['edu.hr.kpi.sheet'].with_user(self.admin).search([
            ('period_id', '=', self.period.id), ('employee_id', '=', employee.id)])

    def submit_as_service(self, employee, user, **by_code):
        service = self.env['edu.hr.kpi.service'].with_user(user)
        sheet = self.sheet(employee)
        detail = service.get_sheet(sheet.id)
        ids = {line['code']: line['id'] for line in detail['lines']}
        service.save_self(sheet.id, [{'line_id': ids[code], 'value': value} for code, value in by_code.items()])
        service.submit_sheet(sheet.id)
        self.env.flush_all()
        return sheet


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestKpiUi(KpiUiCase):

    def test_staff_fills_and_submits(self):
        self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_kpi_self_submit',
                        login=self.staff_user.login)
        sheet = self.sheet(self.staff)
        self.assertEqual(sheet.state, 'submitted')
        self.assertAlmostEqual(sheet.self_score, 100.0)
        self.assertEqual(sheet.create_uid, self.admin)       # phiếu do kỳ sinh, không phải do nhân sự

    def test_head_evaluates_and_returns(self):
        self.submit_as_service(self.staff, self.staff_user, GD=2, KL=1)
        self.submit_as_service(self.other, self.other_user, GD=1, KL=1)
        self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_kpi_unit_evaluate',
                        login=self.head_user.login)
        evaluated = self.sheet(self.staff)
        returned = self.sheet(self.other)
        self.assertEqual((evaluated.state, evaluated.evaluator_id), ('evaluated', self.head_user))
        self.assertAlmostEqual(evaluated.final_score, 100.0)
        self.assertEqual(evaluated.rating_name, 'Xuất sắc')
        self.assertEqual(returned.state, 'returned')
        self.assertIn('Thiếu minh chứng', returned.return_reason)

    def test_head_opens_report(self):
        self.submit_as_service(self.staff, self.staff_user, GD=2, KL=1)
        self.env['edu.hr.kpi.service'].with_user(self.head_user).evaluate_sheet(
            self.sheet(self.staff).id, [{'line_id': line.id, 'value': 1 if line.code == 'KL' else 2}
                                        for line in self.sheet(self.staff).line_ids], '')
        self.env.flush_all()
        self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_kpi_unit_report',
                        login=self.head_user.login)

    def test_rector_sees_summary_only(self):
        self.submit_as_service(self.staff, self.staff_user, GD=2, KL=1)
        self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_kpi_rector_report',
                        login=self.rector_user.login)

    def _evaluated_sheet(self):
        self.submit_as_service(self.staff, self.staff_user, GD=2, KL=1)
        sheet = self.sheet(self.staff)
        self.env['edu.hr.kpi.service'].with_user(self.head_user).evaluate_sheet(
            sheet.id, [{'line_id': line.id, 'value': 1 if line.code == 'KL' else 2} for line in sheet.line_ids], '')
        self.env.flush_all()

    def test_head_opens_dashboard(self):
        self._evaluated_sheet()
        self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_kpi_unit_dashboard',
                        login=self.head_user.login)

    def test_rector_dashboard_is_summary_only(self):
        self._evaluated_sheet()
        self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_kpi_rector_dashboard',
                        login=self.rector_user.login)
