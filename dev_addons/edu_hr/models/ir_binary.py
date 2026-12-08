# -*- coding: utf-8 -*-
"""Đợt I5 – nhật ký tải tệp Kỷ luật qua đường chuẩn của Odoo (phát hiện 5.3 của báo cáo 14).

Route F2 `/edu_hr/attachment/<id>` đã ghi nhật ký mỗi lượt tải tệp Kỷ luật (`attachment_access._log_discipline_download`).
Nhưng Phụ trách nhân sự và Administrator qua được kiểm quyền chuẩn của Odoo (quyền đọc bản ghi Kỷ luật) nên tải được cùng tệp
bằng `/web/content/...` và `/web/image/...` mà không để lại dấu vết. Mọi đường đó đều đi qua `ir.binary._get_stream_from`
(trực tiếp, hoặc qua `_get_image_stream_from` đúng một lần), nên hook đặt ở đây.

- Chỉ ghi khi bản ghi là `ir.attachment` gắn vào một quyết định Kỷ luật CÓ THẬT; ghi bằng đúng hàm của route F2 để các dòng
  giống hệt nhau. Mỗi yêu cầu tạo luồng dữ liệu = một dòng (tải lại nhiều lần = nhiều dòng; kể cả yêu cầu có điều kiện
  `If-None-Match` mà Odoo trả 304, vì luồng đã được tạo trước khi so điều kiện).
- Xem trước (`download=false`, thumbnail `/web/image`) cũng ghi: chúng đưa nội dung tệp cho người xem.
- Fail-closed: ghi nhật ký lỗi thì ngoại lệ lan ra, không trả luồng dữ liệu (giống F2).
- Route F2 đọc `attachment.raw` trực tiếp, không đi qua `ir.binary`, nên không bị ghi đôi.
- Giới hạn: đọc trực tiếp bằng ORM/RPC (`ir.attachment.read(['raw'])`) hoặc mã chạy `sudo()` không đi qua `ir.binary`
  nên không có nhật ký; tệp chưa gắn bản ghi (`res_id = 0`, widget vừa tải lên khi form chưa lưu) chưa thuộc nhân sự nào nên cũng không ghi.
"""
from odoo import api, models

DISCIPLINE = 'edu.hr.discipline'


class IrBinary(models.AbstractModel):
    _inherit = 'ir.binary'

    def _get_stream_from(self, record, *args, **kwargs):
        stream = super()._get_stream_from(record, *args, **kwargs)
        self._edu_hr_log_discipline_stream(record)
        return stream

    @api.model
    def _edu_hr_log_discipline_stream(self, record):
        """Ghi nhật ký nếu `record` là tệp đính kèm của một quyết định Kỷ luật; lỗi ghi thì lan ra (không trả tệp)."""
        if record._name != 'ir.attachment' or len(record) != 1:
            return
        attachment = record.sudo()
        if attachment.res_model != DISCIPLINE or not attachment.res_id:
            return
        discipline = self.env[DISCIPLINE].sudo().with_context(active_test=False).browse(attachment.res_id).exists()
        if not discipline:
            return
        # self.env.uid là người đang gọi (request.env), kể cả khi `_find_record` trả bản ghi sudo.
        self.env['edu.hr.attachment.access']._log_discipline_download(attachment, discipline)
