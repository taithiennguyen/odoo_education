"""Đợt K (11/12/2026): bố cục Trang cá nhân ở khung hẹp (điện thoại) và khung rộng, mở bằng trình duyệt thật."""
from odoo.tests import tagged
from odoo.tests.common import HttpCase


class _LayoutBase(HttpCase):
    @classmethod
    def setUpClass(cls):
        try:
            import websocket  # noqa: F401
        except ImportError:
            raise AssertionError(
                'Thiếu websocket-client nên tour trình duyệt sẽ bị bỏ qua âm thầm (xem test_dashboard_ui.py).') from None
        super().setUpClass()
        env = cls.env
        cls.user = env['res.users'].with_context(no_reset_password=True, tracking_disable=True).create({
            'name': 'u_layout_ui', 'login': 'u_layout_ui', 'email': 'u_layout_ui@test.local', 'password': 'u_layout_ui',
            'group_ids': [(6, 0, [env.ref('base.group_user').id, env.ref('edu_hr.group_edu_hr_lecturer').id])],
        })
        cls.employee = env['hr.employee'].create({
            'name': 'Chủ hồ sơ bố cục', 'staff_code': 'LAY-UI', 'is_lecturer': True,
            'user_id': cls.user.id, 'work_email': cls.user.email,
        })
        env['edu.hr.reward'].create({
            'employee_id': cls.employee.id, 'date': env['edu.hr.scope.grant']._scope_today(),
            'reward_type': 'Giấy khen bố cục', 'decision_no': 'LAY-KT'})
        env.flush_all()


@tagged('post_install', '-at_install', 'edu_hr')
class TestPersonalLayoutNarrow(_LayoutBase):
    browser_size = '390,844'

    def test_narrow_window_uses_a_tab_strip_and_full_width_content(self):
        self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_personal_layout', login=self.user.login)


@tagged('post_install', '-at_install', 'edu_hr')
class TestPersonalLayoutWide(_LayoutBase):
    browser_size = '1440,900'

    def test_wide_window_keeps_the_left_menu(self):
        self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_personal_layout', login=self.user.login)
