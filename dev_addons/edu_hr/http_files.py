"""Hàm thuần cho route tải file nhân sự (Đợt F2): trần kích thước, làm sạch tên tệp, tiêu đề tải về."""
import re
import unicodedata
from urllib.parse import quote

from werkzeug.exceptions import LengthRequired, RequestEntityTooLarge

# 10 MB cho tệp (kiểm ở `check_attachment_file`) + 1 MB cho phần còn lại của form multipart.
MAX_UPLOAD_REQUEST_BYTES = 11 * 1024 * 1024
MAX_FILENAME_LENGTH = 150
FALLBACK_FILENAME = 'tep-dinh-kem'

_CONTROL = re.compile(r'[\x00-\x1f\x7f]')
_UNSAFE = re.compile(r'["\\/]')


def check_upload_size(httprequest):
    """Kiểm trần theo Content-Length TRƯỚC KHI đọc bất kỳ byte nội dung nào (không chạm vào `.files`/`.form`).

    Thiếu Content-Length (chunked) thì từ chối: không thể biết kích thước trước khi đọc.
    """
    length = httprequest.content_length
    if length is None:
        raise LengthRequired()
    if length > MAX_UPLOAD_REQUEST_BYTES:
        raise RequestEntityTooLarge()


def safe_filename(name):
    """Tên tệp an toàn để lưu và để đặt trong Content-Disposition: bỏ ký tự điều khiển, thay dấu nháy kép,
    gạch chéo và gạch chéo ngược, chỉ lấy phần sau cùng của đường dẫn, giới hạn độ dài và giữ đuôi."""
    if not isinstance(name, str):
        return FALLBACK_FILENAME
    name = unicodedata.normalize('NFC', name)
    name = _CONTROL.sub('', name.replace('\\', '/'))
    name = name.rsplit('/', 1)[-1]
    name = _UNSAFE.sub('_', name).strip(' .\t')
    if not name or name.startswith('.') and '.' not in name[1:]:
        return FALLBACK_FILENAME
    if len(name) > MAX_FILENAME_LENGTH:
        stem, dot, ext = name.rpartition('.')
        if dot and 0 < len(ext) <= 10:
            name = stem[:MAX_FILENAME_LENGTH - len(ext) - 1] + '.' + ext
        else:
            name = name[:MAX_FILENAME_LENGTH]
    return name or FALLBACK_FILENAME


def content_disposition(name):
    """Một dòng tiêu đề `attachment` (không bao giờ inline): tên ASCII trong dấu nháy kép + `filename*` UTF-8."""
    clean = safe_filename(name)
    ascii_name = unicodedata.normalize('NFKD', clean).encode('ascii', 'ignore').decode('ascii')
    ascii_name = _CONTROL.sub('', ascii_name).replace('"', '_').replace('\\', '_').strip() or FALLBACK_FILENAME
    return "attachment; filename=\"%s\"; filename*=UTF-8''%s" % (ascii_name, quote(clean, safe=''))
