# -*- coding: utf-8 -*-
"""Di chuyển dữ liệu cho Đợt F1 (19.0.2.13.0). Idempotent, KHÔNG sửa dữ liệu nghiệp vụ.

Chỉ một việc: cron "áp dụng điều chuyển" trước đây chạy 1 ngày/lần; Đợt E đổi chu kỳ sang 5 phút nhưng
không đặt lại `nextcall`, nên cron có thể đợi tới lần chạy cũ (có thể xa tới 1 ngày). Hàm dưới chỉ RÚT NGẮN
`nextcall` về hiện tại khi đang xa hơn một chu kỳ; không bao giờ kéo dài, không đụng cron khác, không đụng
cron đang tắt. Chạy lặp không đổi kết quả (lần sau `nextcall` đã không còn xa hơn một chu kỳ).
Thêm vai `secretary_faculty` chỉ là giá trị mới của trường lựa chọn (cột chuỗi): không đổi lược đồ.
"""
import logging
from datetime import timedelta

from odoo import fields

_logger = logging.getLogger(__name__)

TRANSFER_CRON = 'edu_hr.ir_cron_edu_hr_apply_transfers'


def shorten_transfer_cron_nextcall(env):
    """Trả True nếu đã rút ngắn `nextcall`."""
    cron = env.ref(TRANSFER_CRON, raise_if_not_found=False)
    if not cron or not cron.sudo().active:
        return False
    cron = cron.sudo()
    now = fields.Datetime.now()
    interval = {'minutes': timedelta(minutes=cron.interval_number)}.get(cron.interval_type)
    if not interval or not cron.nextcall or cron.nextcall <= now + interval:
        return False
    _logger.info('edu_hr 2.13.0: cron "%s" nextcall %s -> %s (rút ngắn, không đổi dữ liệu khác).',
                 cron.cron_name, cron.nextcall, now)
    cron.nextcall = now
    return True
