"""Đợt U (nút): nút chính chuẩn của Odoo đổi sang cam bằng khối CSS BUTTONS, kiểm bằng màu tính thực trong Chrome."""
from odoo.tests import tagged
from odoo.tests.common import HttpCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestButtonsUi(HttpCase):

    @classmethod
    def setUpClass(cls):
        try:
            import websocket  # noqa: F401
        except ImportError:
            raise AssertionError('Thiếu websocket-client nên tour sẽ bị bỏ qua âm thầm (xem test_dashboard_ui.py).') from None
        super().setUpClass()

    def test_standard_odoo_primary_button_is_orange(self):
        self.start_tour('/odoo/action-base.action_partner_form', 'edu_hr_odoo_primary_button', login='admin')
