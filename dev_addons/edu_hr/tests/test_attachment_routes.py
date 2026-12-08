"""Đợt F2: HttpCase cho hai route `/edu_hr/attachment/<id>` (tải xuống) và `/edu_hr/attachment/upload` (tải lên),
đăng nhập thật bằng từng vai; CSRF, trần 11 MB, tên tệp trong Content-Disposition, log kỷ luật fail-closed."""
import json
import re
from unittest.mock import patch

from odoo import http
from odoo.tests import tagged
from odoo.tests.common import HttpCase
from odoo.tools import mute_logger

from .attachment_common import ACCESS, PNG_1X1, make_file, pdf
from .common import system_operation

PASSWORD = 'F2-Http-Pass-2026!x'
MB = 1024 * 1024
HEADER = re.compile(r"attachment; filename=\"[^\"\\\x00-\x1f\x7f]*\"; filename\*=UTF-8''[A-Za-z0-9%._~-]*")


@tagged('post_install', '-at_install', 'edu_hr')
class TestAttachmentRoutes(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.grants = env['edu.hr.scope.grant']
        cls.today = cls.grants._scope_today()
        units = env['hr.department']
        company = env.company.id

        def unit(name, kind, parent=None):
            return units.create({
                'name': name, 'company_id': company, 'unit_type_id': env.ref('edu_hr.unit_type_' + kind).id,
                'parent_id': parent.id if parent else False})

        cls.faculty_a = unit('Khoa A HTTP', 'khoa')
        cls.subject_a = unit('Bộ môn A HTTP', 'bo_mon', cls.faculty_a)
        cls.faculty_b = unit('Khoa B HTTP', 'khoa')
        cls.subject_b = unit('Bộ môn B HTTP', 'bo_mon', cls.faculty_b)
        Users = env['res.users'].with_context(no_reset_password=True, tracking_disable=True)
        group_user = env.ref('base.group_user').id
        lecturer = env.ref('edu_hr.group_edu_hr_lecturer').id

        def user(login, groups):
            return Users.create({
                'name': login, 'login': '%s@test.local' % login, 'email': '%s@test.local' % login,
                'password': PASSWORD, 'group_ids': [(6, 0, groups)]})

        cls.u_head_a = user('f2h_head_a', [group_user])
        cls.u_head_b = user('f2h_head_b', [group_user])
        cls.u_rector = user('f2h_rector', [group_user])
        cls.u_me = user('f2h_me', [lecturer])
        cls.u_plain = user('f2h_plain', [lecturer])
        cls.grants.create({'user_id': cls.u_head_a.id, 'role': 'head_faculty', 'department_id': cls.faculty_a.id})
        cls.grants.create({'user_id': cls.u_head_b.id, 'role': 'head_faculty', 'department_id': cls.faculty_b.id})
        cls.grants.create({'user_id': cls.u_rector.id, 'role': 'rector'})
        employees = env['hr.employee']
        cls.emp_a, cls.emp_b, cls.emp_me = employees.create([
            {'name': 'NS A HTTP', 'staff_code': 'F2H-A', 'is_lecturer': True, 'department_id': cls.subject_a.id},
            {'name': 'NS B HTTP', 'staff_code': 'F2H-B', 'is_lecturer': True, 'department_id': cls.subject_b.id},
            {'name': 'Chính chủ HTTP', 'staff_code': 'F2H-ME', 'is_lecturer': True,
             'department_id': cls.subject_a.id, 'user_id': cls.u_me.id},
        ])
        cls.a, cls.b, cls.me = {}, {}, {}
        for store, employee in ((cls.a, cls.emp_a), (cls.b, cls.emp_b), (cls.me, cls.emp_me)):
            for model in ('edu.hr.reward', 'edu.hr.discipline', 'edu.hr.transfer'):
                extra = {'department_to': cls.faculty_a.id} if model == 'edu.hr.transfer' else {}
                store[model.split('.')[-1]] = make_file(
                    env, model, employee, 'HTTP-%s-%s' % (employee.staff_code, model.split('.')[-1]), **extra)
                if model == 'edu.hr.transfer' and employee is cls.emp_me:
                    with system_operation(env):       # Đợt I1: trạng thái chỉ đổi qua nút hoặc thao tác hệ thống
                        store['transfer'][0].write({'state': 'confirmed'})
        env.flush_all()

    # ------------------------------------------------------------------
    def login_as(self, user):
        if user is None:
            self.authenticate(None, None)
        else:
            self.authenticate(user.login, PASSWORD)

    def download(self, user, attachment_id):
        self.login_as(user)
        return self.url_open('/edu_hr/attachment/%s' % attachment_id, allow_redirects=False)

    def post_upload(self, user, model, record_id, filename='moi.pdf', raw=None, csrf=True, extra=None,
                    files=None, grant_id=None):
        self.login_as(user)
        data = {'model': model, 'record_id': record_id}
        if grant_id:
            data['grant_id'] = grant_id
        if csrf is True:
            data['csrf_token'] = http.Request.csrf_token(self)
        elif csrf:
            data['csrf_token'] = csrf
        data.update(extra or {})
        data = {key: value for key, value in data.items() if value is not None}
        if files is None:
            files = {'ufile': (filename, pdf('UPLOAD') if raw is None else raw, 'application/pdf')}
        return self.url_open('/edu_hr/attachment/upload', data=data, files=files, allow_redirects=False)

    def assertServed(self, response, marker):
        self.assertEqual(response.status_code, 200)
        self.assertIn(marker.encode(), response.content)

    def assertRefused(self, response, marker=None, allowed=(403,)):
        """Bị từ chối bằng ĐÚNG mã mong đợi (không chấp nhận 404/405 chung chung: route phải tồn tại)."""
        self.assertIn(response.status_code, allowed, (response.status_code, response.text[:200]))
        if marker:
            self.assertNotIn(marker.encode(), response.content)

    def count(self, model, record):
        return self.env['ir.attachment'].sudo().search_count([('res_model', '=', model), ('res_id', '=', record.id)])

    # ---------------------------------------------------------------- tải xuống
    def test_head_downloads_in_scope_file_with_safe_headers(self):
        record, attachment = self.a['reward']
        response = self.download(self.u_head_a, attachment.id)
        self.assertServed(response, 'HTTP-F2H-A-reward')
        self.assertEqual(response.content, pdf('HTTP-F2H-A-reward'))
        headers = response.headers
        self.assertRegex(headers['Content-Disposition'], HEADER)
        self.assertTrue(headers['Content-Disposition'].startswith('attachment;'))
        self.assertEqual(headers['X-Content-Type-Options'], 'nosniff')
        self.assertIn('no-store', headers['Cache-Control'])
        self.assertIn('sandbox', headers['Content-Security-Policy'])
        self.assertNotIn('text/html', headers['Content-Type'])

    def test_scope_and_type_matrix_over_http(self):
        cases = (
            (self.u_head_a, self.a['reward'], True), (self.u_head_a, self.a['discipline'], False),
            (self.u_head_a, self.a['transfer'], False), (self.u_head_a, self.b['reward'], False),
            (self.u_head_b, self.b['reward'], True), (self.u_head_b, self.a['reward'], False),
            (self.u_rector, self.a['discipline'], True), (self.u_rector, self.b['reward'], True),
            (self.u_rector, self.a['transfer'], False),
            (self.u_me, self.me['reward'], True), (self.u_me, self.me['discipline'], True),
            (self.u_me, self.me['transfer'], True), (self.u_me, self.a['reward'], False),
            (self.u_me, self.b['discipline'], False),
            (self.u_plain, self.a['reward'], False), (self.u_plain, self.me['reward'], False),
            (None, self.a['reward'], False), (None, self.me['discipline'], False),
        )
        for user, (record, attachment), allowed in cases:
            with self.subTest(user=user.login if user else 'anonymous', model=record._name,
                              owner=record.employee_id.staff_code, allowed=allowed):
                marker = attachment.name[:-4]
                response = self.download(user, attachment.id)
                if allowed:
                    self.assertServed(response, marker)
                else:
                    self.assertRefused(response, marker, (303, 401, 403) if user is None else (403,))

    def test_forbidden_and_missing_ids_get_the_same_answer(self):
        forbidden = self.download(self.u_head_a, self.b['reward'][1].id)
        missing_id = self.env['ir.attachment'].sudo().search([], order='id desc', limit=1).id + 5000
        missing = self.download(self.u_head_a, missing_id)
        zero = self.download(self.u_head_a, 0)
        self.assertEqual((forbidden.status_code, forbidden.text), (missing.status_code, missing.text))
        self.assertEqual((forbidden.status_code, forbidden.text), (zero.status_code, zero.text))
        self.assertEqual(forbidden.status_code, 403)

    def test_hostile_attachment_name_cannot_break_the_header(self):
        record, _attachment = self.a['reward']
        evil = self.env['ir.attachment'].create({
            'name': 'bad"na\r\nme; filename="evil.exe".pdf', 'raw': pdf('EVILNAME'),
            'res_model': 'edu.hr.reward', 'res_id': 0})
        record.write({'attachment_ids': [(4, evil.id)]})
        self.env.flush_all()
        response = self.download(self.u_head_a, evil.id)
        self.assertServed(response, 'EVILNAME')
        header = response.headers['Content-Disposition']
        self.assertRegex(header, HEADER)
        self.assertNotRegex(header, r'[\r\n]')
        self.assertEqual(header.count('"'), 2)
        self.assertNotIn('X-Injected', response.headers)

    def test_discipline_download_is_logged_and_other_files_are_not(self):
        Log = self.env['edu.hr.audit.log'].sudo()
        before = Log.search_count([('source', '=', 'download')])
        self.assertServed(self.download(self.u_rector, self.a['discipline'][1].id), 'HTTP-F2H-A-discipline')
        self.assertServed(self.download(self.u_me, self.me['discipline'][1].id), 'HTTP-F2H-ME-discipline')
        self.assertEqual(Log.search_count([('source', '=', 'download')]), before + 2)
        row = Log.search([('source', '=', 'download')], order='id desc', limit=1)
        self.assertEqual((row.user_id, row.employee_id), (self.u_me, self.emp_me))
        self.assertServed(self.download(self.u_head_a, self.a['reward'][1].id), 'HTTP-F2H-A-reward')
        self.assertEqual(Log.search_count([('source', '=', 'download')]), before + 2)
        self.assertRefused(self.download(self.u_head_a, self.a['discipline'][1].id))
        self.assertEqual(Log.search_count([('source', '=', 'download')]), before + 2)

    @mute_logger('odoo.addons.edu_hr.controllers.attachments')
    def test_log_failure_means_no_discipline_file_is_sent(self):
        Log = self.env['edu.hr.audit.log'].sudo()
        before = Log.search_count([('source', '=', 'download')])
        with patch.object(type(self.env['edu.hr.audit.log']), 'create', side_effect=RuntimeError('log hỏng')):
            for user, entry in ((self.u_rector, self.a['discipline']), (self.u_me, self.me['discipline'])):
                with self.subTest(user=user.login):
                    response = self.download(user, entry[1].id)
                    self.assertIn(response.status_code, (500, 503))       # fail-closed: lỗi, không phải 200 hay 403
                    self.assertNotIn(b'HTTP-F2H', response.content)
            # file không phải kỷ luật không đi qua bước ghi log nên vẫn tải được
            self.assertServed(self.download(self.u_head_a, self.a['reward'][1].id), 'HTTP-F2H-A-reward')
        self.assertEqual(Log.search_count([('source', '=', 'download')]), before)

    def test_web_content_is_not_a_way_around_the_route(self):
        for user, entry in ((self.u_head_a, self.a['reward']), (self.u_me, self.me['reward']),
                            (self.u_rector, self.a['discipline'])):
            with self.subTest(user=user.login):
                self.login_as(user)
                response = self.url_open('/web/content/%s?download=true' % entry[1].id, allow_redirects=False)
                self.assertRefused(response, entry[1].name[:-4], (403, 404))

    def test_methods_are_restricted(self):
        self.login_as(self.u_head_a)
        self.assertEqual(self.url_open('/edu_hr/attachment/upload', allow_redirects=False).status_code, 405)
        response = self.url_open('/edu_hr/attachment/%s' % self.a['reward'][1].id,
                                 data={'csrf_token': http.Request.csrf_token(self)}, allow_redirects=False)
        self.assertEqual(response.status_code, 405)

    # ---------------------------------------------------------------- tải lên
    def test_upload_then_download_roundtrip(self):
        record, _att = self.a['reward']
        before = self.count(record._name, record)
        response = self.post_upload(self.u_head_a, record._name, record.id, 'bo-sung.pdf', pdf('ROUNDTRIP'))
        self.assertEqual(response.status_code, 200, response.text)
        result = json.loads(response.text)
        self.assertEqual(set(result), {'id', 'name'})
        attachment = self.env['ir.attachment'].sudo().browse(result['id'])
        self.assertEqual((attachment.res_model, attachment.res_id, attachment.create_uid), (record._name, record.id, self.u_head_a))
        self.assertIn(attachment, record.attachment_ids)
        self.assertEqual(self.count(record._name, record), before + 1)
        self.assertServed(self.download(self.u_head_a, result['id']), 'ROUNDTRIP')
        self.assertRefused(self.download(self.u_head_b, result['id']), 'ROUNDTRIP')

    def test_upload_requires_a_valid_csrf_token(self):
        record, _att = self.a['reward']
        before = self.count(record._name, record)
        for csrf in (False, 'sai-token', 'a' * 40 + 'o1234'):
            with self.subTest(csrf=csrf):
                response = self.post_upload(self.u_head_a, record._name, record.id, csrf=csrf)
                self.assertEqual(response.status_code, 400)
        self.assertEqual(self.count(record._name, record), before)

    def test_upload_ignores_identity_fields_sent_by_the_client(self):
        record, _att = self.a['reward']
        users_before = self.env['ir.attachment'].sudo().search_count([('res_model', '=', 'res.users')])
        response = self.post_upload(self.u_head_a, record._name, record.id, extra={
            'res_model': 'res.users', 'res_id': 1, 'attachment_ids': '1', 'create_uid': 1, 'company_id': 1,
            'res_field': 'image_1920', 'public': 'True'})
        self.assertEqual(response.status_code, 200, response.text)
        attachment = self.env['ir.attachment'].sudo().browse(json.loads(response.text)['id'])
        self.assertEqual((attachment.res_model, attachment.res_id, attachment.res_field, attachment.public),
                         (record._name, record.id, False, False))
        self.assertEqual(self.env['ir.attachment'].sudo().search_count([('res_model', '=', 'res.users')]), users_before)

    def test_upload_scope_and_type_over_http(self):
        own_row = self.env['edu.hr.scoped.profile'].with_user(self.u_rector).create_process(
            self.emp_b.id, 'edu.hr.reward', {'decision_no': 'QD-R', 'reward_type': 'Thử'})
        own = self.env['edu.hr.reward'].browse(own_row['id'])
        cases = (
            (self.u_head_a, self.a['reward'][0], 200), (self.u_head_a, self.b['reward'][0], 403),
            (self.u_head_a, self.a['discipline'][0], 403), (self.u_head_a, self.a['transfer'][0], 403),
            (self.u_head_b, self.a['reward'][0], 403), (self.u_rector, own, 200),
            (self.u_rector, self.b['reward'][0], 403), (self.u_rector, self.a['discipline'][0], 403),
            (self.u_me, self.me['reward'][0], 403), (self.u_plain, self.a['reward'][0], 403),
        )
        for user, record, status in cases:
            with self.subTest(user=user.login, model=record._name, owner=record.employee_id.staff_code):
                before = self.count(record._name, record)
                response = self.post_upload(user, record._name, record.id)
                self.assertEqual(response.status_code, status, response.text)
                self.assertEqual(self.count(record._name, record), before + (1 if status == 200 else 0))
        anonymous = self.post_upload(None, 'edu.hr.reward', self.a['reward'][0].id, csrf=False)
        self.assertRefused(anonymous, allowed=(303, 400, 401, 403))

    def test_denied_upload_does_not_tell_whether_the_record_exists(self):
        forbidden = self.post_upload(self.u_head_a, 'edu.hr.reward', self.b['reward'][0].id)
        missing = self.post_upload(self.u_head_a, 'edu.hr.reward', 987654321)
        self.assertEqual((forbidden.status_code, forbidden.text), (missing.status_code, missing.text))
        self.assertEqual(forbidden.status_code, 403)

    def test_request_over_11_mb_is_refused_before_it_is_read(self):
        record, _att = self.a['reward']
        before = self.count(record._name, record)
        access_class = type(self.env[ACCESS])
        with patch.object(access_class, 'store_upload', autospec=True) as store:
            response = self.post_upload(self.u_head_a, record._name, record.id, 'khong-lo.pdf',
                                        pdf('BIGBODY') + b'0' * (12 * MB))
            self.assertEqual(response.status_code, 413)
            store.assert_not_called()
        self.assertEqual(self.count(record._name, record), before)

    def test_file_over_10_mb_but_under_the_request_ceiling_is_rejected_by_file_checks(self):
        record, _att = self.a['reward']
        before = self.count(record._name, record)
        response = self.post_upload(self.u_head_a, record._name, record.id, 'hon-10mb.pdf',
                                    pdf('OVER10') + b'0' * (10 * MB + 256 * 1024))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.count(record._name, record), before)

    def test_file_close_to_the_limit_is_accepted(self):
        record, _att = self.a['reward']
        response = self.post_upload(self.u_head_a, record._name, record.id, 'gan-gioi-han.pdf',
                                    pdf('NEAR') + b'0' * (9 * MB))
        self.assertEqual(response.status_code, 200, response.text)

    def test_invalid_files_are_rejected_with_400(self):
        record, _att = self.a['reward']
        before = self.count(record._name, record)
        for name, raw in (('chay.exe', pdf('X')), ('kep.exe.pdf', pdf('X')), ('gia-mao.pdf', PNG_1X1),
                          ('web.html', b'<html></html>'), ('rong.pdf', b''), ('khong-duoi', pdf('X'))):
            with self.subTest(name=name):
                response = self.post_upload(self.u_head_a, record._name, record.id, name, raw)
                self.assertEqual(response.status_code, 400, response.text)
        self.assertEqual(self.count(record._name, record), before)

    def test_malformed_forms_are_rejected_and_store_nothing(self):
        record, _att = self.a['reward']
        before = self.count(record._name, record)
        self.login_as(self.u_head_a)
        token = http.Request.csrf_token(self)
        one = ('a.pdf', pdf('ONE'), 'application/pdf')
        two = ('b.pdf', pdf('TWO'), 'application/pdf')
        cases = {
            'record_id chữ': ({'model': record._name, 'record_id': 'abc', 'csrf_token': token}, {'ufile': one}),
            'thiếu model': ({'record_id': record.id, 'csrf_token': token}, {'ufile': one}),
            'thiếu record_id': ({'model': record._name, 'csrf_token': token}, {'ufile': one}),
            'thiếu tệp': ({'model': record._name, 'record_id': record.id, 'csrf_token': token}, None),
            'sai tên trường tệp': ({'model': record._name, 'record_id': record.id, 'csrf_token': token},
                                   {'file': one}),
            'hai tệp': ({'model': record._name, 'record_id': record.id, 'csrf_token': token},
                        [('ufile', one), ('ufile', two)]),
            'grant_id chữ': ({'model': record._name, 'record_id': record.id, 'csrf_token': token,
                              'grant_id': 'x'}, {'ufile': one}),
            'model lạ': ({'model': 'res.users', 'record_id': 1, 'csrf_token': token}, {'ufile': one}),
        }
        for label, (data, files) in cases.items():
            with self.subTest(case=label):
                response = self.url_open('/edu_hr/attachment/upload', data=data, files=files, allow_redirects=False)
                self.assertIn(response.status_code, (400, 403), response.status_code)
        self.assertEqual(self.count(record._name, record), before)
