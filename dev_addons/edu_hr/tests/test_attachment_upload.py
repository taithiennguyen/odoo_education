"""Đợt F2: tải lên theo phạm vi (logic), trần 11 MB kiểm trước khi đọc nội dung, làm sạch tên tệp,
dọn tệp mồ côi, danh sách tệp trong dòng quá trình của RPC F1."""
import re
import urllib.parse
from datetime import timedelta
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from .attachment_common import (
    FILE_MODELS, PNG_1X1, SCOPED_FILE_MODELS, AttachmentCase, http_files, make_file, pdf,
)

MB = 1024 * 1024


class FakeRequest:
    """Giả httprequest: chạm vào `.files` (tức là đọc nội dung) là lỗi."""

    def __init__(self, content_length):
        self.content_length = content_length
        self.touched = False

    @property
    def files(self):
        self.touched = True
        raise AssertionError('Nội dung không được đọc trước khi kiểm Content-Length')


@tagged('post_install', '-at_install', 'edu_hr')
class TestHttpFilesHelpers(TransactionCase):

    def test_ceiling_is_11_mb(self):
        self.assertEqual(http_files().MAX_UPLOAD_REQUEST_BYTES, 11 * MB)

    def test_oversize_is_rejected_before_the_body_is_read(self):
        from werkzeug.exceptions import LengthRequired, RequestEntityTooLarge
        module = http_files()
        for length in (11 * MB + 1, 12 * MB, 500 * MB, 2 ** 40):
            with self.subTest(length=length):
                request = FakeRequest(length)
                with self.assertRaises(RequestEntityTooLarge):
                    module.check_upload_size(request)
                self.assertFalse(request.touched)
        request = FakeRequest(None)                       # không có Content-Length (chunked): không đoán được kích thước
        with self.assertRaises(LengthRequired):
            module.check_upload_size(request)
        self.assertFalse(request.touched)

    def test_sizes_up_to_the_ceiling_pass_without_reading_the_body(self):
        module = http_files()
        for length in (0, 1, 1024, 10 * MB, 11 * MB):
            with self.subTest(length=length):
                request = FakeRequest(length)
                module.check_upload_size(request)
                self.assertFalse(request.touched)

    HOSTILE_NAMES = (
        'quyết định"; filename="evil.exe', 'a\r\nX-Injected: 1.pdf', 'tệp\x00\x1f\x7f.pdf',
        '../../etc/passwd.pdf', '..\\..\\windows\\system32\\x.pdf', 'dấu "ngoặc" kép.pdf',
        'a;b,c.pdf', '"', '\r\n', '.pdf', '   ', 'x' * 500 + '.pdf', 'Quyết định số 5/QĐ-ĐHSPKT.pdf',
    )

    def test_safe_filename_strips_control_characters_quotes_and_paths(self):
        module = http_files()
        for name in self.HOSTILE_NAMES:
            with self.subTest(name=name):
                clean = module.safe_filename(name)
                self.assertTrue(clean)
                self.assertLessEqual(len(clean), 150)
                self.assertFalse(re.search(r'[\x00-\x1f\x7f"\\/]', clean), repr(clean))
        self.assertTrue(module.safe_filename('x' * 500 + '.pdf').endswith('.pdf'))
        self.assertEqual(module.safe_filename('dấu "ngoặc" kép.pdf'), 'dấu _ngoặc_ kép.pdf')
        self.assertEqual(module.safe_filename('../../etc/passwd.pdf'), 'passwd.pdf')
        self.assertEqual(module.safe_filename(None), 'tep-dinh-kem')
        self.assertEqual(module.safe_filename('\r\n'), 'tep-dinh-kem')

    HEADER = re.compile(r"attachment; filename=\"[^\"\\\x00-\x1f\x7f]*\"; filename\*=UTF-8''[A-Za-z0-9%._~-]*")

    def test_content_disposition_is_a_single_safe_header_line(self):
        module = http_files()
        for name in self.HOSTILE_NAMES:
            with self.subTest(name=name):
                header = module.content_disposition(name)
                self.assertRegex(header, self.HEADER)
                self.assertNotRegex(header, r'[\r\n\x00-\x1f\x7f]')
                self.assertEqual(header.count('"'), 2)               # chỉ hai dấu nháy bao tên
                header.encode('ascii')                                # toàn ASCII
                encoded = header.split("filename*=UTF-8''")[1]
                self.assertEqual(urllib.parse.unquote(encoded), module.safe_filename(name))

    def test_content_disposition_never_inlines(self):
        self.assertTrue(http_files().content_disposition('a.pdf').startswith('attachment;'))
        self.assertNotIn('inline', http_files().content_disposition('inline.pdf').split(';')[0])


@tagged('post_install', '-at_install', 'edu_hr')
class TestUploadByRole(AttachmentCase):

    def test_head_uploads_to_appointment_and_reward_in_scope(self):
        for model in ('edu.hr.appointment', 'edu.hr.reward'):
            with self.subTest(model=model):
                record = self.files_a[model][0]
                before = len(record.attachment_ids)
                result = self.upload(self.head_a, model, record.id, 'them-moi.pdf', pdf('UP-%s' % model))
                self.assertEqual(set(result), {'id', 'name'})
                attachment = self.env['ir.attachment'].browse(result['id'])
                self.assertEqual((attachment.res_model, attachment.res_id), (model, record.id))
                self.assertIn(attachment, record.attachment_ids)
                self.assertEqual(len(record.attachment_ids), before + 1)
                self.assertEqual((attachment.create_uid, attachment.raw, attachment.name),
                                 (self.head_a, pdf('UP-%s' % model), 'them-moi.pdf'))
                self.assertDownloads(self.head_a, attachment)
                self.assertTrue(self.env['edu.hr.audit.log'].search_count([
                    ('employee_id', '=', record.employee_id.id), ('source', '=', 'attachment'),
                    ('user_id', '=', self.head_a.id), ('new_value', '=', 'them-moi.pdf')]))

    def test_head_denied_for_other_types_and_other_units(self):
        denied = [self.files_a[model][0] for model in ('edu.hr.discipline',) + (
            'edu.hr.transfer', 'edu.hr.concurrent.post', 'edu.hr.departure')]
        denied += [self.files_b[model][0] for model in ('edu.hr.appointment', 'edu.hr.reward')]
        for record in denied:
            with self.subTest(model=record._name, owner=record.employee_id.staff_code):
                before = self.attachment_count(record._name, record)
                self.deny(self.upload, self.head_a, record._name, record.id)
                self.assertEqual(self.attachment_count(record._name, record), before)

    def test_secretary_can_upload_like_head_but_not_discipline(self):
        self.make_secretary()
        record = self.files_a['edu.hr.reward'][0]
        self.assertTrue(self.upload(self.secretary_user, record._name, record.id)['id'])
        self.deny(self.upload, self.secretary_user, 'edu.hr.discipline', self.files_a['edu.hr.discipline'][0].id)

    def test_rector_uploads_only_to_records_it_entered(self):
        profiles = self.profiles(self.rector)
        for model in SCOPED_FILE_MODELS:
            with self.subTest(model=model):
                values = self.values(model, **({'department_id': self.center.id} if model == 'edu.hr.appointment' else {}))
                row = profiles.create_process(self.emp_b.id, model, values)
                self.assertTrue(self.upload(self.rector, model, row['id'])['id'])
                foreign = self.files_a[model][0]
                self.deny(self.upload, self.rector, model, foreign.id)
        for model in ('edu.hr.transfer', 'edu.hr.concurrent.post', 'edu.hr.departure'):
            self.deny(self.upload, self.rector, model, self.files_a[model][0].id)

    def test_manager_and_plain_users_cannot_use_the_scoped_upload(self):
        record = self.files_a['edu.hr.reward'][0]
        for user in (self.manager, self.env.ref('base.user_admin'), self.plain):
            with self.subTest(user=user.login):
                self.deny(self.upload, user, record._name, record.id)

    def test_concurrent_only_coverage_cannot_upload(self):
        make_file(self.env, 'edu.hr.concurrent.post', self.emp_a, 'KNB-UP', department_id=self.faculty_b.id)
        appointment, _att = make_file(self.env, 'edu.hr.appointment', self.emp_a, 'AP-UP',
                                      department_id=self.faculty_b.id)
        self.assertDownloads(self.head_b, appointment.attachment_ids)
        self.deny(self.upload, self.head_b, appointment._name, appointment.id)
        self.deny(self.upload, self.head_b, 'edu.hr.reward', self.files_a['edu.hr.reward'][0].id)

    def test_self_and_role_holders_are_protected(self):
        own = self.env['hr.employee'].create({
            'name': 'Trưởng khoa F2', 'staff_code': 'F2-OWNUP', 'is_lecturer': True,
            'department_id': self.subject_a.id, 'user_id': self.head_a.id})
        deputy = self.env['hr.employee'].create({
            'name': 'Phó bộ môn F2', 'staff_code': 'F2-DEPUP', 'is_lecturer': True,
            'department_id': self.subject_a.id, 'user_id': self.deputy_sa.id})
        for employee in (own, deputy):
            record, _att = make_file(self.env, 'edu.hr.reward', employee, 'PROT-%s' % employee.staff_code)
            with self.subTest(employee=employee.staff_code):
                self.deny(self.upload, self.head_a, record._name, record.id)

    def test_expired_grant_or_transfer_out_blocks_upload(self):
        record = self.files_a['edu.hr.reward'][0]
        self.assertTrue(self.upload(self.head_a, record._name, record.id)['id'])
        self.emp_a.create_version({'date_version': self.today, 'department_id': self.subject_b.id}).write({
            'department_id': self.subject_b.id})
        self.deny(self.upload, self.head_a, record._name, record.id)
        self.assertTrue(self.upload(self.head_b, record._name, record.id)['id'])
        self.grant_head_b.write({'date_from': self.today - timedelta(days=4), 'date_to': self.today - timedelta(days=1)})
        self.deny(self.upload, self.head_b, record._name, record.id)

    def test_model_whitelist_and_record_ids_are_validated(self):
        record = self.files_a['edu.hr.reward'][0]
        for model in ('res.users', 'hr.employee', 'ir.attachment', 'edu.hr.salary.history', '', None, 5,
                      ['edu.hr.reward'], 'edu.hr.process.mixin'):
            with self.subTest(model=model):
                self.deny(self.upload, self.head_a, model, record.id)
        for record_id in (0, -1, '1', None, True, 1.5, [record.id], 987654321):
            with self.subTest(record_id=record_id):
                self.deny(self.upload, self.head_a, 'edu.hr.reward', record_id)

    def test_grant_id_of_another_user_is_rejected(self):
        record = self.files_a['edu.hr.reward'][0]
        self.deny(self.upload, self.head_a, record._name, record.id, grant_id=self.grant_head_b.id)
        self.assertTrue(self.upload(self.head_a, record._name, record.id, grant_id=self.grant_head_a.id)['id'])


@tagged('post_install', '-at_install', 'edu_hr')
class TestUploadFileChecks(AttachmentCase):

    def setUp(self):
        super().setUp()
        self.record = self.files_a['edu.hr.reward'][0]

    def state(self):
        return (len(self.record.attachment_ids),
                self.env['ir.attachment'].sudo().search_count([('res_model', '=', 'edu.hr.reward')]),
                self.env['edu.hr.audit.log'].sudo().search_count([('source', '=', 'attachment')]))

    def test_invalid_files_are_rejected_and_leave_nothing_behind(self):
        cases = (
            ('lon.pdf', pdf('BIG') + b'0' * (10 * MB)),            # > 10 MB
            ('chay.exe', pdf('X')), ('kep.exe.pdf', pdf('X')), ('web.html', b'<html></html>'),
            ('gia-mao.pdf', PNG_1X1), ('anh.png', pdf('X')), ('rong.pdf', b''),
            ('khong-duoi', pdf('X')), ('', pdf('X')), (None, pdf('X')), (5, pdf('X')),
            ('str.pdf', 'không phải bytes'), ('none.pdf', None),
        )
        before = self.state()
        for name, raw in cases:
            with self.subTest(name=name, size=len(raw) if isinstance(raw, (bytes, str)) else None):
                self.deny(self.upload, self.head_a, self.record._name, self.record.id, name, raw, exc=UserError)
        self.assertEqual(self.state(), before)

    def test_valid_image_and_pdf_are_accepted(self):
        self.assertTrue(self.upload(self.head_a, self.record._name, self.record.id, 'anh.png', PNG_1X1)['id'])
        self.assertTrue(self.upload(self.head_a, self.record._name, self.record.id, 'ok.pdf', pdf('OK'))['id'])

    def test_stored_name_is_sanitised(self):
        result = self.upload(self.head_a, self.record._name, self.record.id, '../x"y\r\nz.pdf', pdf('N'))
        self.assertFalse(re.search(r'[\x00-\x1f\x7f"\\/]', result['name']), repr(result['name']))
        self.assertTrue(result['name'].endswith('.pdf'))
        self.assertEqual(self.env['ir.attachment'].browse(result['id']).name, result['name'])

    def test_at_most_ten_files_per_record(self):
        for index in range(10 - len(self.record.attachment_ids)):
            self.upload(self.head_a, self.record._name, self.record.id, 'n%s.pdf' % index, pdf('N%s' % index))
        self.assertEqual(len(self.record.attachment_ids), 10)
        before = self.state()
        self.deny(self.upload, self.head_a, self.record._name, self.record.id, 'qua.pdf', pdf('Q'), exc=UserError)
        self.assertEqual(self.state(), before)

    def test_orphan_file_is_cleaned_when_linking_fails(self):
        from odoo.addons.edu_hr.models.attachment import EduHrAttachmentMixin
        attachment_class = type(self.env['ir.attachment'])
        original = attachment_class._file_delete
        deleted = []

        def spy(model, fname):
            deleted.append(fname)
            return original(model, fname)

        before = self.state()
        with patch.object(EduHrAttachmentMixin, '_edu_hr_audit_attachments', side_effect=RuntimeError('lỗi gắn tệp')), \
                patch.object(attachment_class, '_file_delete', spy):
            with self.assertRaises(RuntimeError):
                with self.env.cr.savepoint():
                    self.upload(self.head_a, self.record._name, self.record.id, 'mo-coi.pdf', pdf('ORPHAN'))
        self.assertEqual(self.state(), before)                      # bản ghi không đổi, không còn ir.attachment
        self.assertFalse(self.env['ir.attachment'].sudo().search([('name', '=', 'mo-coi.pdf')]))
        self.assertTrue(deleted, 'tệp vật lý trong filestore phải được đánh dấu dọn')


@tagged('post_install', '-at_install', 'edu_hr')
class TestProcessRowsExposeFiles(AttachmentCase):

    def rows(self, user, employee, model, grant_id=False):
        return self.profiles(user).list_processes(employee.id, model, grant_id)['rows']

    def test_rows_carry_attachments_and_upload_flag(self):
        record, attachment = self.files_a['edu.hr.reward']
        row = self.rows(self.head_a, self.emp_a, 'edu.hr.reward')[0]
        self.assertEqual(row['attachments'], [{'id': attachment.id, 'name': attachment.name}])
        self.assertTrue(row['can_upload'])
        self.assertEqual(set(row['attachments'][0]), {'id', 'name'})

    def test_models_without_files_and_read_only_rows_cannot_upload(self):
        self.make_record('edu.hr.training', self.emp_a)
        row = self.rows(self.head_a, self.emp_a, 'edu.hr.training')[0]
        self.assertEqual((row['attachments'], row['can_upload']), ([], False))

    def test_rector_sees_discipline_files_but_uploads_only_to_own_records(self):
        foreign = self.rows(self.rector, self.emp_a, 'edu.hr.discipline')[0]
        self.assertEqual(len(foreign['attachments']), 1)
        self.assertFalse(foreign['can_upload'])
        own = self.profiles(self.rector).create_process(self.emp_a.id, 'edu.hr.discipline', self.values('edu.hr.discipline'))
        row = next(item for item in self.rows(self.rector, self.emp_a, 'edu.hr.discipline') if item['id'] == own['id'])
        self.assertTrue(row['can_upload'])

    def test_concurrent_only_rows_list_scoped_appointment_files_without_upload(self):
        make_file(self.env, 'edu.hr.concurrent.post', self.emp_a, 'KNB-ROW', department_id=self.faculty_b.id)
        _record, attachment = make_file(self.env, 'edu.hr.appointment', self.emp_a, 'AP-ROW',
                                        department_id=self.faculty_b.id)
        rows = self.rows(self.head_b, self.emp_a, 'edu.hr.appointment')
        self.assertEqual([row['attachments'] for row in rows], [[{'id': attachment.id, 'name': attachment.name}]])
        self.assertFalse(rows[0]['can_upload'])
