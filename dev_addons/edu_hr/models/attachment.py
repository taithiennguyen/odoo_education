# -*- coding: utf-8 -*-
"""Tệp đính kèm cho quyết định (Đợt D) bằng `ir.attachment` gốc của Odoo.

- `edu.hr.attachment.mixin`: trường `attachment_ids` (widget `many2many_binary`). Widget tải tệp
  gửi `res_id = 0` khi bản ghi chưa lưu, nên khi lưu mixin gán lại `res_model/res_id` về bản ghi để
  quyền xem tệp đi theo quyền của bản ghi. Mixin CHỈ gán lại tệp do chính người đang thao tác vừa tạo
  và còn `res_id = 0` (hoặc đã thuộc đúng bản ghi này); tệp của người khác/bản ghi khác bị từ chối.
- Gỡ tệp khỏi `attachment_ids` thì xóa hẳn `ir.attachment` và ghi `edu.hr.audit.log`.
- Kế thừa `ir.attachment` để kiểm tệp ở máy chủ (kích thước, đuôi, MIME thật theo nội dung) cho mọi
  tệp gắn vào model `edu.hr.*`.
"""
import base64
import io
import logging
import zipfile

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.mimetypes import guess_mimetype

_logger = logging.getLogger(__name__)

MODEL_PREFIX = 'edu.hr.'
# Đợt F2: 6 model có tệp đính kèm; vai theo phạm vi chỉ tải lên 3 loại; mỗi bản ghi tối đa 10 tệp.
FILE_MODELS = (
    'edu.hr.appointment', 'edu.hr.reward', 'edu.hr.discipline',
    'edu.hr.transfer', 'edu.hr.concurrent.post', 'edu.hr.departure', 'edu.hr.role.assignment',
)
SCOPED_FILE_MODELS = ('edu.hr.appointment', 'edu.hr.reward', 'edu.hr.discipline')
MAX_FILES_PER_RECORD = 10
MAX_BYTES = 10 * 1024 * 1024
# đuôi cho phép -> loại nội dung phải khớp (kiểm theo NỘI DUNG, không theo tên hay MIME khách khai)
ALLOWED_EXTENSIONS = ('pdf', 'jpg', 'jpeg', 'png', 'gif', 'doc', 'docx', 'xls', 'xlsx')
IMAGE_MIMES = ('image/jpeg', 'image/png', 'image/gif')
# đuôi thực thi/kịch bản/web bị chặn rõ ràng ở MỌI đoạn của tên (ví dụ "hoadon.exe.pdf")
BLOCKED_EXTENSIONS = frozenset((
    'exe', 'com', 'scr', 'pif', 'bat', 'cmd', 'msi', 'msp', 'dll', 'sys', 'cpl', 'lnk', 'reg',
    'js', 'jse', 'mjs', 'vbs', 'vbe', 'wsf', 'wsh', 'ps1', 'psm1', 'sh', 'bash', 'py', 'pyc', 'pl',
    'rb', 'php', 'phtml', 'jsp', 'asp', 'aspx', 'cgi', 'jar', 'class', 'apk', 'app', 'deb', 'rpm',
    'html', 'htm', 'xhtml', 'shtml', 'svg', 'xml', 'xsl', 'hta', 'swf', 'docm', 'xlsm', 'pptm',
))


def _ooxml_kind(raw):
    """'word' / 'xl' / '' theo cấu trúc zip OOXML thật (kiểm toàn bộ nội dung, không giải nén)."""
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            names = archive.namelist()
    except (zipfile.BadZipFile, OSError, ValueError):
        return ''
    if '[Content_Types].xml' not in names:
        return ''
    if any(name.startswith('word/') for name in names):
        return 'word'
    if any(name.startswith('xl/') for name in names):
        return 'xl'
    return ''


def visible_attachments(record):
    """Tệp đính kèm hợp lệ của bản ghi: nằm trong `attachment_ids`, res_model/res_id khớp, tệp tải lên (binary),
    không phải trường nhị phân (`res_field`). Mọi đường tải đều dựa vào đây."""
    return record.sudo().attachment_ids.filtered(
        lambda att: att.type == 'binary' and not att.res_field
        and att.res_model == record._name and att.res_id == record.id)


def check_attachment_file(name, raw, att_type='binary'):
    """Kiểm một tệp sắp gắn vào quyết định; sai thì báo UserError (tiếng Việt)."""
    name = (name or '').strip()
    if att_type != 'binary':
        raise UserError('Chỉ chấp nhận tệp tải lên, không chấp nhận đường dẫn ngoài.')
    parts = name.lower().split('.')
    if len(parts) < 2 or not parts[-1]:
        raise UserError('Tệp "%s" không có đuôi tệp.' % name)
    ext = parts[-1]
    blocked = BLOCKED_EXTENSIONS.intersection(parts[1:])
    if blocked:
        raise UserError('Tệp "%s" có đuôi bị chặn (%s).' % (name, ', '.join(sorted(blocked))))
    if ext not in ALLOWED_EXTENSIONS:
        raise UserError('Tệp "%s": đuôi .%s không được phép. Chỉ nhận: %s.' % (
            name, ext, ', '.join(ALLOWED_EXTENSIONS)))
    raw = raw or b''
    if not raw:
        raise UserError('Tệp "%s" rỗng.' % name)
    if len(raw) > MAX_BYTES:
        raise UserError('Tệp "%s" lớn hơn %s MB.' % (name, MAX_BYTES // (1024 * 1024)))
    if ext in ('docx', 'xlsx'):
        ok = _ooxml_kind(raw) == ('word' if ext == 'docx' else 'xl')
    else:
        mime = guess_mimetype(raw)
        ok = {
            'pdf': mime == 'application/pdf',
            'doc': mime == 'application/msword',
            'xls': mime == 'application/vnd.ms-excel',
        }.get(ext, mime in IMAGE_MIMES)
    if not ok:
        raise UserError('Nội dung tệp "%s" không đúng với đuôi .%s.' % (name, ext))


class IrAttachment(models.Model):
    """Kiểm tệp gắn vào model `edu.hr.*` ở máy chủ (áp dụng cho mọi người dùng, kể cả quản trị)."""
    _inherit = 'ir.attachment'

    @api.model
    def _edu_hr_is_checked(self, vals):
        model = vals.get('res_model') or ''
        return model.startswith(MODEL_PREFIX) and not vals.get('res_field')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not self._edu_hr_is_checked(vals):
                continue
            raw = vals.get('raw')
            if raw is None and vals.get('datas'):
                raw = base64.b64decode(vals['datas'])
            if isinstance(raw, str):
                raw = raw.encode()
            att_type = 'url' if (vals.get('type') == 'url' or vals.get('url')) else 'binary'
            check_attachment_file(vals.get('name'), raw, att_type)
        return super().create(vals_list)

    def write(self, vals):
        result = super().write(vals)
        touched = {'res_model', 'name', 'raw', 'datas', 'type', 'url'} & set(vals)
        if touched:
            for att in self.sudo().filtered(
                    lambda a: (a.res_model or '').startswith(MODEL_PREFIX) and not a.res_field):
                check_attachment_file(att.name, att.raw, att.type)
        return result

    def _edu_hr_check(self):
        for att in self.sudo():
            check_attachment_file(att.name, att.raw, att.type)


class EduHrAttachmentMixin(models.AbstractModel):
    _name = 'edu.hr.attachment.mixin'
    _description = 'Tệp đính kèm quyết định (ir.attachment gắn theo bản ghi)'

    attachment_ids = fields.Many2many('ir.attachment', string='Tệp đính kèm', copy=False)

    # ------------------------------------------------------------------
    # Gắn / gỡ tệp
    # ------------------------------------------------------------------
    def _edu_hr_claim(self, att):
        """Gán tệp `att` (sudo) vào bản ghi `self`; chỉ cho tệp do chính người thao tác vừa tạo."""
        self.ensure_one()
        if att.res_model == self._name and att.res_id == self.id:
            return
        own_fresh = (
            not att.res_id and not att.res_field
            and att.create_uid.id == self.env.uid
            and (not att.res_model or att.res_model == self._name))
        if not own_fresh:
            raise UserError(_(
                'Tệp "%s" không thuộc quyền của bạn nên không thể gắn vào bản ghi này.', att.name))
        att._edu_hr_check()
        att.write({'res_model': self._name, 'res_id': self.id})

    def _edu_hr_audit_attachments(self, added, removed):
        """Ghi nhật ký thêm/gỡ tệp (chỉ tên tệp, không ghi nội dung). added/removed: danh sách tên."""
        if self.env.context.get('edu_hr_skip_audit') or not (added or removed):
            return
        rows = []
        for rec in self.sudo():
            employee = rec.employee_id
            base = {
                'employee_id': employee.id, 'employee_name': employee.name,
                'staff_code': employee.staff_code, 'action': 'write', 'source': 'attachment',
                'field_name': 'attachment_ids',
                'field_label': _('%s – Tệp đính kèm', rec._description or rec._name),
                'user_id': self.env.uid,
            }
            rows += [dict(base, old_value='', new_value=name) for name in added]
            rows += [dict(base, old_value=name, new_value='') for name in removed]
        self.env['edu.hr.audit.log'].sudo().create(rows)

    def _edu_hr_sync_attachments(self, before):
        """So sánh tệp trước/sau khi ghi: gán tệp mới, xóa hẳn tệp bị gỡ, ghi nhật ký.

        `before`: {id bản ghi: {id tệp: tên tệp}} chụp TRƯỚC khi ghi.
        """
        Attachment = self.env['ir.attachment'].sudo()
        for rec in self:
            old = before.get(rec.id, {})
            current = rec.sudo().attachment_ids
            added = current.filtered(lambda a: a.id not in old)
            for att in added:
                rec._edu_hr_claim(att)
            gone = [att_id for att_id in old if att_id not in set(current.ids)]
            for att in Attachment.browse(gone).exists():
                if att.res_model == rec._name and att.res_id == rec.id:
                    att.unlink()
            rec._edu_hr_audit_attachments(added.mapped('name'), [old[i] for i in gone])

    def _edu_hr_snapshot_attachments(self):
        return {rec.id: {a.id: a.name for a in rec.sudo().attachment_ids} for rec in self}

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if any('attachment_ids' in vals for vals in vals_list):
            records._edu_hr_sync_attachments({})
        return records

    def write(self, vals):
        if 'attachment_ids' not in vals:
            return super().write(vals)
        before = self._edu_hr_snapshot_attachments()
        result = super().write(vals)
        self._edu_hr_sync_attachments(before)
        return result
