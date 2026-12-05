# -*- coding: utf-8 -*-
"""Phân quyền tải file nhân sự theo phạm vi (Đợt F2). MỌI quyết định cho phép tải xuống/tải lên nằm ở đây;
route (`controllers/attachments.py`) chỉ phân tích yêu cầu HTTP rồi gọi vào đây.

Nguyên tắc: kiểm ở máy chủ trong từng lần gọi, mặc định từ chối, một thông báo từ chối duy nhất (không cho biết
tệp có tồn tại hay không), không dùng `res_model`/`res_id` do máy khách gửi (route chỉ nhận mã tệp hoặc
bản ghi, còn `res_model`/`res_id` của tệp là dữ liệu máy chủ đã lưu và được đối chiếu với `attachment_ids`).
Hai phương thức công khai đều `@api.private`: không gọi được qua RPC.
"""
from odoo import _, api, models
from odoo.exceptions import AccessError, UserError, ValidationError

from ..dates import bangkok_today
from ..http_files import safe_filename
from .attachment import (
    FILE_MODELS, MAX_FILES_PER_RECORD, SCOPED_FILE_MODELS, check_attachment_file, visible_attachments,
)
from .hr_employee import EDU_HR_MANAGER

DISCIPLINE = 'edu.hr.discipline'
APPOINTMENT = 'edu.hr.appointment'
# Chính chủ: 5 loại (không có Nghỉ việc). Điều chuyển chỉ khi quyết định đã chính thức (không Nháp/Đã hủy).
SELF_MODELS = (
    ('edu.hr.reward', 'reward', 'Khen thưởng'), ('edu.hr.appointment', 'appointment', 'Bổ nhiệm'),
    ('edu.hr.discipline', 'discipline', 'Kỷ luật'), ('edu.hr.transfer', 'transfer', 'Điều chuyển'),
    ('edu.hr.concurrent.post', 'concurrent', 'Kiêm nhiệm'),
)
SELF_MODEL_NAMES = tuple(model for model, _kind, _label in SELF_MODELS)
TRANSFER_FINAL_STATES = ('confirmed', 'applied', 'superseded')
MAX_ID = 2 ** 31 - 1


class EduHrAttachmentAccess(models.AbstractModel):
    _name = 'edu.hr.attachment.access'
    _description = 'Phân quyền tải file nhân sự theo phạm vi'

    @api.model
    def _denied(self):
        return AccessError(_('Không có quyền truy cập tệp này.'))

    # ------------------------------------------------------------------
    # Ba đường được phép: Phụ trách (ACL), chính chủ, vai theo phạm vi (ma trận F1)
    # ------------------------------------------------------------------
    @api.model
    def _manager_allows(self, record):
        user = self.env.user
        if not user.has_group(EDU_HR_MANAGER):
            return False
        try:
            self.env[record._name].browse(record.id).check_access('read')
        except AccessError:
            return False
        return True

    @api.model
    def _self_allows(self, record):
        if record._name not in SELF_MODEL_NAMES:
            return False
        employee = record.employee_id
        if not employee.active or employee.user_id != self.env.user:
            return False
        if record._name == 'edu.hr.transfer' and record.state not in TRANSFER_FINAL_STATES:
            return False
        return True

    @api.model
    def _scoped_allows(self, record):
        if record._name not in SCOPED_FILE_MODELS:
            return False
        try:
            access = self.env['edu.hr.scoped.profile']._access(record.employee_id.id)
        except (AccessError, ValidationError):
            return False
        if record._name in access.read.read:
            return True
        return record._name == APPOINTMENT and record.department_id.id in access.read.scoped_units

    # ------------------------------------------------------------------
    # Tải xuống
    # ------------------------------------------------------------------
    @api.model
    @api.private
    def authorize_download(self, attachment_id):
        """Trả (tệp, bản ghi) đã sudo nếu người gọi được tải; ngược lại AccessError với MỘT thông báo chung.

        Tải file Kỷ luật được ghi log TRƯỚC khi trả về (fail-closed: ghi log lỗi thì lỗi lan ra, không có tệp).
        """
        if type(attachment_id) is not int or not 0 < attachment_id <= MAX_ID:
            raise self._denied()
        user = self.env.user
        if not user.active or not user._is_internal():
            raise self._denied()
        attachment = self.env['ir.attachment'].sudo().with_context({}).browse(attachment_id).exists()
        if (not attachment or attachment.res_model not in FILE_MODELS or not attachment.res_id
                or attachment.res_field or attachment.type != 'binary'):
            raise self._denied()
        record = self.env[attachment.res_model].sudo().with_context({}, active_test=False) \
            .browse(attachment.res_id).exists()
        if not record or attachment not in visible_attachments(record):
            raise self._denied()
        if not (self._manager_allows(record) or self._self_allows(record) or self._scoped_allows(record)):
            raise self._denied()
        if record._name == DISCIPLINE:
            self._log_discipline_download(attachment, record)
        return attachment, record

    @api.model
    def _log_discipline_download(self, attachment, record):
        employee = record.employee_id
        self.env['edu.hr.audit.log'].sudo().with_context({}).create({
            'employee_id': employee.id, 'employee_name': employee.name, 'staff_code': employee.staff_code,
            'action': 'write', 'source': 'download', 'user_id': self.env.uid,
            'field_name': 'attachment.download', 'field_label': _('Tải file Kỷ luật'),
            'old_value': '', 'new_value': attachment.name, 'effective_date': bangkok_today(self.env),
        })

    # ------------------------------------------------------------------
    # Tải lên
    # ------------------------------------------------------------------
    @api.model
    @api.private
    def store_upload(self, model, record_id, filename, raw, grant_id=False):
        """Máy chủ tự kiểm quyền, kiểm tệp, tạo tệp và gắn vào bản ghi. Trả {'id', 'name'}."""
        if type(model) is not str or model not in SCOPED_FILE_MODELS:
            raise self._denied()
        profiles = self.env['edu.hr.scoped.profile']
        record, access = profiles._process_target(model, record_id, grant_id)
        own = record.create_uid.id == self.env.uid
        if not (model in access.read.read and (
                model in access.write.update_any or (model in access.write.update_own and own))):
            raise self._denied()
        if not isinstance(raw, (bytes, bytearray)):
            raise UserError(_('Nội dung tệp không hợp lệ.'))
        name = safe_filename(filename)
        if len(visible_attachments(record)) >= MAX_FILES_PER_RECORD:
            raise UserError(_('Mỗi bản ghi chỉ có tối đa %s tệp.', MAX_FILES_PER_RECORD))
        check_attachment_file(name, bytes(raw), 'binary')
        attachment = fname = None
        try:
            with self.env.cr.savepoint():
                attachment = self.env['ir.attachment'].sudo().with_context({}).create({
                    'name': name, 'raw': bytes(raw), 'type': 'binary',
                    'res_model': model, 'res_id': record.id,
                })
                fname = attachment.store_fname
                record.write({'attachment_ids': [(4, attachment.id)]})
        except Exception:
            if fname:
                # savepoint đã hủy dòng ir.attachment; đánh dấu dọn tệp vật lý để không để lại tệp mồ côi
                self.env['ir.attachment'].sudo()._file_delete(fname)
            raise
        return {'id': attachment.id, 'name': attachment.name}

    # ------------------------------------------------------------------
    # Trang cá nhân: file của chính chủ (nhân sự do máy chủ xác định, không nhận từ máy khách)
    # ------------------------------------------------------------------
    @api.model
    def _own_decision_files(self, employee):
        items = []
        for model, kind, label in SELF_MODELS:
            domain = [('employee_id', '=', employee.id)]
            if model == 'edu.hr.transfer':
                domain.append(('state', 'in', TRANSFER_FINAL_STATES))
            for record in self.env[model].sudo().with_context({}).search(domain, order='id'):
                for attachment in visible_attachments(record):
                    items.append({
                        'id': attachment.id, 'name': attachment.name, 'kind': kind, 'label': label,
                        'decision_no': record.decision_no or '',
                    })
        return items
