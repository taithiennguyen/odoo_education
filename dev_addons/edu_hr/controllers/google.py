import logging

import jwt
import requests

from odoo import _, http
from odoo.addons.auth_signup.controllers.main import AuthSignupHome
from odoo.addons.web.controllers.utils import ensure_db
from odoo.exceptions import AccessDenied, LockError
from odoo.http import request

from ..google_login import (
    GOOGLE_CALLBACK, GOOGLE_CREDENTIAL, GOOGLE_IDENTITY, GOOGLE_PENDING,
    authorization_request, consume_authorization, exchange_identity, google_config, google_required,
)

_logger = logging.getLogger(__name__)


class EduHrGoogleLogin(AuthSignupHome):

    @http.route()
    def web_login(self, redirect=None, edu_hr_technical=None, **kw):
        ensure_db()
        if (request.httprequest.method == 'GET' and not edu_hr_technical and not request.session.uid
                and google_required(request.env)):
            return self.google_login()
        return super().web_login(redirect=redirect, **kw)

    def _prepare_screen(self, ready, failed=False):
        if request.env.uid is None:
            request.env['ir.http']._auth_method_public()
        values = {
            'ready': ready,
            'failure': _('Đăng nhập chưa thành công. Hãy dùng tài khoản Google đã liên kết với hồ sơ nhân sự.')
            if failed else '',
        }
        response = request.render('edu_hr.google_login_screen', values)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Content-Security-Policy'] = "frame-ancestors 'none'"
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    @http.route('/edu_hr/login', type='http', auth='none', methods=['GET'], sitemap=False)
    def google_login(self, failed=None, **kw):
        ensure_db()
        if request.session.uid:
            return request.redirect('/odoo')
        return self._prepare_screen(bool(google_config(request.env)), failed == '1')

    @http.route('/edu_hr/google/start', type='http', auth='none', methods=['GET'], sitemap=False)
    def google_start(self, **kw):
        ensure_db()
        if request.session.uid:
            return request.redirect('/odoo')
        config = google_config(request.env)
        if not config:
            return request.redirect('/edu_hr/login')
        pending, url = authorization_request(config, request.db)
        request.session[GOOGLE_PENDING] = pending
        response = request.redirect(url, local=False)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    @http.route(GOOGLE_CALLBACK, type='http', auth='none', methods=['GET'], sitemap=False)
    def google_callback(self, code=None, state=None, error=None, **kw):
        # The callback uses the same database and browser session as the authorization request.
        if not request.db:
            return request.redirect('/web/login', code=303)
        config = google_config(request.env)
        stage = 'configuration'
        try:
            if not config:
                raise ValueError('Google sign-in unavailable')
            stage = 'state'
            pending = consume_authorization(request.session, config, request.db, state)
            stage = 'authorization_response'
            if error or not isinstance(code, str) or not 0 < len(code) <= 2048:
                raise ValueError('Invalid Google callback')
            stage = 'identity'
            email, subject, authoritative_email = exchange_identity(config, pending, code)
            stage = 'employee'
            user = request.env['res.users']._edu_hr_google_user(email)
            stage = 'session'
            context = GOOGLE_IDENTITY.set((request.db, user.id, email, subject, authoritative_email))
            try:
                auth = request.session.authenticate(
                    request.env, {'type': GOOGLE_CREDENTIAL, 'login': user.login},
                )
            finally:
                GOOGLE_IDENTITY.reset(context)
            response = request.redirect(self._login_redirect(auth['uid']), code=303)
        except (AccessDenied, LockError, ValueError, jwt.PyJWTError, requests.RequestException) as exc:
            _logger.info('edu_hr Google callback rejected: stage=%s error=%s', stage, type(exc).__name__)
            response = request.redirect('/edu_hr/login?failed=1', code=303)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response
