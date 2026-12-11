"""Chatter của NCKH và KPI chỉ để ghi nhật ký, không phát sinh thông báo nào (11/12/2026; dùng chung cho 6 model).

`mail.thread` mặc định thông báo cho người theo dõi và người được nhắc tên qua email, hộp thư trong ứng dụng và đẩy web.
Với NCKH và KPI điều đó không mong muốn: tên miền email nhân sự là tên miền thật (CLAUDE.md mục 2.4) và việc nhắc hạn đã chốt là
chỉ hiện cờ trên màn hình (Q23). Vì vậy:

* `_notify_thread` trả về rỗng: tin nhắn vẫn được ghi (nhật ký, theo dõi thay đổi trường) nhưng không tạo `mail.mail`,
  `mail.notification` (cả email lẫn hộp thư trong ứng dụng), thông báo đẩy hay thư tự động vắng mặt, kể cả khi ai đó thêm
  người theo dõi hoặc gọi `message_post(partner_ids=...)`;
* tạo bản ghi không tự thêm người tạo vào danh sách theo dõi (`mail_create_nosubscribe`).

Dùng chung cho sáu model là `mail.thread`: năm học, bản ghi NCKH, tổng hợp NCKH (module này) và bộ tiêu chí, kỳ, phiếu KPI
(`edu_hr_kpi`). Không model nào trong số đó dùng `mail.activity`; các dòng phụ không phải `mail.thread`.
"""
from odoo import api, models


class EduHrSilentThread(models.AbstractModel):
    _name = 'edu.hr.silent.thread'
    _inherit = ['mail.thread']
    _description = 'Chatter không gửi thông báo'

    @api.model_create_multi
    def create(self, vals_list):
        return super(EduHrSilentThread, self.with_context(mail_create_nosubscribe=True)).create(vals_list)

    def _notify_thread(self, message, msg_vals=False, **kwargs):
        return []
