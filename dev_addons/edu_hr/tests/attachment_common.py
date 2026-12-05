"""Nền dùng chung cho test file đính kèm theo phạm vi (Đợt F2)."""
import base64
import importlib
from datetime import timedelta

from .scope_common import ScopeCase

PDF = b'%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n'
PNG_1X1 = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==')

ACCESS = 'edu.hr.attachment.access'
# 6 model có tệp đính kèm (mixin Đợt D) và 3 loại mà vai phạm vi được tải lên.
FILE_MODELS = (
    'edu.hr.appointment', 'edu.hr.reward', 'edu.hr.discipline',
    'edu.hr.transfer', 'edu.hr.concurrent.post', 'edu.hr.departure',
)
SCOPED_FILE_MODELS = ('edu.hr.appointment', 'edu.hr.reward', 'edu.hr.discipline')


def pdf(marker):
    """Tệp PDF hợp lệ có đánh dấu riêng để so sánh từng byte khi tải về."""
    return PDF + marker.encode()


def http_files():
    """Module hỗ trợ HTTP (nhập muộn để test khác vẫn nạp được khi mã chưa có)."""
    return importlib.import_module('odoo.addons.edu_hr.http_files')


def make_file(env, model, employee, marker, name=None, owner=None, **extra):
    """Tạo bản ghi quyết định kèm đúng một tệp PDF bằng ORM (người tạo là OdooBot/`owner`).

    Trả (bản ghi, tệp). `extra` ghi đè/bổ sung giá trị bản ghi.
    """
    owner = owner or env.user
    Attachment = env['ir.attachment'].with_user(owner)
    attachment = Attachment.create({
        'name': name or ('%s.pdf' % marker), 'raw': pdf(marker), 'res_model': model, 'res_id': 0,
    })
    today = env['edu.hr.scope.grant']._scope_today()
    base = {'employee_id': employee.id, 'attachment_ids': [(6, 0, attachment.ids)]}
    if model == 'edu.hr.appointment':
        base.update(decision_no='QĐ-BN-F2', date_from=today)
    elif model == 'edu.hr.reward':
        base.update(decision_no='QĐ-KT-F2', reward_type='Giấy khen')
    elif model == 'edu.hr.discipline':
        base.update(decision_no='QĐ-KL-F2', discipline_type='Khiển trách')
    elif model == 'edu.hr.transfer':
        base.update(decision_no='QĐ-DC-F2', transfer_type='unit', effective_date=today + timedelta(days=40))
    elif model == 'edu.hr.concurrent.post':
        position = env['edu.hr.position'].search([('name', '=', 'Chức vụ tệp F2')]) or \
            env['edu.hr.position'].create({'name': 'Chức vụ tệp F2'})
        base.update(decision_no='QĐ-KN-F2', position_id=position.id, date_from=today)
    elif model == 'edu.hr.departure':
        base.update(departure_type='resigned', effective_date=today + timedelta(days=40), reason='Thử tệp F2')
    base.update(extra)
    if model == 'edu.hr.departure':
        # Quyết định nghỉ việc chỉ nhận trường nội dung khi tạo; tệp đính kèm bổ sung bằng write.
        base.pop('attachment_ids')
        record = env[model].with_user(owner).create(base)
        record.with_user(owner).write({'attachment_ids': [(6, 0, attachment.ids)]})
        return record, attachment
    record = env[model].with_user(owner).create(base)
    return record, attachment


class AttachmentCase(ScopeCase):
    """Thế giới hai khoa của F1 + tệp mẫu cho emp_a (bộ môn A1) và emp_b (bộ môn B1)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        admin = env.ref('base.user_admin')
        cls.files_a, cls.files_b = {}, {}
        for model in FILE_MODELS:
            for employee, store, unit in ((cls.emp_a, cls.files_a, cls.subject_a),
                                          (cls.emp_b, cls.files_b, cls.subject_b)):
                extra = {'department_id': unit.id} if model == 'edu.hr.appointment' else {}
                if model == 'edu.hr.transfer':
                    extra['department_to'] = cls.center.id
                if model == 'edu.hr.concurrent.post':
                    extra['department_id'] = cls.center.id
                store[model] = make_file(
                    env, model, employee, 'F2-%s-%s' % (employee.staff_code, model.split('.')[-1]),
                    owner=admin if model == 'edu.hr.departure' else None, **extra)

    # ------------------------------------------------------------------
    def access(self, user):
        return self.env[ACCESS].with_user(user)

    def download(self, user, attachment):
        return self.access(user).authorize_download(attachment.id)

    def assertDownloads(self, user, attachment, msg=''):
        att, record = self.download(user, attachment)
        self.assertEqual(att.id, attachment.id, msg)
        return att, record

    def assertNoDownload(self, user, attachment_id, msg=''):
        self.deny(self.access(user).authorize_download, attachment_id)

    def upload(self, user, model, record_id, name='moi.pdf', raw=..., grant_id=False):
        """`raw=...` (Ellipsis) = dùng PDF mặc định; truyền None để thử giá trị None thật."""
        return self.access(user).store_upload(model, record_id, name, pdf('UP') if raw is ... else raw, grant_id)

    def attachment_count(self, model, record):
        return self.env['ir.attachment'].sudo().search_count([
            ('res_model', '=', model), ('res_id', '=', record.id)])
