import re
import unicodedata


def norm_text(value):
    """Chuẩn hóa chuỗi tiếng Việt để so khớp tiêu đề và danh mục."""
    text = unicodedata.normalize('NFD', str(value).lower()).replace('đ', 'd')
    text = ''.join(char for char in text if unicodedata.category(char) != 'Mn')
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', text).split())
