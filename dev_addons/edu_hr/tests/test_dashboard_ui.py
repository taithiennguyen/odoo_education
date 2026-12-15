"""Đợt G: giao diện dashboard mở được bằng trình duyệt thật (tour) với tài khoản KHÔNG phải quản trị:
Phụ trách nhân sự (kiểu uid 7) và Trưởng/phó. Thư ký và người thường không có mục dashboard.

Tài khoản thử đặt mật khẩu bằng tên đăng nhập (quy ước của `HttpCase.start_tour(login=...)`).
"""
from datetime import timedelta

from odoo.tests import tagged
from odoo.tests.common import HttpCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestDashboardUi(HttpCase):

    @classmethod
    def setUpClass(cls):
        try:
            import websocket  # noqa: F401
        except ImportError:
            # Odoo chỉ "bỏ qua" tour khi thiếu gói này, làm bài kiểm thử giao diện xanh giả: ở đây bắt buộc phải lỗi.
            raise AssertionError(
                'Thiếu websocket-client nên tour trình duyệt sẽ bị bỏ qua âm thầm. Cài vào .pydeps: '
                'python -m pip install --target .pydeps websocket-client (scripts/run_edu_hr_tests.ps1 tự dùng .pydeps).'
            ) from None
        super().setUpClass()
        env = cls.env
        company = env.company.id
        units = env['hr.department']
        cls.faculty = units.create({
            'name': 'Khoa Giao diện G', 'company_id': company, 'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        cls.subject = units.create({
            'name': 'Bộ môn Giao diện G', 'company_id': company,
            'unit_type_id': env.ref('edu_hr.unit_type_bo_mon').id, 'parent_id': cls.faculty.id})
        Users = env['res.users'].with_context(no_reset_password=True, tracking_disable=True)
        group_user = env.ref('base.group_user').id

        def user(login, groups):
            return Users.create({'name': login, 'login': login, 'email': '%s@test.local' % login,
                                 'password': login, 'group_ids': [(6, 0, groups)]})

        cls.u_manager = user('g_ui_manager', [
            env.ref('edu_hr.group_edu_hr_manager').id, env.ref('base.group_system').id])     # Đợt I3: quản trị kiêm Phụ trách
        cls.u_group_only = user('g_ui_group_only', [env.ref('edu_hr.group_edu_hr_manager').id])
        cls.u_head = user('g_ui_head', [group_user])
        cls.u_secretary = user('g_ui_secretary', [group_user])
        cls.u_plain = user('g_ui_plain', [env.ref('edu_hr.group_edu_hr_lecturer').id])
        grants = env['edu.hr.scope.grant']
        grants.create({'user_id': cls.u_head.id, 'role': 'head_faculty', 'department_id': cls.faculty.id})
        grants.create({'user_id': cls.u_secretary.id, 'role': 'secretary_faculty', 'department_id': cls.faculty.id})
        employees = env['hr.employee'].create([
            {'name': 'NS UI 1', 'staff_code': 'UI-1', 'is_lecturer': True, 'department_id': cls.subject.id},
            {'name': 'NS UI 2', 'staff_code': 'UI-2', 'is_staff': True, 'department_id': cls.subject.id},
            {'name': 'NS UI 3', 'staff_code': 'UI-3', 'is_lecturer': True},
        ])
        today = grants._scope_today()
        env['edu.hr.reward'].create({'employee_id': employees[0].id, 'date': today - timedelta(days=2),
                                     'reward_type': 'Giấy khen', 'decision_no': 'UI-KT'})
        env['edu.hr.discipline'].create({'employee_id': employees[0].id, 'date': today - timedelta(days=2),
                                         'discipline_type': 'Khiển trách', 'decision_no': 'UI-KL', 'reason': 'x'})
        env.flush_all()

    def test_admin_manager_opens_the_dashboard_from_the_top_bar(self):
        self.assertTrue(self.u_manager.has_group('base.group_system'))
        self.start_tour('/odoo', 'edu_hr_dashboard_manager', login=self.u_manager.login)

    def test_vtvl_tab_shows_statistics_filters_and_over_quota_rows(self):
        env = self.env
        vtvl, grade = (env.ref('edu_hr.vtvl_' + code) for code in ('cm76', 'ht50')), env.ref('edu_hr.grade_4')
        cm76, ht50 = vtvl
        env['hr.employee'].create([
            {'name': 'VTVL UI CM', 'staff_code': 'UI-V1', 'is_lecturer': True, 'department_id': self.subject.id,
             'vtvl_id': cm76.id, 'grade_id': env.ref('edu_hr.grade_4').id},
        ] + [{'name': 'VTVL UI HT %d' % i, 'staff_code': 'UI-H%d' % i, 'is_staff': True, 'department_id': self.subject.id,
              'vtvl_id': ht50.id, 'grade_id': grade.id} for i in range(3)])      # chỉ tiêu bậc 4 của HT50 năm 2027 là 2
        env.flush_all()
        self.start_tour('/odoo', 'edu_hr_dashboard_vtvl', login=self.u_manager.login)

    def test_manager_group_without_admin_has_no_dashboard_entry(self):
        self.assertFalse(self.u_group_only.has_group('base.group_system'))
        self.start_tour('/odoo', 'edu_hr_dashboard_none', login=self.u_group_only.login)

    def test_unit_head_sees_the_unit_dashboard_without_discipline(self):
        self.assertFalse(self.u_head.has_group('base.group_system'))
        self.start_tour('/odoo', 'edu_hr_dashboard_head', login=self.u_head.login)

    def test_secretary_has_no_dashboard_entry(self):
        # Đợt U: danh sách hồ sơ nằm trong tab của dashboard với vai có dashboard; Thư ký không có dashboard nên
        # PHẢI vẫn thấy danh sách trực tiếp (không mất chức năng) và không thấy khung/lỗi dashboard.
        self.start_tour('/odoo', 'edu_hr_secretary_list', login=self.u_secretary.login)

    def test_plain_user_has_no_dashboard_entry(self):
        self.start_tour('/odoo', 'edu_hr_dashboard_none', login=self.u_plain.login)
