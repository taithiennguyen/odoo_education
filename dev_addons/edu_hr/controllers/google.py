import logging
from urllib.parse import quote

import jwt
import requests

from odoo import _, http
from odoo.addons.auth_signup.controllers.main import AuthSignupHome
from odoo.addons.web.controllers.utils import _get_login_redirect_url, ensure_db
from odoo.exceptions import AccessDenied, LockError
from odoo.http import request

from ..google_login import (
    GOOGLE_CALLBACK, GOOGLE_CREDENTIAL, GOOGLE_IDENTITY, GOOGLE_PENDING, GOOGLE_REDIRECT,
    authorization_request, consume_authorization, exchange_identity, google_config, google_required, safe_local_redirect,
)

_logger = logging.getLogger(__name__)


class EduHrGoogleLogin(AuthSignupHome):

    @http.route()
    def web_login(self, redirect=None, edu_hr_technical=None, **kw):
        ensure_db()
        if (request.httprequest.method == 'GET' and not edu_hr_technical and not request.session.uid
                and google_required(request.env)):
            return self.google_login(redirect=redirect)
        return super().web_login(redirect=redirect, **kw)

    @staticmethod
    def _remember_redirect(redirect):
        """Giữ (đã kiểm) địa chỉ đích người dùng định vào trước khi bị đưa tới đăng nhập; không có hoặc không hợp lệ thì xóa giá trị cũ."""
        safe = safe_local_redirect(redirect)
        if safe:
            request.session[GOOGLE_REDIRECT] = safe
        else:
            request.session.pop(GOOGLE_REDIRECT, None)

    @staticmethod
    def _home_url(uid):
        """Màn hình chủ nhân sự theo vai trò (cùng quy tắc với `home_action_id` của phiên); không có thì `/odoo`."""
        user = request.env['res.users'].sudo().browse(uid)
        xmlid = user.with_user(user)._edu_hr_home_action()
        return '/odoo/action-%s' % xmlid if xmlid else '/odoo'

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
    def google_login(self, failed=None, redirect=None, **kw):
        ensure_db()
        if request.session.uid:
            return request.redirect('/odoo')
        self._remember_redirect(redirect)
        return self._prepare_screen(bool(google_config(request.env)), failed == '1')

    @http.route('/edu_hr/google/start', type='http', auth='none', methods=['GET'], sitemap=False)
    def google_start(self, **kw):
        ensure_db()
        if request.session.uid:
            return request.redirect('/odoo')
        config = google_config(request.env)
        if not config:
            return request.redirect('/edu_hr/login')
        # Tham số `redirect` của chính yêu cầu này thắng giá trị đã nhớ từ trang đăng nhập; cả hai đều chỉ nhận đường dẫn nội bộ.
        redirect = kw['redirect'] if 'redirect' in kw else request.session.get(GOOGLE_REDIRECT)
        request.session.pop(GOOGLE_REDIRECT, None)
        pending, url = authorization_request(config, request.db, redirect)
        request.session[GOOGLE_PENDING] = pending
        response = request.redirect(url, local=False)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    # readonly=False: callback ghi CSDL khi xác thực (thiết bị, liên kết Google). Mặc định auth='none' + GET là chỉ đọc; khi con trỏ
    # chỉ đọc bị từ chối ghi thì Odoo chạy lại cả yêu cầu, lúc đó phiên đã bị tiêu thụ (state) và đăng nhập thất bại.
    @http.route(GOOGLE_CALLBACK, type='http', auth='none', methods=['GET'], sitemap=False, readonly=False)
    def google_callback(self, code=None, state=None, error=None, **kw):
        # The callback uses the same database and browser session as the authorization request.
        if not request.db:
            return request.redirect('/web/login', code=303)
        config = google_config(request.env)
        stage = 'configuration'
        redirect = None
        try:
            if not config:
                raise ValueError('Google sign-in unavailable')
            stage = 'state'
            pending = consume_authorization(request.session, config, request.db, state)
            redirect = safe_local_redirect(pending.get('redirect'))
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
            # Không gọi `_login_redirect`: bản ghi đè của OpenEduCat đưa mọi người dùng tới `/my`. Đường đăng nhập bằng mật khẩu giữ nguyên.
            target = redirect or self._home_url(auth['uid'])
            response = request.redirect(_get_login_redirect_url(auth['uid'], target), code=303)
        except (AccessDenied, LockError, ValueError, jwt.PyJWTError, requests.RequestException) as exc:
            _logger.info('edu_hr Google callback rejected: stage=%s error=%s', stage, type(exc).__name__)
            retry = '/edu_hr/login?failed=1' + ('&redirect=' + quote(redirect, safe='') if redirect else '')
            response = request.redirect(retry, code=303)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response
