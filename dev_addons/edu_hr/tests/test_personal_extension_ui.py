"""Điểm mở rộng tab của Trang cá nhân, phần giao diện (G1, 10/12/2026): tour trong trình duyệt thật."""
from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import HttpCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestPersonalExtensionUi(HttpCase):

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
            'name': 'u_ext_ui', 'login': 'u_ext_ui', 'email': 'u_ext_ui@test.local', 'password': 'u_ext_ui',
            'group_ids': [(6, 0, [env.ref('base.group_user').id, env.ref('edu_hr.group_edu_hr_lecturer').id])],
        })
        env['hr.employee'].create({
            'name': 'Chủ hồ sơ mở rộng', 'staff_code': 'EXT-UI', 'is_lecturer': True,
            'user_id': cls.user.id, 'work_email': cls.user.email,
        })
        env.flush_all()

    def test_extension_tab_shows_reloads_and_leaves_core_tabs_working(self):
        calls = []

        def tabs(model, emp, mode):
            calls.append((emp.staff_code, mode))
            return [
                {'key': 'probe_tab', 'label': 'Tab thử nghiệm', 'icon': 'fa fa-flask', 'sequence': 50,
                 'data': {'text': 'Lần %d' % len(calls)}},
                {'key': 'khong_co_thanh_phan', 'label': 'Không có thành phần', 'sequence': 60, 'data': {}},
            ]

        with patch.object(self.registry['edu.hr.personal.view'], '_edu_extra_tabs', tabs):
            self.start_tour('/odoo/action-edu_hr.action_personal_page', 'edu_hr_personal_extension',
                            login=self.user.login)
        self.assertGreaterEqual(len(calls), 2)
        self.assertEqual({call for call in calls}, {('EXT-UI', 'lecturer')})
