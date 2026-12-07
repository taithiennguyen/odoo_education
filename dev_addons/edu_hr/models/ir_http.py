import json

from werkzeug.exceptions import HTTPException

from odoo import models
from odoo.http import request

from ..http_files import SECURITY_HEADERS, UPLOAD_PATH, upload_error_message


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    def session_info(self):
        info = super().session_info()
        if info.get('uid') and info.get('is_internal_user'):
            xmlid = self.env.user._edu_hr_home_action()
            if xmlid:
                action = self.env.ref(xmlid, raise_if_not_found=False)
                if action:
                    info['home_action_id'] = action.id
        return info

    @classmethod
    def _handle_error(cls, exception):
        """Route tải tệp của F2: lỗi 411/413/CSRF xảy ra TRƯỚC hàm xử lý (Odoo đọc form để kiểm CSRF), nên câu trả lời
        mặc định là trang HTML tiếng Anh. Chỉ với đường dẫn này và chỉ ba lỗi đó, trả JSON tiếng Việt cùng mã trạng thái."""
        if isinstance(exception, HTTPException) and request.httprequest.path == UPLOAD_PATH:
            message = upload_error_message(exception)
            if message:
                response = request.make_response(
                    json.dumps({'error': message}, ensure_ascii=False),
                    headers=[('Content-Type', 'application/json; charset=utf-8')])
                response.status_code = exception.code
                for name, value in SECURITY_HEADERS:
                    response.headers[name] = value
                return response
        return super()._handle_error(exception)
