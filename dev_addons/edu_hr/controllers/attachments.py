# -*- coding: utf-8 -*-
"""Route tải file nhân sự theo phạm vi (Đợt F2). Không dùng `/web/content` cho file nhân sự.

- `GET  /edu_hr/attachment/<id>`    : tải xuống; mọi quyết định cho phép ở `edu.hr.attachment.access`.
- `POST /edu_hr/attachment/upload`  : tải lên (CSRF bật, trần 11 MB kiểm theo Content-Length trước khi đọc nội dung).
Mặc định từ chối; lỗi quyền luôn trả cùng một nội dung 403 (không tiết lộ tệp/bản ghi có tồn tại hay không).
"""
import json
import logging

from werkzeug.exceptions import BadRequest, HTTPException

from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.http import request

from ..http_files import MAX_UPLOAD_REQUEST_BYTES, check_upload_size, content_disposition

_logger = logging.getLogger(__name__)
ACCESS = 'edu.hr.attachment.access'
FORBIDDEN = 'Không có quyền truy cập.'
SECURITY_HEADERS = (
    ('X-Content-Type-Options', 'nosniff'),
    ('Cache-Control', 'private, no-store, max-age=0'),
    ('Pragma', 'no-cache'),
    ('Content-Security-Policy', "sandbox; default-src 'none'"),
    ('Referrer-Policy', 'no-referrer'),
    ('X-Frame-Options', 'DENY'),
)


def _json(payload, status=200):
    response = request.make_response(
        json.dumps(payload, ensure_ascii=False), headers=[('Content-Type', 'application/json; charset=utf-8')])
    response.status_code = status
    for header in SECURITY_HEADERS:
        response.headers[header[0]] = header[1]
    return response


class EduHrAttachments(http.Controller):

    @http.route('/edu_hr/attachment/<int:attachment_id>', type='http', auth='user', methods=['GET'],
                sitemap=False)
    def download(self, attachment_id, **kw):
        try:
            attachment, _record = request.env[ACCESS].authorize_download(attachment_id)
        except AccessError:
            return _json({'error': FORBIDDEN}, 403)
        except Exception:      # fail-closed: lỗi bất kỳ (kể cả ghi log kỷ luật) thì KHÔNG trả tệp
            _logger.exception('edu_hr: tải tệp %s thất bại', attachment_id)
            return _json({'error': 'Không tải được tệp.'}, 500)
        mimetype = (attachment.mimetype or '').lower()
        if not mimetype or mimetype.startswith('text/') or any(
                bad in mimetype for bad in ('html', 'xml', 'svg', 'javascript', 'script')):
            mimetype = 'application/octet-stream'      # không bao giờ để trình duyệt diễn giải nội dung như trang web
        response = request.make_response(attachment.raw, headers=[
            ('Content-Type', mimetype),
            ('Content-Disposition', content_disposition(attachment.name)),
        ])
        for header in SECURITY_HEADERS:
            response.headers[header[0]] = header[1]
        return response

    @http.route('/edu_hr/attachment/upload', type='http', auth='user', methods=['POST'], csrf=True,
                sitemap=False, max_content_length=MAX_UPLOAD_REQUEST_BYTES)
    def upload(self, **kw):
        httprequest = request.httprequest
        try:
            check_upload_size(httprequest)           # trước khi đọc bất kỳ byte nội dung nào
        except HTTPException as exc:
            return _json({'error': exc.description or exc.name}, exc.code)
        form = httprequest.form
        files = httprequest.files
        if set(files) != {'ufile'} or len(files.getlist('ufile')) != 1:
            return _json({'error': 'Cần đúng một tệp trong trường ufile.'}, 400)
        record_id = form.get('record_id', '')
        grant_id = form.get('grant_id') or False
        model = form.get('model')
        if (not model or not record_id.isascii() or not record_id.isdigit() or len(record_id) > 10
                or (grant_id and not (grant_id.isascii() and grant_id.isdigit() and len(grant_id) <= 10))):
            return _json({'error': 'Yêu cầu không hợp lệ.'}, 400)
        upload = files['ufile']
        raw = upload.stream.read(MAX_UPLOAD_REQUEST_BYTES + 1)
        try:
            result = request.env[ACCESS].store_upload(
                model, int(record_id), upload.filename, raw, int(grant_id) if grant_id else False)
        except AccessError:
            return _json({'error': FORBIDDEN}, 403)
        except UserError as exc:
            return _json({'error': str(exc)}, 400)
        return _json(result)
