"""Đợt H2: nơi người dùng đến sau khi đăng nhập Google thành công.

Trước đây callback gọi `_login_redirect` và bản ghi đè của OpenEduCat (`openeducat_core`) trả `/my` cho mọi người. Nay callback tự
chọn: tham số `redirect` hợp lệ (đường dẫn nội bộ) thì giữ, không thì vào màn hình chủ nhân sự theo vai trò
(`res.users._edu_hr_home_action`). Cổng chặn (không hồ sơ / portal / Tạm khóa / Vô hiệu hóa) không đổi. Không gọi Google thật:
`exchange_identity` được thay bằng danh tính giả; cấu hình Google chỉ là giá trị thử trong giao dịch test."""
from unittest.mock import patch
from urllib.parse import parse_qs, quote, urlsplit

from odoo.tests import tagged
from odoo.tests.common import HttpCase, TransactionCase

from ..controllers.google import EduHrGoogleLogin
from ..google_login import safe_local_redirect

LOGGER = 'odoo.addons.edu_hr.controllers.google'
HOME_LECTURER = '/odoo/action-edu_hr.action_personal_page'
GENERIC_FAILURE = 'Đăng nhập chưa thành công. Hãy dùng tài khoản Google đã liên kết với hồ sơ nhân sự.'


@tagged('post_install', '-at_install', 'edu_hr')
class TestSafeLocalRedirect(TransactionCase):

    def test_internal_paths_are_kept(self):
        for value in ('/odoo', '/odoo?', '/odoo/action-edu_hr.action_personal_page', '/odoo?debug=1', '/my',
                      '/odoo/action-base.action_partner_form?x=1#frag'):
            with self.subTest(value=value):
                self.assertEqual(safe_local_redirect(value), value)

    def test_everything_that_could_leave_the_host_is_dropped(self):
        for value in (None, '', 123, ['/odoo'], 'https://evil.example/x', 'http://localhost:8069/odoo', '//evil.example',
                      '///evil.example', '/\\evil.example', '\\\\evil.example', 'javascript:alert(1)', 'http:evil.example',
                      'odoo', '/odoo\r\nSet-Cookie: a=b', '/odoo\nx', '/a b', '/%2F/evil.example', '/%5Cevil.example',
                      '/odoo\x00', '/' + 'x' * 3000):
            with self.subTest(value=value):
                self.assertIsNone(safe_local_redirect(value))


@tagged('post_install', '-at_install', 'edu_hr')
class TestGoogleRedirect(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        params = env['ir.config_parameter'].sudo()
        # Giá trị thử, chỉ tồn tại trong giao dịch test; không gọi Google.
        params.set_param('edu_hr.google_client_id', 'edu-hr-test.apps.googleusercontent.com')
        params.set_param('edu_hr.google_client_secret', 'test-only')
        params.set_param('edu_hr.google_redirect_uri', 'http://localhost:8069/edu_hr/google/callback')
        cls.lecturer = cls._staff_user('g.lect@test.local', 'edu_hr.group_edu_hr_lecturer', 'GR-LECT')
        cls.portal_with_file = cls._staff_user('g.portal@test.local', 'base.group_portal', 'GR-PORTAL')
        cls.portal_plain = env['res.users'].with_context(no_reset_password=True, tracking_disable=True).create({
            'name': 'g.portal.plain', 'login': 'g.portal.plain@test.local', 'email': 'g.portal.plain@test.local',
            'group_ids': [(6, 0, [env.ref('base.group_portal').id])]})

    def setUp(self):
        super().setUp()
        self.authenticate(None, None)       # phiên ẩn danh đã gắn CSDL thử; cookie phiên do máy chủ đổi sẽ được lưu theo

    @classmethod
    def _staff_user(cls, login, group_xmlid, staff_code):
        env = cls.env
        user = env['res.users'].with_context(no_reset_password=True, tracking_disable=True).create({
            'name': login, 'login': login, 'email': login, 'group_ids': [(6, 0, [env.ref(group_xmlid).id])]})
        env['hr.employee'].create({
            'name': 'NS ' + staff_code, 'staff_code': staff_code, 'is_lecturer': True, 'work_email': login,
            'user_id': user.id})
        return user

    def _callback(self, email):
        """Từ trang đăng nhập đã mở: bấm start rồi callback với danh tính Google giả; trả về phản hồi của callback."""
        return self._start_and_callback('/edu_hr/google/start', email)

    def _google(self, user_or_email, redirect=None):
        email = getattr(user_or_email, 'login', user_or_email)
        start = '/edu_hr/google/start' + ('?redirect=' + quote(redirect, safe='') if redirect is not None else '')
        return self._start_and_callback(start, email)

    def _start_and_callback(self, start_url, email):
        response = self.url_open(start_url, allow_redirects=False)
        self.assertEqual(response.status_code, 303)
        state = parse_qs(urlsplit(response.headers['Location']).query)['state'][0]
        with patch('odoo.addons.edu_hr.controllers.google.exchange_identity',
                   return_value=(email, 'sub-' + email, True)):
            return self.url_open('/edu_hr/google/callback?code=test-code&state=' + state, allow_redirects=False)

    def _logout(self):
        self.url_open('/web/session/logout', allow_redirects=False)

    # (a) đăng nhập hợp lệ vào không gian nhân sự, không vào /my
    def test_valid_login_goes_to_hr_home_not_my(self):
        response = self._google(self.lecturer)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers['Location'], HOME_LECTURER)
        self.assertFalse(response.headers['Location'].startswith('/my'))
        self.assertEqual(self.url_open(HOME_LECTURER, allow_redirects=False).status_code, 200)

    def test_home_follows_the_role(self):
        staff = self._staff_user('g.staff@test.local', 'edu_hr.group_edu_hr_staff', 'GR-STAFF')
        self.assertEqual(self._google(staff).headers['Location'], HOME_LECTURER)
        self._logout()
        with patch.object(type(self.env['res.users']), '_edu_hr_home_action', return_value='edu_hr.action_scoped_profiles'):
            self.assertEqual(self._google(self.lecturer).headers['Location'],
                             '/odoo/action-edu_hr.action_scoped_profiles')

    def test_password_login_path_is_not_touched(self):
        self.assertNotIn('_login_redirect', EduHrGoogleLogin.__dict__)
        self.assertNotIn('web_login_redirect', EduHrGoogleLogin.__dict__)

    # (b) redirect
    def test_valid_internal_redirect_is_respected(self):
        target = '/odoo/action-base.action_partner_form'
        self.assertEqual(self._google(self.lecturer, redirect=target).headers['Location'], target)

    def test_redirect_given_to_the_login_page_survives_the_flow(self):
        target = '/odoo/action-base.action_partner_form'
        page = self.url_open('/edu_hr/login?redirect=' + quote(target, safe=''), allow_redirects=False)
        self.assertEqual(page.status_code, 200)
        self.assertEqual(self._callback(self.lecturer.login).headers['Location'], target)

    def test_redirect_given_to_web_login_survives_when_google_is_required(self):
        self.env['ir.config_parameter'].sudo().set_param('edu_hr.google_required', '1')
        target = '/odoo/action-base.action_partner_form'
        page = self.url_open('/web/login?redirect=' + quote(target, safe=''), allow_redirects=False)
        self.assertEqual(page.status_code, 200)
        self.assertIn('edu-hr-google-page', page.text)
        self.assertEqual(self._callback(self.lecturer.login).headers['Location'], target)

    def test_external_or_malformed_redirect_is_ignored(self):
        for bad in ('https://evil.example/phish', 'http://localhost:8069/odoo', '//evil.example', '/\\evil.example',
                    'javascript:alert(1)', '/%2F/evil.example'):
            with self.subTest(redirect=bad):
                self.assertEqual(self._google(self.lecturer, redirect=bad).headers['Location'], HOME_LECTURER)
                self._logout()

    def test_external_redirect_given_to_login_page_is_ignored(self):
        self.url_open('/edu_hr/login?redirect=' + quote('https://evil.example/', safe=''), allow_redirects=False)
        self.assertEqual(self._callback(self.lecturer.login).headers['Location'], HOME_LECTURER)

    def test_redirect_does_not_leak_into_the_next_login(self):
        self.url_open('/edu_hr/login?redirect=' + quote('/odoo/action-base.action_partner_form', safe=''))
        self.url_open('/edu_hr/login')      # mở lại trang không kèm redirect: không dùng giá trị cũ
        self.assertEqual(self._callback(self.lecturer.login).headers['Location'], HOME_LECTURER)

    # (c) tài khoản portal
    def test_portal_account_is_denied_at_employee_stage(self):
        for user in (self.portal_with_file, self.portal_plain):
            with self.subTest(login=user.login), self.assertLogs(LOGGER, 'INFO') as logs:
                response = self._google(user)
                self.assertEqual(response.status_code, 303)
                self.assertEqual(response.headers['Location'], '/edu_hr/login?failed=1')
                self.assertTrue(any('stage=employee' in line and 'AccessDenied' in line for line in logs.output), logs.output)
                self.assertIn(self.url_open('/my', allow_redirects=False).status_code, (302, 303))  # chưa có phiên

    # (d) Tạm khóa / Vô hiệu hóa
    def test_locked_and_disabled_accounts_get_the_generic_message(self):
        for state in ('inactive', 'disable'):
            with self.subTest(state=state):
                self.lecturer.write({'edu_hr_account_state': state})
                try:
                    with self.assertLogs(LOGGER, 'INFO') as logs:
                        response = self._google(self.lecturer)
                    self.assertEqual(response.headers['Location'], '/edu_hr/login?failed=1')
                    self.assertTrue(any('stage=employee' in line for line in logs.output), logs.output)
                    page = self.url_open('/edu_hr/login?failed=1')
                    self.assertIn(GENERIC_FAILURE, page.text)
                    for hint in ('Tạm khóa', 'Vô hiệu hóa', 'bị khóa', 'inactive', 'disable'):
                        self.assertNotIn(hint, page.text)
                    self.assertIn(self.url_open('/my', allow_redirects=False).status_code, (302, 303))
                finally:
                    self.lecturer.write({'edu_hr_account_state': 'active'})
