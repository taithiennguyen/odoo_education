"""Đăng nhập Google: ID token chịu lệch đồng hồ tối đa 30 giây (`iat`/`exp`), không hơn.

Ngày 05/12/2026 đăng nhập thất bại với `ImmatureSignatureError` vì đồng hồ máy chủ chậm khoảng 1–2 giây so với
Google và `jwt.decode` không có `leeway`. Các test ký token bằng khóa RSA tạm và thay khóa công khai của Google,
nên không gọi mạng; mọi kiểm tra khác (người nhận, nhà phát hành, nonce, email đã xác minh, claim bắt buộc)
phải giữ nguyên như trước.
"""
from unittest.mock import MagicMock, patch

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from odoo.tests import TransactionCase, tagged

from .. import google_login
from .common import FROZEN_EPOCH, freeze_class_clock

LEEWAY = 30
CLIENT_ID = 'test-client.apps.googleusercontent.com'
CONFIG = {
    'client_id': CLIENT_ID, 'client_secret': 'test-secret-not-real',
    'redirect_uri': 'http://localhost:8069/edu_hr/google/callback',
}
PENDING = {'verifier': 'test-verifier', 'nonce': 'test-nonce'}
EMAIL = 'Nguoi.Thu@Student.HCMUTE.edu.vn'


@tagged('post_install', '-at_install', 'edu_hr')
class TestGoogleIdTokenLeeway(TransactionCase):

    @classmethod
    def setUpClass(cls):
        freeze_class_clock(cls)
        super().setUpClass()
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.private_pem = cls.key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())

    def claims(self, **override):
        now = FROZEN_EPOCH
        claims = {
            'iss': 'https://accounts.google.com', 'aud': CLIENT_ID, 'sub': 'subject-123',
            'nonce': PENDING['nonce'], 'email': EMAIL, 'email_verified': True, 'hd': 'student.hcmute.edu.vn',
            'iat': now, 'exp': now + 3600,
        }
        claims.update(override)
        return {key: value for key, value in claims.items() if value is not None}

    def exchange(self, claims):
        token = jwt.encode(claims, self.private_pem, algorithm='RS256')
        response = MagicMock(status_code=200)
        response.json.return_value = {'id_token': token}
        with patch.object(google_login.requests, 'post', return_value=response), \
                patch.object(google_login._GOOGLE_KEYS, 'get_signing_key_from_jwt',
                             return_value=MagicMock(key=self.key.public_key())):
            return google_login.exchange_identity(CONFIG, PENDING, 'code')

    # ---------------------------------------------------------------- cấu hình
    def test_leeway_is_30_seconds(self):
        self.assertEqual(getattr(google_login, 'ID_TOKEN_LEEWAY_SECONDS', None), 30)

    # ---------------------------------------------------------------- chịu lệch đồng hồ
    def test_valid_token_is_accepted(self):
        email, subject, authoritative = self.exchange(self.claims())
        self.assertEqual((email, subject, authoritative), (EMAIL.lower(), 'subject-123', True))

    def test_iat_a_few_seconds_ahead_is_accepted(self):
        now = FROZEN_EPOCH
        for ahead in (1, 2, 5, LEEWAY - 10):
            with self.subTest(ahead=ahead):
                self.assertEqual(self.exchange(self.claims(iat=now + ahead))[1], 'subject-123')

    def test_iat_beyond_leeway_is_rejected(self):
        now = FROZEN_EPOCH
        for ahead in (LEEWAY + 10, 120, 3600):
            with self.subTest(ahead=ahead):
                with self.assertRaises(jwt.ImmatureSignatureError):
                    self.exchange(self.claims(iat=now + ahead))

    def test_token_expired_within_leeway_is_accepted(self):
        now = FROZEN_EPOCH
        for ago in (1, 5, LEEWAY - 10):
            with self.subTest(ago=ago):
                claims = self.claims(iat=now - 3600, exp=now - ago)
                self.assertEqual(self.exchange(claims)[1], 'subject-123')

    def test_token_expired_beyond_leeway_is_rejected(self):
        now = FROZEN_EPOCH
        for ago in (LEEWAY + 10, 120, 3600):
            with self.subTest(ago=ago):
                with self.assertRaises(jwt.ExpiredSignatureError):
                    self.exchange(self.claims(iat=now - 7200, exp=now - ago))

    def test_failures_are_caught_by_the_login_controller(self):
        """Controller chỉ bắt PyJWTError: lỗi lệch đồng hồ phải thuộc lớp này (giữ nguyên luồng báo lỗi chung)."""
        self.assertTrue(issubclass(jwt.ImmatureSignatureError, jwt.PyJWTError))
        self.assertTrue(issubclass(jwt.ExpiredSignatureError, jwt.PyJWTError))

    # ---------------------------------------------------------------- mọi kiểm tra khác giữ nguyên
    def test_other_checks_are_unchanged(self):
        now = FROZEN_EPOCH
        with self.assertRaises(jwt.InvalidAudienceError):
            self.exchange(self.claims(aud='other-client.apps.googleusercontent.com'))
        with self.assertRaises(jwt.InvalidIssuerError):
            self.exchange(self.claims(iss='https://evil.example.com'))
        for missing in ('exp', 'iat', 'sub', 'nonce', 'email', 'email_verified'):
            with self.subTest(missing=missing):
                with self.assertRaises(jwt.MissingRequiredClaimError):
                    self.exchange(self.claims(**{missing: None}))
        with self.assertRaises(ValueError):                       # nonce không khớp
            self.exchange(self.claims(nonce='another-nonce'))
        with self.assertRaises(ValueError):                       # email chưa được Google xác minh
            self.exchange(self.claims(email_verified=False))
        with self.assertRaises(ValueError):                       # email không hợp lệ
            self.exchange(self.claims(email='a@b@c'))
        self.assertTrue(self.exchange(self.claims(iat=now + 5))[2])

    def test_token_signed_by_another_key_is_rejected(self):
        other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        token = jwt.encode(self.claims(), other.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()),
            algorithm='RS256')
        response = MagicMock(status_code=200)
        response.json.return_value = {'id_token': token}
        with patch.object(google_login.requests, 'post', return_value=response), \
                patch.object(google_login._GOOGLE_KEYS, 'get_signing_key_from_jwt',
                             return_value=MagicMock(key=self.key.public_key())):
            with self.assertRaises(jwt.InvalidSignatureError):
                google_login.exchange_identity(CONFIG, PENDING, 'code')

    def test_hs256_token_is_rejected(self):
        """Không chấp nhận thuật toán khác RS256 (giữ nguyên danh sách thuật toán)."""
        token = jwt.encode(self.claims(), 'k' * 64, algorithm='HS256')
        response = MagicMock(status_code=200)
        response.json.return_value = {'id_token': token}
        with patch.object(google_login.requests, 'post', return_value=response), \
                patch.object(google_login._GOOGLE_KEYS, 'get_signing_key_from_jwt',
                             return_value=MagicMock(key=self.key.public_key())):
            with self.assertRaises(jwt.PyJWTError):
                google_login.exchange_identity(CONFIG, PENDING, 'code')
