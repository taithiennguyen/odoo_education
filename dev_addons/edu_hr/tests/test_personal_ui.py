"""Đợt U (sửa sau nghiệm thu): 9 khối quá trình riêng trong Trang cá nhân + hệ màu mới, mở bằng trình duyệt thật."""
from datetime import timedelta

from odoo.tests import tagged
from odoo.tests.common import HttpCase

from .attachment_common import make_file


@tagged('post_install', '-at_install', 'edu_hr')
class TestPersonalUi(HttpCase):

    @classmethod
    def setUpClass(cls):
        try:
            import websocket  # noqa: F401
        except ImportError:
            raise AssertionError(
                'Thiếu websocket-client nên tour trình duyệt sẽ bị bỏ qua âm thầm (xem test_dashboard_ui.py).') from None
        super().setUpClass()
        env = cls.env
        Users = env['res.users'].with_context(no_reset_password=True, tracking_disable=True)
        group_user = env.ref('base.group_user').id
        lecturer = env.ref('edu_hr.group_edu_hr_lecturer').id

        def user(login):
            return Users.create({'name': login, 'login': login, 'email': '%s@test.local' % login,
                                 'password': login, 'group_ids': [(6, 0, [group_user, lecturer])]})

        cls.u_owner = user('u_ui_owner')
        cls.u_empty = user('u_ui_empty')
        employees = env['hr.employee']
        cls.owner = employees.create({'name': 'Chủ hồ sơ UI', 'staff_code': 'UI-OWN', 'is_lecturer': True,
                                      'user_id': cls.u_owner.id, 'work_email': cls.u_owner.email})
        cls.empty = employees.create({'name': 'Hồ sơ trống UI', 'staff_code': 'UI-EMP', 'is_lecturer': True,
                                      'user_id': cls.u_empty.id, 'work_email': cls.u_empty.email})
        today = env['edu.hr.scope.grant']._scope_today()
        position = env['edu.hr.position'].create({'name': 'Chức vụ UI'})
        unit = env['hr.department'].create({'name': 'Bộ môn UI', 'company_id': env.company.id})
        other_unit = env['hr.department'].create({'name': 'Bộ môn UI 2', 'company_id': env.company.id})
        make_file(env, 'edu.hr.reward', cls.owner, 'UI-KT', name='qd-khen-thuong.pdf',
                  date=today - timedelta(days=4), reward_type='Giấy khen UI', decision_no='UI-KT')
        env['edu.hr.reward'].create({
            'employee_id': cls.owner.id, 'date': today - timedelta(days=40), 'reward_type': 'Bằng khen UI',
            'decision_no': 'UI-KT2'})
        env['edu.hr.salary.history'].create({
            'employee_id': cls.owner.id, 'date_from': today - timedelta(days=300), 'salary_grade_code': 'V.07.01.03',
            'coefficient': 3.0})
        env['edu.hr.training'].create({
            'employee_id': cls.owner.id, 'date_start': today - timedelta(days=3000),
            'date_end': today - timedelta(days=2000), 'training_level': 'Thạc sĩ'})
        env['edu.hr.discipline'].create({
            'employee_id': cls.owner.id, 'date': today - timedelta(days=30), 'discipline_type': 'Khiển trách',
            'decision_no': 'UI-KL', 'reason': 'x'})
        env['edu.hr.appointment'].create({
            'employee_id': cls.owner.id, 'date_from': today - timedelta(days=500), 'decision_no': 'UI-BN',
            'department_id': unit.id, 'position_id': position.id})
        env['edu.hr.concurrent.post'].create({
            'employee_id': cls.owner.id, 'department_id': unit.id, 'position_id': position.id,
            'date_from': today - timedelta(days=60), 'decision_no': 'UI-KN'})
        draft = env['edu.hr.transfer'].create({
            'employee_id': cls.owner.id, 'effective_date': today + timedelta(days=20), 'decision_no': 'DC-NHAP',
            'department_to': other_unit.id})
        cancelled = env['edu.hr.transfer'].create({
            'employee_id': cls.owner.id, 'effective_date': today + timedelta(days=21), 'decision_no': 'DC-HUY',
            'department_to': other_unit.id})
        cancelled.action_cancel()
        assert draft.state == 'draft' and cancelled.state == 'cancelled'
        confirmed = env['edu.hr.transfer'].create({
            'employee_id': cls.owner.id, 'effective_date': today + timedelta(days=30), 'decision_no': 'DC-XN',
            'department_to': other_unit.id})
        confirmed.action_confirm()
        make_file(env, 'edu.hr.departure', cls.owner, 'UI-NV', owner=env.ref('base.user_admin'))
        env['edu.hr.grade.decision'].create({
            'employee_id': cls.owner.id, 'date_from': today - timedelta(days=90), 'decision_no': 'UI-XB',
            'vtvl_id': env.ref('edu_hr.vtvl_cm76').id, 'grade_id': env.ref('edu_hr.grade_4').id})
        env.flush_all()

    def test_owner_sees_nine_separate_blocks_without_departure(self):
        self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_personal_processes',
                        login=self.u_owner.login)

    def test_empty_profile_shows_the_empty_state(self):
        self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_personal_processes_empty',
                        login=self.u_empty.login)
