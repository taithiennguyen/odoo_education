from odoo.exceptions import AccessDenied
from odoo.tests import tagged
from odoo.tests.common import HttpCase

from ..google_login import GOOGLE_CREDENTIAL, GOOGLE_IDENTITY
from .common import EduHrCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestGoogleLoginPage(HttpCase):

    def test_login_renders_without_website_context(self):
        self.env['ir.config_parameter'].sudo().set_param('edu_hr.google_client_id', False)
        response = self.url_open('/edu_hr/login', allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        self.assertIn('edu-hr-google-page', response.text)
        self.assertRegex(response.text, r'edu_hr\.assets_google_login(?:\.min)?\.css')
        self.assertIn('/web/login?edu_hr_technical=1', response.text)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')


@tagged('post_install', '-at_install', 'edu_hr')
class TestGoogleStaffLogin(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.google_email = 'edu.google_test@student.hcmute.edu.vn'
        cls.plain.write({'login': cls.google_email, 'email': cls.google_email})
        cls.employee = cls.env['hr.employee'].create({
            'name': 'Nhân sự Google kiểm thử', 'staff_code': 'GOOGLE-TEST',
            'is_staff': True, 'work_email': cls.google_email, 'user_id': cls.plain.id,
        })

    def test_only_linked_and_current_staff_account_matches(self):
        users = self.env['res.users']
        self.assertEqual(users._edu_hr_google_user(self.google_email), self.plain)
        self.employee.write({'work_status': 'on_leave'})
        self.assertEqual(users._edu_hr_google_user(self.google_email), self.plain)
        for email in ('edu.googleXtest@student.hcmute.edu.vn', 'unknown@gmail.com'):
            with self.assertRaises(AccessDenied):
                users._edu_hr_google_user(email)
        self.plain.write({'login': 'different@student.hcmute.edu.vn'})
        with self.assertRaises(AccessDenied):
            users._edu_hr_google_user(self.google_email)

    def test_google_credential_requires_verified_context_and_stable_subject(self):
        account = self.plain.with_user(self.plain).sudo()
        credential = {'type': GOOGLE_CREDENTIAL, 'login': account.login}
        agent = {'interactive': True}
        with self.assertRaises(AccessDenied):
            account._check_credentials(credential, agent)
        scenarios = [
            ('verified-subject', False, False),  # An externally hosted email cannot establish the first link.
            ('verified-subject', True, True),
            ('verified-subject', False, True),  # An existing link is verified against the stable subject.
            ('different-subject', True, False),
        ]
        for subject, authoritative_email, valid in scenarios:
            marker = GOOGLE_IDENTITY.set((self.env.cr.dbname, account.id, self.google_email, subject, authoritative_email))
            try:
                if valid:
                    self.assertEqual(account._check_credentials(credential, agent)['uid'], account.id)
                else:
                    with self.assertRaises(AccessDenied):
                        account._check_credentials(credential, agent)
            finally:
                GOOGLE_IDENTITY.reset(marker)
        self.assertEqual(account.edu_hr_google_sub, 'verified-subject')

    def test_required_policy_preserves_technical_admin(self):
        self.env['ir.config_parameter'].sudo().set_param('edu_hr.google_required', '1')
        self.assertTrue(self.plain._edu_hr_requires_google())
        self.assertFalse(self.env.ref('base.user_admin')._edu_hr_requires_google())
        with self.assertRaises(AccessDenied):
            self.plain.with_user(self.plain).sudo()._check_credentials(
                {'type': 'password', 'password': 'test-only'}, {'interactive': True},
            )
