"""Google OpenID Connect for the school's existing HR accounts."""
import base64
from contextvars import ContextVar
import hashlib
import logging
import secrets
import time
from urllib.parse import unquote, urlencode, urlsplit

import jwt
import requests


GOOGLE_CREDENTIAL = 'edu_hr_google'
GOOGLE_CALLBACK = '/edu_hr/google/callback'
GOOGLE_PENDING = 'edu_hr_google_pending'
GOOGLE_IDENTITY = ContextVar('edu_hr_google_identity', default=None)
_GOOGLE_AUTH = 'https://accounts.google.com/o/oauth2/v2/auth'
_GOOGLE_TOKEN = 'https://oauth2.googleapis.com/token'
_GOOGLE_KEYS = jwt.PyJWKClient('https://www.googleapis.com/oauth2/v3/certs', timeout=6)
# Chịu lệch đồng hồ giữa máy chủ và Google cho `iat`/`exp` của ID token (05/12/2026: đồng hồ máy chậm 1–2 giây
# làm mọi lần đăng nhập bị ImmatureSignatureError). Chỉ 30 giây: token lệch hơn hoặc hết hạn quá mức này vẫn bị từ chối.
ID_TOKEN_LEEWAY_SECONDS = 30
_logger = logging.getLogger(__name__)


def google_config(env):
    params = env['ir.config_parameter'].sudo()
    keys = ('client_id', 'client_secret', 'redirect_uri')
    config = {name: (params.get_param(f'edu_hr.google_{name}') or '').strip() for name in keys}
    try:
        redirect = urlsplit(config['redirect_uri'])
        _ = redirect.port
    except ValueError:
        return None
    local = redirect.hostname in ('localhost', '127.0.0.1', '::1')
    if (not config['client_id'].endswith('.apps.googleusercontent.com') or not config['client_secret']
            or not redirect.hostname or redirect.username is not None or redirect.password is not None
            or redirect.path != GOOGLE_CALLBACK or redirect.query or redirect.fragment
            or not (redirect.scheme == 'https' or (local and redirect.scheme == 'http'))):
        return None
    return config


def google_required(env):
    return env['ir.config_parameter'].sudo().get_param('edu_hr.google_required') == '1'


GOOGLE_REDIRECT = 'edu_hr_google_redirect'
_REDIRECT_MAX_LENGTH = 2048


def safe_local_redirect(value):
    """Trả về `value` nếu là đường dẫn nội bộ cùng máy chủ (bắt đầu bằng một dấu `/`), ngược lại None.

    Chặn open redirect: không nhận URL tuyệt đối (kể cả cùng host), `//host`, `\\host`, `javascript:`, ký tự điều khiển/khoảng
    trắng (tách header), và các dạng mã hóa phần trăm của `//` hoặc `\\` mà một số proxy/trình duyệt giải mã lại."""
    if not isinstance(value, str) or not 0 < len(value) <= _REDIRECT_MAX_LENGTH:
        return None
    if any(ord(char) < 33 or ord(char) == 127 for char in value) or '\\' in value:
        return None
    decoded = unquote(value)
    if (not value.startswith('/') or value.startswith('//') or decoded.startswith('//') or '\\' in decoded
            or any(ord(char) < 33 or ord(char) == 127 for char in decoded)):
        return None
    parts = urlsplit(value)
    if parts.scheme or parts.netloc:
        return None
    return value


def authorization_request(config, db, redirect=None):
    pending = {
        'state': secrets.token_urlsafe(32), 'nonce': secrets.token_urlsafe(32),
        'verifier': secrets.token_urlsafe(48), 'issued': int(time.time()),
        'db': db, 'client_id': config['client_id'], 'redirect_uri': config['redirect_uri'],
        'redirect': safe_local_redirect(redirect),
    }
    challenge = base64.urlsafe_b64encode(hashlib.sha256(pending['verifier'].encode()).digest())
    query = urlencode({
        'client_id': config['client_id'], 'redirect_uri': config['redirect_uri'],
        'response_type': 'code', 'scope': 'openid email',
        'state': pending['state'], 'nonce': pending['nonce'], 'prompt': 'select_account',
        'code_challenge': challenge.decode().rstrip('='), 'code_challenge_method': 'S256',
    })
    return pending, f'{_GOOGLE_AUTH}?{query}'


def consume_authorization(session, config, db, state):
    pending = session.pop(GOOGLE_PENDING, None)
    if (not pending or not isinstance(state, str) or not state.isascii()
            or not secrets.compare_digest(pending['state'], state)
            or pending['db'] != db or pending['client_id'] != config['client_id']
            or pending['redirect_uri'] != config['redirect_uri']
            or not 0 <= time.time() - pending['issued'] <= 600):
        raise ValueError('Invalid Google authorization state')
    return pending


def exchange_identity(config, pending, code):
    response = requests.post(_GOOGLE_TOKEN, data={
        'grant_type': 'authorization_code', 'code': code, 'client_id': config['client_id'],
        'client_secret': config['client_secret'], 'redirect_uri': config['redirect_uri'],
        'code_verifier': pending['verifier'],
    }, timeout=10, allow_redirects=False)
    if response.status_code != 200:
        try:
            rejection = response.json()
        except ValueError:
            rejection = None
        reason = rejection.get('error') if isinstance(rejection, dict) else None
        if reason not in ('invalid_grant', 'invalid_client', 'invalid_request',
                          'unauthorized_client', 'redirect_uri_mismatch'):
            reason = 'other'
        _logger.info('edu_hr Google token request rejected: HTTP %s reason=%s', response.status_code, reason)
        raise ValueError('Google token exchange failed')
    payload = response.json()
    token = payload.get('id_token') if isinstance(payload, dict) else None
    if not isinstance(token, str) or not token:
        _logger.info('edu_hr Google token response has no ID token')
        raise ValueError('Missing Google ID token')
    claims = jwt.decode(
        token, _GOOGLE_KEYS.get_signing_key_from_jwt(token).key,
        algorithms=['RS256'], audience=config['client_id'],
        issuer=('https://accounts.google.com', 'accounts.google.com'),
        leeway=ID_TOKEN_LEEWAY_SECONDS,
        options={'strict_aud': True, 'require': ['exp', 'iat', 'sub', 'nonce', 'email', 'email_verified']},
    )
    nonce = claims['nonce']
    email = claims['email']
    subject = claims['sub']
    if not isinstance(nonce, str) or not nonce.isascii() or not secrets.compare_digest(nonce, pending['nonce']):
        _logger.info('edu_hr Google ID token rejected: nonce mismatch')
        raise ValueError('Google identity claims are invalid')
    if ((claims['email_verified'] is not True and claims['email_verified'] != 'true')
            or not isinstance(email, str) or email.count('@') != 1 or email.startswith('@') or email.endswith('@')
            or any(char.isspace() for char in email)
            or not isinstance(subject, str) or not subject.isascii() or not 0 < len(subject) <= 255):
        _logger.info('edu_hr Google ID token rejected: invalid identity claims')
        raise ValueError('Google identity claims are invalid')
    email = email.lower()
    hosted_domain = claims.get('hd')
    # For first-time linking, Google must currently manage the email address.
    authoritative_email = email.endswith('@gmail.com') or (
        isinstance(hosted_domain, str) and bool(hosted_domain.strip())
    )
    return email, subject, authoritative_email
