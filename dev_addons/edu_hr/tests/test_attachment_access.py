"""Đợt F2: tải file đính kèm theo phạm vi, file của chính chủ, log tải file kỷ luật (fail-closed).

Kiểm ở lớp logic `edu.hr.attachment.access` bằng người dùng thật; route HTTP kiểm ở test_attachment_routes.
"""
import base64
from datetime import timedelta
from unittest.mock import patch

from odoo.exceptions import AccessError
from odoo.tests import tagged

from .attachment_common import (
    ACCESS, FILE_MODELS, PNG_1X1, SCOPED_FILE_MODELS, AttachmentCase, make_file, pdf,
)
from .common import system_operation

OTHER_MODELS = ('edu.hr.transfer', 'edu.hr.concurrent.post', 'edu.hr.departure')


def short(model):
    return model.split('.')[-1]


@tagged('post_install', '-at_install', 'edu_hr')
class TestDownloadByRole(AttachmentCase):

    def test_head_downloads_appointment_and_reward_in_scope(self):
        for model in ('edu.hr.appointment', 'edu.hr.reward'):
            with self.subTest(model=model):
                record, attachment = self.files_a[model]
                att, found = self.assertDownloads(self.head_a, attachment)
                self.assertEqual((found._name, found.id), (model, record.id))
                self.assertEqual(att.raw, pdf('F2-F-A1-%s' % short(model)))

    def test_head_cannot_download_other_record_types(self):
        for model in ('edu.hr.discipline',) + OTHER_MODELS:
            with self.subTest(model=model):
                self.assertNoDownload(self.head_a, self.files_a[model][1].id)

    def test_rector_downloads_three_decision_types_of_anyone(self):
        for store in (self.files_a, self.files_b):
            for model in SCOPED_FILE_MODELS:
                with self.subTest(model=model, employee=store[model][0].employee_id.staff_code):
                    self.assertDownloads(self.rector, store[model][1])
            for model in OTHER_MODELS:
                with self.subTest(model=model, denied=True):
                    self.assertNoDownload(self.rector, store[model][1].id)

    def test_secretary_has_the_same_download_rights_as_head(self):
        self.make_secretary()
        for model in ('edu.hr.appointment', 'edu.hr.reward'):
            self.assertDownloads(self.secretary_user, self.files_a[model][1])
        for model in ('edu.hr.discipline',) + OTHER_MODELS:
            self.assertNoDownload(self.secretary_user, self.files_a[model][1].id)
        self.assertNoDownload(self.secretary_user, self.files_b['edu.hr.reward'][1].id)

    def test_hr_manager_follows_record_acl_and_admin_gets_all(self):
        for model in FILE_MODELS:
            self.assertDownloads(self.env.ref('base.user_admin'), self.files_a[model][1])
        for model in FILE_MODELS:
            if model == 'edu.hr.departure':
                self.assertNoDownload(self.manager, self.files_a[model][1].id)     # ACL chỉ dành cho quản trị
            else:
                self.assertDownloads(self.manager, self.files_a[model][1])

    def test_plain_user_without_scope_is_denied_everything(self):
        for store in (self.files_a, self.files_b):
            for model in FILE_MODELS:
                with self.subTest(model=model):
                    self.assertNoDownload(self.plain, store[model][1].id)


@tagged('post_install', '-at_install', 'edu_hr')
class TestDownloadIsolation(AttachmentCase):

    def test_no_leak_between_faculties(self):
        for model in FILE_MODELS:
            with self.subTest(model=model):
                self.assertNoDownload(self.head_a, self.files_b[model][1].id)
                self.assertNoDownload(self.head_b, self.files_a[model][1].id)
        self.assertDownloads(self.head_b, self.files_b['edu.hr.reward'][1])

    def test_subject_head_does_not_reach_parent_or_sibling_files(self):
        sibling = make_file(self.env, 'edu.hr.reward', self.emp_a2, 'SIB')
        parent = make_file(self.env, 'edu.hr.reward', self.emp_fac_a, 'PAR')
        for _record, attachment in (sibling, parent):
            self.assertNoDownload(self.deputy_sa, attachment.id)      # bộ môn A1 không thấy bộ môn A2 hay khoa A
            self.assertDownloads(self.head_a, attachment)             # khoa thấy bộ môn con và chính khoa
        self.assertDownloads(self.deputy_sa, self.files_a['edu.hr.reward'][1])
        self.assertNoDownload(self.deputy_sa, self.files_b['edu.hr.reward'][1].id)

    def test_concurrent_only_gives_appointment_files_of_own_units_only(self):
        post, _att = make_file(self.env, 'edu.hr.concurrent.post', self.emp_a, 'KNB', department_id=self.faculty_b.id)
        here = make_file(self.env, 'edu.hr.appointment', self.emp_a, 'AP-B', department_id=self.faculty_b.id)
        self.assertDownloads(self.head_b, here[1])
        for model in ('edu.hr.appointment', 'edu.hr.reward', 'edu.hr.discipline', 'edu.hr.transfer',
                      'edu.hr.concurrent.post', 'edu.hr.departure'):
            with self.subTest(model=model):           # tệp của đơn vị chính (khoa A) không lộ cho khoa B
                self.assertNoDownload(self.head_b, self.files_a[model][1].id)
        self.assertNoDownload(self.head_b, post.attachment_ids.id)
        # kiêm nhiệm chưa hiệu lực hoặc đã kết thúc: không còn quyền
        post.write({'date_from': self.today + timedelta(days=1)})
        self.assertNoDownload(self.head_b, here[1].id)
        post.write({'date_from': self.today - timedelta(days=3), 'date_to': self.today - timedelta(days=1)})
        self.assertNoDownload(self.head_b, here[1].id)

    def test_concurrent_only_secretary_cannot_download_discipline_or_reward(self):
        make_file(self.env, 'edu.hr.concurrent.post', self.emp_a, 'KNB2', department_id=self.faculty_b.id)
        self.make_secretary(self.faculty_b)
        for model in ('edu.hr.reward', 'edu.hr.discipline'):
            self.assertNoDownload(self.secretary_user, self.files_a[model][1].id)

    def test_after_transfer_former_head_loses_files_at_once(self):
        files = [self.files_a['edu.hr.reward'][1], self.files_a['edu.hr.appointment'][1]]
        for attachment in files:
            self.assertDownloads(self.head_a, attachment)
            self.assertNoDownload(self.head_b, attachment.id)
        self.emp_a.create_version({'date_version': self.today, 'department_id': self.subject_b.id}).write({
            'department_id': self.subject_b.id})
        for attachment in files:
            self.assertNoDownload(self.head_a, attachment.id)
            self.assertDownloads(self.head_b, attachment)

    def test_expired_archived_or_suspended_grant_blocks_files(self):
        attachment = self.files_a['edu.hr.reward'][1]
        self.assertDownloads(self.head_a, attachment)
        self.grant_head_a.write({'date_from': self.today - timedelta(days=4),
                                 'date_to': self.today - timedelta(days=1)})
        self.assertNoDownload(self.head_a, attachment.id)
        self.grant_head_a.write({'date_to': False})
        self.assertDownloads(self.head_a, attachment)
        self.grant_head_a.active = False
        self.assertNoDownload(self.head_a, attachment.id)
        self.grant_head_a.active = True
        self.head_a.group_ids = [(4, self.env.ref('hr.group_hr_user').id)]       # quyền HR rộng: quyền phạm vi tạm treo
        self.assertNoDownload(self.head_a, attachment.id)

    def test_archived_employee_files_are_hidden_from_scoped_roles(self):
        attachment = self.files_a['edu.hr.reward'][1]
        self.emp_a.active = False
        self.assertNoDownload(self.head_a, attachment.id)
        self.assertNoDownload(self.rector, attachment.id)

    def test_employee_without_main_unit_is_hidden(self):
        unplaced = self.env['hr.employee'].create({'name': 'Chưa đơn vị F2', 'staff_code': 'F2-NOUNIT', 'is_lecturer': True})
        _record, attachment = make_file(self.env, 'edu.hr.reward', unplaced, 'NOUNIT')
        self.assertNoDownload(self.head_a, attachment.id)
        self.assertDownloads(self.rector, attachment)       # BGH đọc toàn trường


@tagged('post_install', '-at_install', 'edu_hr')
class TestGuessingAttachmentIds(AttachmentCase):

    def message_of(self, user, attachment_id):
        with self.assertRaises(AccessError) as caught:
            with self.env.cr.savepoint():
                self.access(user).authorize_download(attachment_id)
        return str(caught.exception)

    def test_other_peoples_files_and_missing_ids_look_the_same(self):
        existing_forbidden = self.files_b['edu.hr.reward'][1].id
        missing = self.env['ir.attachment'].sudo().search([], order='id desc', limit=1).id + 1000
        expected = self.message_of(self.head_a, existing_forbidden)
        for attachment_id in (missing, 0, -1, 1.5, '1', None, True, [1], {'id': 1}, 2 ** 63):
            with self.subTest(attachment_id=attachment_id):
                self.assertEqual(self.message_of(self.head_a, attachment_id), expected)

    def test_every_foreign_file_id_is_rejected(self):
        for store in (self.files_a, self.files_b):
            for model, (_record, attachment) in store.items():
                with self.subTest(model=model, owner=_record.employee_id.staff_code):
                    allowed = store is self.files_a and model in ('edu.hr.appointment', 'edu.hr.reward')
                    if allowed:
                        self.assertDownloads(self.head_a, attachment)
                    else:
                        self.assertNoDownload(self.head_a, attachment.id)

    def test_attachments_that_do_not_belong_to_a_record_are_rejected(self):
        env = self.env
        record = self.files_a['edu.hr.reward'][0]
        loose = env['ir.attachment'].create({
            'name': 'roi.pdf', 'raw': pdf('LOOSE'), 'res_model': 'edu.hr.reward', 'res_id': record.id})
        self.assertNoDownload(self.head_a, loose.id)             # khớp res_model/res_id nhưng không nằm trong attachment_ids
        other = self.files_a['edu.hr.appointment'][0]
        moved = self.files_a['edu.hr.reward'][1]
        moved.sudo().write({'res_id': other.id})                  # nằm trong attachment_ids nhưng res_id lệch
        self.assertNoDownload(self.head_a, moved.id)
        foreign_model = env['ir.attachment'].create({
            'name': 'u.pdf', 'raw': pdf('USR'), 'res_model': 'res.users', 'res_id': env.user.id})
        self.assertNoDownload(self.head_a, foreign_model.id)
        self.assertNoDownload(self.rector, foreign_model.id)
        self.assertNoDownload(self.manager, foreign_model.id)     # ngay cả Phụ trách: model ngoài danh sách cho phép

    def test_field_binary_attachments_are_rejected(self):
        record = self.files_a['edu.hr.reward'][0]
        avatar = self.env['ir.attachment'].create({
            'name': 'a.png', 'raw': PNG_1X1, 'res_model': 'edu.hr.reward', 'res_id': record.id,
            'res_field': 'attachment_ids'})
        record.write({'attachment_ids': [(4, avatar.id)]})
        self.assertNoDownload(self.head_a, avatar.id)
        self.assertNoDownload(self.manager, avatar.id)

    def test_employee_photo_attachment_is_not_reachable(self):
        self.emp_a.image_1920 = base64.b64encode(PNG_1X1)
        self.env.flush_all()
        photos = self.env['ir.attachment'].sudo().search([
            ('res_model', '=', 'hr.employee'), ('res_id', '=', self.emp_a.id), ('res_field', '!=', False)])
        for photo in photos:
            self.assertNoDownload(self.head_a, photo.id)
            self.assertNoDownload(self.rector, photo.id)


@tagged('post_install', '-at_install', 'edu_hr')
class TestSelfDownload(AttachmentCase):
    """Chính chủ: khen thưởng, bổ nhiệm, điều chuyển, kiêm nhiệm, kỷ luật của mình; không có nghỉ việc."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.emp_self = env['hr.employee'].create({
            'name': 'Chính chủ F2', 'staff_code': 'F2-SELF', 'is_lecturer': True,
            'department_id': cls.subject_a.id, 'user_id': cls.plain.id})
        admin = env.ref('base.user_admin')
        cls.mine = {}
        for model in FILE_MODELS:
            extra = {}
            if model == 'edu.hr.transfer':
                extra = {'department_to': cls.center.id}
            if model == 'edu.hr.concurrent.post':
                extra = {'department_id': cls.faculty_b.id}      # khác đơn vị đến của điều chuyển (quy tắc xung đột)
            cls.mine[model] = make_file(
                env, model, cls.emp_self, 'SELF-%s' % short(model),
                owner=admin if model == 'edu.hr.departure' else None, **extra)
            if model == 'edu.hr.transfer':      # Đợt I1: trạng thái chỉ đổi qua nút hoặc thao tác hệ thống
                with system_operation(env):
                    cls.mine[model][0].write({'state': 'confirmed'})

    def test_self_downloads_five_types_but_not_departure(self):
        for model in ('edu.hr.reward', 'edu.hr.appointment', 'edu.hr.discipline',
                      'edu.hr.transfer', 'edu.hr.concurrent.post'):
            with self.subTest(model=model):
                att, record = self.assertDownloads(self.plain, self.mine[model][1])
                self.assertEqual(att.raw, pdf('SELF-%s' % short(model)))
        self.assertNoDownload(self.plain, self.mine['edu.hr.departure'][1].id)

    def test_only_final_transfer_decisions_are_visible(self):
        transfer, attachment = self.mine['edu.hr.transfer']
        for state, visible in (('draft', False), ('cancelled', False), ('confirmed', True),
                               ('applied', True), ('superseded', True)):
            with self.subTest(state=state):
                with system_operation(self.env):
                    transfer.write({'state': state})
                if visible:
                    self.assertDownloads(self.plain, attachment)
                else:
                    self.assertNoDownload(self.plain, attachment.id)

    def test_self_cannot_download_other_peoples_files_even_in_same_unit(self):
        for store in (self.files_a, self.files_b):
            for model, (_record, attachment) in store.items():
                with self.subTest(model=model, owner=_record.employee_id.staff_code):
                    self.assertNoDownload(self.plain, attachment.id)

    def test_user_without_linked_employee_is_denied(self):
        orphan = self._make_user('f2_orphan', [self.env.ref('edu_hr.group_edu_hr_lecturer').id])
        for model in FILE_MODELS:
            self.assertNoDownload(orphan, self.mine[model][1].id)

    def test_archived_own_profile_is_denied(self):
        self.emp_self.active = False
        for model in ('edu.hr.reward', 'edu.hr.discipline'):
            self.assertNoDownload(self.plain, self.mine[model][1].id)

    def test_head_who_is_also_an_employee_keeps_self_rights_only_for_own_files(self):
        mine = self.env['hr.employee'].create({
            'name': 'Trưởng khoa tự xem', 'staff_code': 'F2-HEADSELF', 'is_lecturer': True,
            'department_id': self.subject_a.id, 'user_id': self.head_a.id})
        _record, own_discipline = make_file(self.env, 'edu.hr.discipline', mine, 'HEAD-OWN-DISC')
        self.assertDownloads(self.head_a, own_discipline)                       # file kỷ luật của chính mình: được
        self.assertNoDownload(self.head_a, self.files_a['edu.hr.discipline'][1].id)   # của người khác trong khoa: không

    def test_personal_page_lists_only_own_decision_files(self):
        transfer, _att = self.mine['edu.hr.transfer']
        make_file(self.env, 'edu.hr.transfer', self.emp_self, 'SELF-DRAFT', department_to=self.center.id,
                  effective_date=self.today + timedelta(days=60), state='draft')
        page = self.env['edu.hr.personal.view'].with_user(self.plain).get_personal_page()
        files = page['decision_files']
        self.assertEqual({item['kind'] for item in files},
                         {'reward', 'appointment', 'discipline', 'transfer', 'concurrent'})
        self.assertEqual(len(files), 5)                          # không có Nghỉ việc, không có điều chuyển Nháp
        allowed_ids = {self.mine[model][1].id for model in self.mine if model != 'edu.hr.departure'}
        self.assertEqual({item['id'] for item in files}, allowed_ids)
        for item in files:
            self.assertEqual(set(item), {'id', 'name', 'kind', 'label', 'decision_no'})
            self.assertTrue(item['label'])
        self.assertNotIn('departure', repr(files))

    def test_personal_page_does_not_show_files_of_other_people(self):
        other_user = self._make_user('f2_other', [self.env.ref('edu_hr.group_edu_hr_lecturer').id])
        self.emp_a2.user_id = other_user
        make_file(self.env, 'edu.hr.reward', self.emp_a2, 'OTHER-OWN')
        page = self.env['edu.hr.personal.view'].with_user(other_user).get_personal_page()
        names = {item['name'] for item in page['decision_files']}
        self.assertEqual(names, {'OTHER-OWN.pdf'})
        mine = self.env['edu.hr.personal.view'].with_user(self.plain).get_personal_page()['decision_files']
        self.assertNotIn('OTHER-OWN.pdf', {item['name'] for item in mine})


@tagged('post_install', '-at_install', 'edu_hr')
class TestDisciplineDownloadLog(AttachmentCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.emp_self = cls.env['hr.employee'].create({
            'name': 'Kỷ luật F2', 'staff_code': 'F2-LOG', 'is_lecturer': True,
            'department_id': cls.subject_a.id, 'user_id': cls.plain.id})
        cls.discipline = make_file(cls.env, 'edu.hr.discipline', cls.emp_self, 'LOG-DISC', name='quyet-dinh-ky-luat.pdf')

    def log_rows(self):
        return self.env['edu.hr.audit.log'].sudo().search([('source', '=', 'download')], order='id')

    def test_each_discipline_download_writes_one_log_row(self):
        before = len(self.log_rows())
        for user in (self.plain, self.rector, self.env.ref('base.user_admin'), self.manager):
            with self.subTest(user=user.login):
                self.assertDownloads(user, self.discipline[1])
        rows = self.log_rows()[before:]
        self.assertEqual(len(rows), 4)
        self.assertEqual(set(rows.mapped('user_id')),
                         {self.plain, self.rector, self.env.ref('base.user_admin'), self.manager})
        for row in rows:
            self.assertEqual((row.employee_id, row.staff_code, row.new_value, row.field_name),
                             (self.emp_self, 'F2-LOG', 'quyet-dinh-ky-luat.pdf', 'attachment.download'))
            self.assertIn('Kỷ luật', row.field_label)
            self.assertEqual(row.action, 'write')

    def test_downloading_twice_logs_twice(self):
        before = len(self.log_rows())
        self.assertDownloads(self.plain, self.discipline[1])
        self.assertDownloads(self.plain, self.discipline[1])
        self.assertEqual(len(self.log_rows()) - before, 2)

    def test_other_file_types_are_not_logged(self):
        before = len(self.log_rows())
        for model in ('edu.hr.reward', 'edu.hr.appointment'):
            _record, attachment = make_file(self.env, model, self.emp_self, 'NOLOG-%s' % short(model))
            self.assertDownloads(self.plain, attachment)
            self.assertDownloads(self.rector, attachment)
        self.assertEqual(len(self.log_rows()), before)

    def test_denied_download_is_not_logged(self):
        before = len(self.log_rows())
        self.assertNoDownload(self.head_a, self.discipline[1].id)             # trưởng khoa không được tải kỷ luật
        self.assertNoDownload(self.head_b, self.discipline[1].id)
        other = self._make_user('f2_nolog', [self.env.ref('edu_hr.group_edu_hr_lecturer').id])
        self.assertNoDownload(other, self.discipline[1].id)
        self.assertEqual(len(self.log_rows()), before)

    def test_logging_failure_blocks_the_discipline_file_fail_closed(self):
        audit_class = type(self.env['edu.hr.audit.log'])
        with patch.object(audit_class, 'create', side_effect=RuntimeError('log hỏng')):
            for user in (self.plain, self.rector):
                with self.assertRaises(Exception):
                    with self.env.cr.savepoint():
                        self.access(user).authorize_download(self.discipline[0].attachment_ids.id)
        # tải file khác không bị ảnh hưởng vì không ghi log
        _record, attachment = make_file(self.env, 'edu.hr.reward', self.emp_self, 'NOLOG-F')
        with patch.object(audit_class, 'create', side_effect=RuntimeError('log hỏng')):
            self.assertDownloads(self.plain, attachment)

    def test_log_is_not_readable_or_editable_by_scoped_users(self):
        self.assertDownloads(self.plain, self.discipline[1])
        row = self.log_rows()[-1:]
        for user in (self.plain, self.head_a, self.rector):
            self.deny(self.env['edu.hr.audit.log'].with_user(user).search, [])
        self.deny(row.with_user(self.manager).write, {'new_value': 'sửa'})
        self.deny(row.with_user(self.manager).unlink)
        self.deny(self.env['edu.hr.audit.log'].with_user(self.manager).create, {
            'employee_id': self.emp_self.id, 'action': 'write', 'source': 'download'})
