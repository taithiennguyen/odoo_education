"""Đợt H4: tệp THẬT và giới hạn 10 MB qua HTTP thật (route F2), đăng nhập thật bằng từng vai.

Tệp mẫu do Word/Excel/Pillow/reportlab ghi (`scripts/make_h4_samples.py`, nằm ở `static/tests/samples/`). Kiểm: mỗi loại tải lên
và tải xuống đúng từng byte (SHA-256), biên 9,9/10,1 MB, thông báo tiếng Việt ở cả hai tầng chặn (kiểm tệp và trần yêu cầu),
không để lại tệp mồ côi, đổi đuôi tệp thực thi thành .pdf, tối đa 10 tệp, chỉ Phụ trách gỡ tệp, tên tệp có dấu (NFC/NFD) và dài."""
import hashlib
import json
import logging
import re
import unicodedata
from urllib.parse import unquote

import freezegun.api as freezegun_api

from odoo import http
from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import HttpCase
from odoo.tools import file_open

from .attachment_common import pdf

_logger = logging.getLogger(__name__)
PASSWORD = 'H4-Http-Pass-2026!x'
MIB = 1024 * 1024
SAMPLES = 'edu_hr/static/tests/samples/'
MIME_OOXML_WORD = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
MIME_OOXML_EXCEL = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
# tên mẫu -> (tên tải lên có dấu, loại nội dung mà máy chủ nhận dạng)
KINDS = {
    'quyet-dinh-mau.pdf': ('Quyết định khen thưởng.pdf', 'application/pdf'),
    'anh-mau.jpg': ('Ảnh chụp quyết định.jpg', 'image/jpeg'),
    'anh-mau.png': ('Ảnh chụp quyết định.png', 'image/png'),
    'van-ban-mau.doc': ('Văn bản Word cũ.doc', 'application/msword'),
    'van-ban-mau.docx': ('Văn bản Word.docx', MIME_OOXML_WORD),
    'bang-mau.xls': ('Bảng Excel cũ.xls', 'application/vnd.ms-excel'),
    'bang-mau.xlsx': ('Bảng Excel.xlsx', MIME_OOXML_EXCEL),
}
EXE = b'MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff\x00\x00' + b'\x00' * 200
BAT = b'@echo off\r\ndel /q C:\\*.*\r\n'
JS = b'var s = new ActiveXObject("WScript.Shell"); s.Run("calc.exe");\n'


def sample(name):
    with file_open(SAMPLES + name, 'rb') as handle:
        return handle.read()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def sized_pdf(size):
    """PDF hợp lệ có đúng `size` byte (phần đệm nằm sau %%EOF)."""
    head = pdf('H4')
    return head + b'0' * (size - len(head))


def header_name(response):
    """Tên tệp đọc lại từ `filename*` (chuẩn RFC 5987) của tiêu đề Content-Disposition."""
    header = response.headers['Content-Disposition']
    match = re.search(r"filename\*=UTF-8''([^;]+)", header)
    return unquote(match.group(1)) if match else None


@tagged('post_install', '-at_install', 'edu_hr')
class TestRealFilesH4(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        company = env.company.id
        units = env['hr.department']
        cls.faculty = units.create({'name': 'Khoa H4', 'company_id': company,
                                    'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        cls.subject = units.create({'name': 'Bộ môn H4', 'company_id': company, 'parent_id': cls.faculty.id,
                                    'unit_type_id': env.ref('edu_hr.unit_type_bo_mon').id})
        cls.other_faculty = units.create({'name': 'Khoa H4 khác', 'company_id': company,
                                          'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        Users = env['res.users'].with_context(no_reset_password=True, tracking_disable=True)

        def user(login, groups):
            return Users.create({'name': login, 'login': '%s@test.local' % login, 'email': '%s@test.local' % login,
                                 'password': PASSWORD, 'group_ids': [(6, 0, groups)]})
        group_user = env.ref('base.group_user').id
        lecturer = env.ref('edu_hr.group_edu_hr_lecturer').id
        cls.u_head = user('h4_head', [group_user])
        cls.u_other_head = user('h4_other_head', [group_user])
        cls.u_manager = user('h4_manager', [env.ref('edu_hr.group_edu_hr_manager').id])
        cls.u_owner = user('h4_owner', [lecturer])
        cls.u_plain = user('h4_plain', [lecturer])
        grants = env['edu.hr.scope.grant']
        grants.create({'user_id': cls.u_head.id, 'role': 'head_faculty', 'department_id': cls.faculty.id})
        grants.create({'user_id': cls.u_other_head.id, 'role': 'head_faculty', 'department_id': cls.other_faculty.id})
        cls.emp = env['hr.employee'].create({'name': 'NS H4', 'staff_code': 'H4-1', 'is_lecturer': True,
                                             'department_id': cls.subject.id})
        cls.emp_owner = env['hr.employee'].create({'name': 'Chính chủ H4', 'staff_code': 'H4-2', 'is_lecturer': True,
                                                   'department_id': cls.subject.id, 'user_id': cls.u_owner.id})
        cls.rewards = {}
        for key, employee in (('main', cls.emp), ('owner', cls.emp_owner)):
            cls.rewards[key] = env['edu.hr.reward'].create({
                'employee_id': employee.id, 'reward_type': 'Giấy khen', 'decision_no': 'QĐ-H4-%s' % key})
        cls.rewards['spare'] = env['edu.hr.reward'].create({
            'employee_id': cls.emp.id, 'reward_type': 'Bằng khen', 'decision_no': 'QĐ-H4-spare'})
        env.flush_all()

    # ------------------------------------------------------------------
    def login_as(self, user):
        self.authenticate(user.login, PASSWORD)

    def upload(self, name, raw, record=None, user=None, content_type='application/octet-stream'):
        self.login_as(user or self.u_head)
        record = record or self.rewards['main']
        data = {'model': record._name, 'record_id': record.id, 'csrf_token': http.Request.csrf_token(self)}
        return self.url_open('/edu_hr/attachment/upload', data=data, files={'ufile': (name, raw, content_type)},
                             allow_redirects=False)

    def download(self, attachment_id, user=None):
        self.login_as(user or self.u_head)
        return self.url_open('/edu_hr/attachment/%s' % attachment_id, allow_redirects=False)

    def attachments(self):
        return self.env['ir.attachment'].sudo().with_context(active_test=False).search_count([])

    def stored(self, response):
        self.assertEqual(response.status_code, 200, response.text[:300])
        return self.env['ir.attachment'].sudo().browse(json.loads(response.text)['id'])

    def assertRefusedInVietnamese(self, response, status, *must_contain):
        self.assertEqual(response.status_code, status, response.text[:300])
        message = json.loads(response.text)['error']
        for part in must_contain:
            self.assertIn(part, message)
        # Có chữ tiếng Việt có dấu hoặc từ khóa tiếng Việt; không phải câu tiếng Anh mặc định của werkzeug.
        self.assertRegex(message, r'[ăâđêôơưáàảãạéèẻẽẹíìỉĩịóòỏõọúùủũụýỳỷỹỵ]|\btệp\b|\bTệp\b', message)
        return message

    # ---------------------------------------------------------------- mỗi loại tệp thật
    def test_each_real_file_type_roundtrips_byte_for_byte_for_every_allowed_role(self):
        record = self.rewards['main']
        owner_record = self.rewards['owner']
        for sample_name, (upload_name, expected_mime) in KINDS.items():
            with self.subTest(file=sample_name):
                raw = sample(sample_name)
                created = self.stored(self.upload(upload_name, raw))
                self.assertEqual((created.res_model, created.res_id), (record._name, record.id))
                self.assertEqual(sha(created.raw), sha(raw), 'tệp lưu trong DB phải giống từng byte')
                self.assertEqual(created.name, unicodedata.normalize('NFC', upload_name))
                self.assertEqual(created.mimetype, expected_mime, 'nhận dạng theo nội dung')
                for user in (self.u_head, self.u_manager):
                    response = self.download(created.id, user)
                    self.assertEqual(response.status_code, 200, (user.login, response.status_code))
                    self.assertEqual(sha(response.content), sha(raw), 'tải về phải giống từng byte (%s)' % user.login)
                    self.assertEqual(header_name(response), unicodedata.normalize('NFC', upload_name))
                    self.assertEqual(response.headers['X-Content-Type-Options'], 'nosniff')
                    self.assertTrue(response.headers['Content-Disposition'].startswith('attachment;'))
                    served = response.headers['Content-Type'].split(';')[0]
                    # Loại nội dung có chữ "xml" (OOXML) cố ý bị hạ thành octet-stream: không để trình duyệt diễn giải.
                    self.assertIn(served, (expected_mime, 'application/octet-stream'))
        self.assertEqual(self.env['ir.attachment'].sudo().search_count(
            [('res_model', '=', record._name), ('res_id', '=', record.id)]), len(KINDS))
        # chủ hồ sơ tải được tệp của chính mình, đúng từng byte
        mine = self.stored(self.upload('Của tôi.pdf', sample('quyet-dinh-mau.pdf'), record=owner_record))
        response = self.download(mine.id, self.u_owner)
        self.assertEqual((response.status_code, sha(response.content)), (200, sha(sample('quyet-dinh-mau.pdf'))))

    def test_download_rights_are_unchanged_for_a_real_file(self):
        created = self.stored(self.upload('Quyết định.pdf', sample('quyet-dinh-mau.pdf')))
        self.assertEqual(self.download(created.id, self.u_other_head).status_code, 403)
        self.assertEqual(self.download(created.id, self.u_plain).status_code, 403)
        self.assertEqual(self.download(created.id, self.u_owner).status_code, 403, 'không phải hồ sơ của họ')
        self.assertEqual(self.download(created.id, self.u_head).status_code, 200)

    # ---------------------------------------------------------------- giới hạn 10 MB
    def test_9_9_mb_is_accepted_and_returned_identical_and_timed(self):
        raw = sized_pdf(int(9.9 * MIB))
        clock = freezegun_api.real_perf_counter
        started = clock()
        created = self.stored(self.upload('Gan-gioi-han.pdf', raw))
        uploaded = clock() - started
        started = clock()
        response = self.download(created.id)
        downloaded = clock() - started
        self.assertEqual((response.status_code, len(response.content), sha(response.content)),
                         (200, len(raw), sha(raw)))
        _logger.info('H4 – 9,9 MiB qua HTTP thật trên localhost: tải lên %.2fs, tải xuống %.2fs (limit_time_real = 120s)',
                     uploaded, downloaded)
        self.assertLess(uploaded + downloaded, 60)

    def test_exactly_10_mb_is_accepted_and_one_byte_more_is_refused(self):
        before = self.attachments()
        self.stored(self.upload('Dung-10mb.pdf', sized_pdf(10 * MIB)))
        message = self.assertRefusedInVietnamese(
            self.upload('Hon-mot-byte.pdf', sized_pdf(10 * MIB + 1)), 400, 'Hon-mot-byte.pdf', '10 MB')
        self.assertEqual(self.attachments(), before + 1, message)

    def test_10_1_mb_is_refused_by_the_server_in_vietnamese_and_leaves_no_orphan(self):
        """Máy chủ không tin chặn của giao diện: gọi thẳng route với tệp 10,1 MB."""
        before = self.attachments()
        response = self.upload('Qua-10mb.pdf', sized_pdf(int(10.1 * MIB)))
        self.assertRefusedInVietnamese(response, 400, 'Qua-10mb.pdf', 'lớn hơn 10 MB')
        self.assertEqual(self.attachments(), before, 'không được để lại tệp mồ côi trong ir_attachment')

    def test_a_request_over_the_ceiling_is_also_refused_in_vietnamese(self):
        before = self.attachments()
        response = self.upload('Qua-tran.pdf', sized_pdf(12 * MIB))
        message = self.assertRefusedInVietnamese(response, 413, '10 MB')
        self.assertNotRegex(message, r'(?i)the data value|exceeds|capacity', 'không dùng câu tiếng Anh mặc định')
        self.assertEqual(self.attachments(), before)

    def test_a_request_without_content_length_is_refused_in_vietnamese(self):
        from urllib3.filepost import encode_multipart_formdata
        self.login_as(self.u_head)
        record = self.rewards['main']
        body, content_type = encode_multipart_formdata({
            'model': record._name, 'record_id': str(record.id), 'csrf_token': http.Request.csrf_token(self),
            'ufile': ('chunked.pdf', pdf('CHUNKED'), 'application/pdf')})
        before = self.attachments()
        # Một generator làm `requests` gửi theo từng khúc (Transfer-Encoding: chunked), không có Content-Length.
        response = self.url_open('/edu_hr/attachment/upload', data=iter([body]), allow_redirects=False,
                                 headers={'Content-Type': content_type})
        self.assertRefusedInVietnamese(response, 411)
        self.assertEqual(self.attachments(), before)

    # ---------------------------------------------------------------- bảo mật tệp
    def test_executable_content_renamed_to_an_allowed_extension_is_refused_by_the_content_check(self):
        before = self.attachments()
        for content_name, raw in (('exe', EXE), ('bat', BAT), ('js', JS)):
            for ext in ('pdf', 'docx', 'xlsx', 'doc', 'xls', 'jpg', 'png'):
                with self.subTest(content=content_name, renamed_to=ext):
                    response = self.upload('hoa-don.%s' % ext, raw)
                    self.assertRefusedInVietnamese(response, 400, 'hoa-don.%s' % ext)
        self.assertEqual(self.attachments(), before)

    def test_executable_and_web_extensions_are_blocked_even_with_real_pdf_content(self):
        before = self.attachments()
        for name in ('a.exe', 'a.bat', 'a.js', 'a.vbs', 'a.ps1', 'a.html', 'a.svg', 'a.docm', 'a.exe.pdf', 'a.pdf.exe',
                     'a.js.docx', 'a.PDF.BAT'):
            with self.subTest(name=name):
                self.assertRefusedInVietnamese(self.upload(name, pdf('REAL')), 400, name)
        self.assertEqual(self.attachments(), before)

    def test_empty_file_and_file_without_extension_are_refused(self):
        before = self.attachments()
        self.assertRefusedInVietnamese(self.upload('rong.pdf', b''), 400, 'rong.pdf', 'rỗng')
        self.assertRefusedInVietnamese(self.upload('khong-duoi', pdf('X')), 400, 'đuôi')
        self.assertEqual(self.attachments(), before)

    def test_at_most_ten_files_per_record_over_http(self):
        record = self.rewards['spare']
        for index in range(10):
            self.stored(self.upload('tep-%s.pdf' % index, pdf('N%s' % index), record=record))
        before = self.attachments()
        self.assertRefusedInVietnamese(self.upload('tep-11.pdf', pdf('N11'), record=record), 400, '10')
        self.assertEqual(self.attachments(), before)
        self.assertEqual(self.env['ir.attachment'].sudo().search_count(
            [('res_model', '=', record._name), ('res_id', '=', record.id)]), 10)

    def test_only_the_hr_manager_can_remove_a_file(self):
        created = self.stored(self.upload('go-bo.pdf', pdf('REMOVE')))
        record = self.rewards['main']
        for user in (self.u_head, self.u_owner, self.u_plain, self.u_other_head):
            with self.subTest(user=user.login):
                with self.assertRaises(AccessError):
                    created.with_user(user).unlink()
                with self.assertRaises(AccessError):
                    record.with_user(user).write({'attachment_ids': [(3, created.id)]})
        self.assertTrue(created.exists())
        record.with_user(self.u_manager).write({'attachment_ids': [(3, created.id)]})
        self.assertFalse(created.exists(), 'Phụ trách gỡ tệp thì tệp bị xóa hẳn')
        log = self.env['edu.hr.audit.log'].sudo().search([('field_name', '=', 'attachment_ids'), ('old_value', '=', 'go-bo.pdf')])
        self.assertTrue(log, 'gỡ tệp phải để lại nhật ký')

    # ---------------------------------------------------------------- tên tệp tiếng Việt
    def test_vietnamese_names_in_both_unicode_forms_come_back_with_the_right_name(self):
        base = 'Quyết định khen thưởng Đặng Thị Ơ.pdf'
        for kind in ('NFC', 'NFD'):
            with self.subTest(kind=kind):
                sent = unicodedata.normalize(kind, base)
                created = self.stored(self.upload(sent, pdf('NAME-' + kind)))
                self.assertEqual(created.name, unicodedata.normalize('NFC', base))
                response = self.download(created.id)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(header_name(response), unicodedata.normalize('NFC', base))
                header = response.headers['Content-Disposition']
                self.assertNotIn('\n', header)
                header.encode('latin-1')            # tiêu đề HTTP phải mã hóa được, không gây lỗi ở máy chủ/trình duyệt

    def test_the_ascii_fallback_name_keeps_the_letter_d_with_stroke_readable(self):
        created = self.stored(self.upload('Quyết định đã ký.pdf', pdf('FALLBACK')))
        header = self.download(created.id).headers['Content-Disposition']
        self.assertIn('filename="Quyet dinh da ky.pdf"', header)

    def test_a_very_long_name_is_shortened_but_keeps_its_extension_and_a_valid_header(self):
        long_name = 'Quyết định về việc bổ nhiệm ' * 12 + 'cuối.pdf'
        self.assertGreater(len(long_name), 250)
        created = self.stored(self.upload(long_name, pdf('LONG')))
        self.assertLessEqual(len(created.name), 150)
        self.assertTrue(created.name.endswith('.pdf'))
        response = self.download(created.id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(header_name(response), created.name)
        response.headers['Content-Disposition'].encode('latin-1')
