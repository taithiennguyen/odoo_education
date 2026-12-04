import io
import zipfile

from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged

from .common import EduHrCase

PDF = b'%PDF-1.4\n%edu_hr test\n1 0 obj\n<<>>\nendobj\n'
PNG = b'\x89PNG\r\n\x1a\n' + b'\x00' * 64
EXE = b'MZ\x90\x00\x03\x00\x00\x00' + b'\x00' * 64
MAX_BYTES = 10 * 1024 * 1024


def zip_bytes(*names):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for name in names:
            z.writestr(name, '<x/>')
    return buf.getvalue()


DOCX = zip_bytes('[Content_Types].xml', 'word/document.xml')
XLSX = zip_bytes('[Content_Types].xml', 'xl/workbook.xml')


class AttachmentCase(EduHrCase):
    """Dựng nhân sự, người phụ trách thứ hai và các hàm tạo bản ghi/tệp dùng chung."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.manager2 = cls._make_user(
            'hr_manager_test2', [env.ref('edu_hr.group_edu_hr_manager').id])
        cls.dept = env['hr.department'].create({'name': 'Khoa Đính Kèm', 'unit_code': 'KDK'})
        cls.emp = env['hr.employee'].create({
            'name': 'Nhân Sự Đính Kèm', 'staff_code': '9700', 'work_email': 'dk1@t.vn',
            'is_lecturer': True, 'is_staff': True, 'department_id': cls.dept.id,
        })
        cls.emp2 = env['hr.employee'].create({
            'name': 'Nhân Sự Đính Kèm Hai', 'staff_code': '9701', 'work_email': 'dk2@t.vn',
            'is_staff': True, 'department_id': cls.dept.id,
        })

    def upload(self, user=None, name='qd.pdf', raw=PDF, model='edu.hr.reward', res_id=0, **extra):
        """Giống controller /web/binary/upload_attachment: tạo tệp theo model, res_id = 0."""
        return self.env['ir.attachment'].with_user(user or self.manager).create(dict(
            {'name': name, 'raw': raw, 'res_model': model, 'res_id': res_id}, **extra))

    def reward(self, employee=None, user=None, **vals):
        return self.env['edu.hr.reward'].with_user(user or self.manager).create(dict(
            {'employee_id': (employee or self.emp).id, 'decision_no': 'QD-DK'}, **vals))

    def audit_rows(self, employee=None):
        return self.env['edu.hr.audit.log'].sudo().search([
            ('employee_id', '=', (employee or self.emp).id), ('source', '=', 'attachment')])


@tagged('post_install', '-at_install', 'edu_hr')
class TestProcessAttachments(AttachmentCase):
    """Đính kèm bằng ir.attachment gốc: gán đúng bản ghi, không chiếm file người khác, kiểm tệp."""

    # ---- gán tệp vào bản ghi ----
    def test_own_unattached_upload_is_claimed_by_new_record(self):
        att = self.upload()
        self.assertFalse(att.res_id)
        rec = self.reward(attachment_ids=[(6, 0, att.ids)])
        att = att.sudo()
        self.assertEqual((att.res_model, att.res_id), ('edu.hr.reward', rec.id))
        self.assertEqual(rec.attachment_ids, att)

    def test_each_model_accepts_attachment_after_save(self):
        """Cả 6 model: lưu bản ghi trước rồi gắn tệp (hoặc tệp tải lên khi res_id đã đúng)."""
        dept2 = self.env['hr.department'].create({'name': 'Khoa Hai', 'unit_code': 'KDK2'})
        records = {
            'edu.hr.appointment': {'decision_no': 'QD-B'},
            'edu.hr.reward': {'decision_no': 'QD-R'},
            'edu.hr.discipline': {'decision_no': 'QD-D'},
            'edu.hr.transfer': {'department_to': dept2.id, 'decision_no': 'QD-T'},
            'edu.hr.concurrent.post': {
                'department_id': dept2.id, 'date_from': '2025-01-01', 'decision_no': 'QD-KN',
                'position_id': self.env['edu.hr.position'].create({'name': 'Chức vụ đính kèm KN'}).id},
        }
        for model, vals in records.items():
            rec = self.env[model].with_user(self.manager).create(dict(vals, employee_id=self.emp.id))
            att = self.upload(model=model, res_id=rec.id, name='%s.pdf' % model)
            rec.write({'attachment_ids': [(4, att.id)]})
            self.assertEqual(rec.attachment_ids, att, model)
            self.assertEqual((att.sudo().res_model, att.sudo().res_id), (model, rec.id), model)

    def test_departure_takes_attachment_for_admin(self):
        admin = self.env.ref('base.user_admin')
        dep = self.env['edu.hr.departure'].with_user(admin).create({
            'employee_id': self.emp2.id, 'departure_type': 'resigned',
            'effective_date': '2030-01-01', 'reason': 'Thử đính kèm'})
        att = self.upload(user=admin, model='edu.hr.departure')
        dep.write({'attachment_ids': [(4, att.id)]})
        self.assertEqual(att.sudo().res_id, dep.id)

    def test_departure_attachment_allowed_after_draft_but_decision_stays_locked(self):
        """Tệp chứng từ bổ sung được khi quyết định đã xác nhận; nội dung quyết định vẫn bị khóa."""
        admin = self.env.ref('base.user_admin')
        dep = self.env['edu.hr.departure'].with_user(admin).create({
            'employee_id': self.emp2.id, 'departure_type': 'resigned',
            'effective_date': '2030-01-01', 'reason': 'Thử khóa'})
        self.env.flush_all()
        self.env.cr.execute("UPDATE edu_hr_departure SET state = 'confirmed' WHERE id = %s", [dep.id])
        self.env.invalidate_all()
        att = self.upload(user=admin, model='edu.hr.departure')
        dep.write({'attachment_ids': [(4, att.id)]})
        self.assertEqual(dep.attachment_ids, att)
        with self.assertRaises(UserError), self.env.cr.savepoint():
            dep.write({'reason': 'Đổi lý do khi đã xác nhận'})
        with self.assertRaises(UserError), self.env.cr.savepoint():
            dep.write({'reason': 'Đổi lý do', 'attachment_ids': [(5,)]})

    def test_rewriting_same_file_is_harmless(self):
        att = self.upload()
        rec = self.reward(attachment_ids=[(6, 0, att.ids)])
        rec.write({'attachment_ids': [(4, att.id)]})
        self.assertEqual(rec.attachment_ids, att)
        self.assertEqual(att.sudo().res_id, rec.id)

    # ---- không chiếm file của người khác ----
    def test_cannot_claim_other_users_unattached_file(self):
        att = self.upload(user=self.manager)
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.reward(user=self.manager2, attachment_ids=[(4, att.id)])
        att = att.sudo()
        self.assertFalse(att.res_id)
        self.assertEqual(att.create_uid, self.manager)

    def test_cannot_claim_other_users_file_by_write(self):
        att = self.upload(user=self.manager)
        rec = self.reward(user=self.manager2)
        with self.assertRaises(UserError), self.env.cr.savepoint():
            rec.write({'attachment_ids': [(6, 0, att.ids)]})
        self.assertFalse(att.sudo().res_id)
        self.assertFalse(rec.attachment_ids)

    def test_cannot_claim_file_of_another_record(self):
        att = self.upload()
        first = self.reward(attachment_ids=[(6, 0, att.ids)])
        second = self.reward(employee=self.emp2)
        with self.assertRaises(UserError), self.env.cr.savepoint():
            second.write({'attachment_ids': [(4, att.id)]})
        self.assertEqual(att.sudo().res_id, first.id)
        self.assertFalse(second.attachment_ids)

    def test_cannot_claim_file_unattached_but_typed_for_other_model(self):
        att = self.upload(model='edu.hr.discipline')
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.reward(attachment_ids=[(4, att.id)])
        self.assertFalse(att.sudo().res_id)

    def test_cannot_claim_unrelated_attachment_of_other_model(self):
        """Ảnh đại diện/tệp của model khác không thể bị kéo vào quá trình."""
        other = self.env['ir.attachment'].create({
            'name': 'khac.pdf', 'raw': PDF, 'res_model': 'res.partner',
            'res_id': self.manager.partner_id.id})
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.reward(attachment_ids=[(4, other.id)])
        self.assertEqual(other.res_model, 'res.partner')

    def test_cannot_claim_file_created_by_system_user(self):
        """Tệp do tài khoản hệ thống tạo (res_id=0) cũng không bị người phụ trách chiếm."""
        att = self.env['ir.attachment'].create({'name': 'ad.pdf', 'raw': PDF})
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.reward(attachment_ids=[(4, att.id)])
        self.assertFalse(att.res_id)

    # ---- gỡ file ----
    def test_removing_file_deletes_attachment_and_logs(self):
        att = self.upload(name='xoa_toi.pdf')
        rec = self.reward(attachment_ids=[(6, 0, att.ids)])
        att_id = att.id
        rec.write({'attachment_ids': [(3, att_id)]})
        self.assertFalse(self.env['ir.attachment'].sudo().browse(att_id).exists())
        self.assertFalse(rec.attachment_ids)
        removed = self.audit_rows().filtered(lambda r: r.old_value and not r.new_value)
        self.assertEqual(len(removed), 1)
        self.assertIn('xoa_toi.pdf', removed.old_value)
        self.assertEqual(removed.user_id, self.manager)

    def test_removing_via_delete_and_clear_commands(self):
        for commands in (lambda a: [(2, a.id)], lambda a: [(5,)], lambda a: [(6, 0, [])]):
            att = self.upload(name='lenh.pdf')
            rec = self.reward(attachment_ids=[(6, 0, att.ids)])
            att_id = att.id
            rec.write({'attachment_ids': commands(att)})
            self.assertFalse(self.env['ir.attachment'].sudo().browse(att_id).exists())

    def test_adding_file_logs_audit(self):
        att = self.upload(name='them_toi.pdf')
        rec = self.reward(attachment_ids=[(6, 0, att.ids)])
        added = self.audit_rows().filtered(lambda r: r.new_value and not r.old_value)
        self.assertEqual(len(added), 1)
        self.assertIn('them_toi.pdf', added.new_value)
        self.assertEqual(added.field_name, 'attachment_ids')
        self.assertEqual(added.staff_code, '9700')
        # ghi lại cùng tệp lần nữa không tạo thêm dòng nhật ký
        rec.write({'attachment_ids': [(4, att.id)]})
        self.assertEqual(len(self.audit_rows()), 1)

    def test_audit_log_never_stores_file_content(self):
        att = self.upload(name='noidung.pdf', raw=PDF + b'BI-MAT-NOI-DUNG')
        self.reward(attachment_ids=[(6, 0, att.ids)])
        for row in self.audit_rows():
            self.assertNotIn('BI-MAT', (row.old_value or '') + (row.new_value or ''))

    def test_deleting_record_deletes_its_files(self):
        att = self.upload()
        rec = self.reward(attachment_ids=[(6, 0, att.ids)])
        att_id = att.id
        rec.sudo().unlink()
        self.assertFalse(self.env['ir.attachment'].sudo().browse(att_id).exists())

    def test_copy_does_not_share_files(self):
        att = self.upload()
        rec = self.reward(attachment_ids=[(6, 0, att.ids)])
        self.assertFalse(rec.copy({'decision_no': 'QD-COPY'}).attachment_ids)

    # ---- kiểm tệp ở máy chủ ----
    def test_valid_types_are_accepted(self):
        for name, raw in (('a.pdf', PDF), ('a.PDF', PDF), ('a.png', PNG), ('a.jpg', PNG),
                          ('a.docx', DOCX), ('a.xlsx', XLSX)):
            self.assertTrue(self.upload(name=name, raw=raw), name)

    def test_executable_and_web_extensions_are_rejected(self):
        for name in ('a.exe', 'a.js', 'a.html', 'a.htm', 'a.svg', 'a.bat', 'a.sh', 'a.ps1',
                     'a.vbs', 'a.jar', 'a.msi', 'a.dll', 'a.php', 'a.txt', 'a'):
            with self.assertRaises(UserError, msg=name), self.env.cr.savepoint():
                self.upload(name=name, raw=PDF)

    def test_double_extension_with_executable_part_is_rejected(self):
        for name in ('hoadon.exe.pdf', 'a.js.pdf', 'a.pdf.exe'):
            with self.assertRaises(UserError, msg=name), self.env.cr.savepoint():
                self.upload(name=name, raw=PDF)

    def test_content_must_match_extension(self):
        cases = (('gia.pdf', EXE), ('gia.png', EXE), ('gia.jpg', PDF), ('gia.docx', PDF),
                 ('gia.docx', XLSX), ('gia.xlsx', DOCX), ('gia.doc', PDF), ('gia.xls', PDF),
                 ('gia.docx', zip_bytes('a.txt')), ('gia.pdf', b'<html><script>x</script></html>'))
        for name, raw in cases:
            with self.assertRaises(UserError, msg=name), self.env.cr.savepoint():
                self.upload(name=name, raw=raw)

    def test_client_declared_mimetype_cannot_override_content(self):
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.upload(name='gia.pdf', raw=EXE, mimetype='application/pdf')

    def test_size_limit_10mb(self):
        self.assertTrue(self.upload(name='vua.pdf', raw=PDF + b'\x00' * (MAX_BYTES - len(PDF))))
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.upload(name='lon.pdf', raw=PDF + b'\x00' * (MAX_BYTES - len(PDF) + 1))

    def test_empty_file_and_url_attachment_are_rejected(self):
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.upload(name='rong.pdf', raw=b'')
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.env['ir.attachment'].with_user(self.manager).create({
                'name': 'link.pdf', 'type': 'url', 'url': 'http://example.invalid/a.pdf',
                'res_model': 'edu.hr.reward', 'res_id': 0})

    def test_file_without_model_is_revalidated_when_claimed(self):
        """Tệp tạo không qua model edu.hr (res_model trống) vẫn bị kiểm khi gắn vào bản ghi."""
        bad = self.env['ir.attachment'].with_user(self.manager).create(
            {'name': 'doc_hai.exe', 'raw': EXE})
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.reward(attachment_ids=[(4, bad.id)])
        good = self.env['ir.attachment'].with_user(self.manager).create(
            {'name': 'tot.pdf', 'raw': PDF})
        rec = self.reward(attachment_ids=[(4, good.id)])
        self.assertEqual(good.sudo().res_id, rec.id)

    def test_validation_applies_to_admin_too(self):
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.env['ir.attachment'].create({
                'name': 'ad.exe', 'raw': EXE, 'res_model': 'edu.hr.reward', 'res_id': 0})

    def test_other_models_attachments_are_not_restricted(self):
        """Không làm hỏng ảnh đại diện/tệp của model khác."""
        att = self.env['ir.attachment'].create({
            'name': 'anh.svg', 'raw': b'<svg xmlns="http://www.w3.org/2000/svg"/>',
            'res_model': 'res.partner', 'res_id': self.manager.partner_id.id})
        self.assertTrue(att)
        self.emp.write({'image_1920': PNG_1X1})

    # ---- quyền đọc ----
    def test_plain_and_scoped_users_cannot_read_process_attachments(self):
        att = self.upload(raw=PDF + b'RIENG-TU')
        self.reward(attachment_ids=[(6, 0, att.ids)])
        plain_att = self.env['ir.attachment'].with_user(self.plain)
        with self.assertRaises(AccessError):
            plain_att.browse(att.id).read(['name', 'raw'])
        try:  # tìm kiếm bị từ chối hẳn (AccessError) hoặc không trả dòng nào: cả hai đều không lộ tệp
            found = plain_att.search([('res_model', '=', 'edu.hr.reward')])
        except AccessError:
            found = plain_att.browse()
        self.assertFalse(found)
        with self.assertRaises(AccessError):
            plain_att.browse(att.id).unlink()
        with self.assertRaises(AccessError):
            plain_att.browse(att.id).write({'res_id': 0})

    def test_manager_can_read_process_attachments(self):
        att = self.upload(raw=PDF + b'PHU-TRACH')
        self.reward(attachment_ids=[(6, 0, att.ids)])
        data = self.env['ir.attachment'].with_user(self.manager2).browse(att.id).raw
        self.assertIn(b'PHU-TRACH', data)

    def test_plain_user_cannot_attach_to_records(self):
        att = self.upload()
        rec = self.reward()
        with self.assertRaises(AccessError):
            rec.with_user(self.plain).write({'attachment_ids': [(4, att.id)]})

    def test_owner_personal_page_does_not_expose_files(self):
        att = self.upload(name='ky_luat_bi_mat.pdf')
        disc = self.env['edu.hr.discipline'].with_user(self.manager).create({
            'employee_id': self.emp.id, 'decision_no': 'QD-KL', 'discipline_type': 'Nhắc nhở'})
        att2 = self.upload(name='ky_luat_bi_mat.pdf', model='edu.hr.discipline', res_id=disc.id)
        disc.write({'attachment_ids': [(4, att2.id)]})
        self.emp.write({'user_id': self.plain.id})
        page = self.env['edu.hr.personal.view'].with_user(self.plain).get_personal_page()
        dump = str(page['processes']).lower()
        self.assertNotIn('ky_luat_bi_mat', dump)
        self.assertNotIn('attachment', dump)
        self.assertNotIn('/web/content', dump)
        self.assertTrue(att)


PNG_1X1 = (
    b'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==')


@tagged('post_install', '-at_install', 'edu_hr')
class TestProcessAttachmentsHttp(HttpCase):
    """Đường /web/content: Phụ trách tải được, người thường bị từ chối."""

    def test_content_route_follows_record_access(self):
        env = self.env
        manager_group = env.ref('edu_hr.group_edu_hr_manager')
        plain_groups = env.ref('edu_hr.group_edu_hr_lecturer') | env.ref('edu_hr.group_edu_hr_staff')
        Users = env['res.users'].with_context(no_reset_password=True, tracking_disable=True)
        mgr = Users.create({'name': 'http_mgr', 'login': 'http_mgr@test.local', 'password': 'Mgr-Http-2026!x',
                            'email': 'http_mgr@test.local', 'group_ids': [(6, 0, manager_group.ids)]})
        Users.create({'name': 'http_plain', 'login': 'http_plain@test.local', 'password': 'Plain-Http-2026!x',
                      'email': 'http_plain@test.local', 'group_ids': [(6, 0, plain_groups.ids)]})
        emp = env['hr.employee'].create({'name': 'Http Emp', 'staff_code': '9790', 'is_staff': True})
        att = env['ir.attachment'].with_user(mgr).create(
            {'name': 'h.pdf', 'raw': PDF + b'HTTP-NOI-DUNG', 'res_model': 'edu.hr.reward', 'res_id': 0})
        env['edu.hr.reward'].with_user(mgr).create({
            'employee_id': emp.id, 'decision_no': 'QD-H', 'attachment_ids': [(6, 0, att.ids)]})
        env.flush_all()
        self.authenticate('http_plain@test.local', 'Plain-Http-2026!x')
        resp = self.url_open('/web/content/%s?download=true' % att.id)
        self.assertNotEqual(resp.status_code, 200)
        self.assertNotIn(b'HTTP-NOI-DUNG', resp.content)
        self.authenticate('http_mgr@test.local', 'Mgr-Http-2026!x')
        resp = self.url_open('/web/content/%s?download=true' % att.id)
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b'HTTP-NOI-DUNG', resp.content)
