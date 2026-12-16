"""Hàm tiện ích đọc và chuẩn hóa file Excel nhập đơn vị / nhân sự."""
import datetime
import io
import unicodedata

from odoo import _
from odoo.exceptions import UserError

from ..text_utils import norm_text

CLEAR_TOKEN = '[XOA]'
# Số dòng dữ liệu tối đa của MỘT tệp nhân sự. Lưu cả tệp là một yêu cầu HTTP; ở chế độ không worker (cấu hình thật),
# yêu cầu chạy quá `limit_time_real` (120 s) làm cả dịch vụ khởi động lại. Chọn theo ca CHẬM NHẤT: Administrator (Odoo sinh sẵn
# ảnh đại diện khi người có quyền ghi `ir.ui.view` tạo hồ sơ), đo trên bản sao dữ liệu thật: ≈ 61 s cho 1.000 dòng, còn 2.000 dòng
# vượt giới hạn máy chủ (xem STATUS.md, Đợt H3).
MAX_STAFF_ROWS = 1000

UNIT_COLUMNS = {
    'unit_code': ['ma don vi'],
    'name': ['ten don vi'],
    'unit_type': ['loai don vi'],
    'parent_code': ['ma don vi cha'],
    'display_group': ['nhom hien thi'],
}

STAFF_COLUMNS = {
    'staff_code': ['ma nhan su'],
    'name': ['ho va ten', 'ho ten'],
    'email': ['email'],
    'unit_code': ['ma don vi'],
    'faculty_code': ['khoa'],
    'dept_code': ['bo mon'],
    'is_lecturer': ['giang vien'],
    'is_staff': ['chuyen vien'],
    'civil_servant_no': ['so hieu cong chuc'],
    'alias_name': ['ten goi khac'],
    'sex': ['gioi tinh'],
    'birthday': ['ngay sinh'],
    'place_of_birth': ['noi sinh'],
    'native_place': ['que quan'],
    'identification_id': ['cccd'],
    'ethnicity': ['dan toc'],
    'religion': ['ton giao'],
    'phone': ['dien thoai'],
    'permanent_address': ['dia chi thuong tru'],
    'contact_address': ['dia chi lien lac'],
    'position_title': ['chuc vu'],
    'job': ['chuc danh'],
    'vtvl': ['ma vtvl', 'vtvl'],
    'grade': ['bac', 'bac nghe nghiep'],
    'degree': ['hoc vi'],
    'academic_rank': ['hoc ham'],
    'lecturer_type': ['loai giang vien'],
    'bank_account': ['so tai khoan'],
    'bank_name': ['ten ngan hang'],
    'tax_code': ['ma so thue'],
    'height': ['chieu cao'],
    'weight': ['can nang'],
    'health_status': ['tinh trang suc khoe'],
    'blood_group': ['nhom mau'],
    'status': ['trang thai nhan su', 'trang thai'],
    'status_date': ['ngay hieu luc trang thai', 'ngay hieu luc'],
    'status_reason': ['ly do trang thai', 'ly do'],
}

# Đợt 2.21: sheet "Vai và kiêm nhiệm" của tệp nhân sự (tìm theo tên đã chuẩn hóa, không theo vị trí; sheet hồ sơ vẫn là
# sheet đầu). Dòng Vai cấp vai quản lý như Ma trận phân quyền; dòng Kiêm nhiệm tạo kiêm nhiệm chuyên viên của giảng viên.
ROLE_SHEET = 'vai va kiem nhiem'
ROLE_SHEET_TITLE = 'Vai và kiêm nhiệm'
ROLE_COLUMNS = {
    'kind': ['loai dong'],
    'staff_code': ['ma nhan su'],
    'name': ['ho va ten', 'ho ten'],
    'role': ['vai'],
    'unit_code': ['ma don vi'],
    'post_position': ['chuc vu kiem nhiem'],
    'decision_no': ['so quyet dinh', 'so qd'],
    'date_from': ['ngay hieu luc'],
    'date_to': ['ngay ket thuc'],
    'end_decision_no': ['so qd mien nhiem', 'so quyet dinh mien nhiem'],
    'note': ['ghi chu'],
}
# Cột bắt buộc của sheet (theo thứ tự hiện trong thông báo lỗi). "Chức vụ kiêm nhiệm" chỉ bắt buộc ở dòng Kiêm nhiệm.
ROLE_REQUIRED_COLUMNS = [
    ('kind', 'Loại dòng'), ('staff_code', 'Mã nhân sự'), ('role', 'Vai'), ('unit_code', 'Mã đơn vị'),
    ('decision_no', 'Số quyết định'), ('date_from', 'Ngày hiệu lực'),
]

STATUS_ALIASES = {
    'dang cong tac': 'active',
    'tam nghi': 'on_leave',
    'da nghi viec': 'resigned',
    'nghi viec': 'resigned',
    'da nghi huu': 'retired',
    'nghi huu': 'retired',
}

SEX_ALIASES = {'nam': 'male', 'nu': 'female', 'khac': 'other'}


def norm_code(value):
    value = cell_text(value)
    return value.upper() if value else None


def cell_text(value):
    """Đọc ô thành văn bản (None nếu trống)."""
    if value is None:
        return None
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.strftime('%Y-%m-%d')
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    # NFC: Excel của macOS và một số bộ gõ ghi dấu tiếng Việt dạng tổ hợp (NFD); lưu nguyên thì cùng một tên có hai
    # dạng mã hóa, nhập lại bị coi là "Cập nhật" và tìm kiếm theo tên gõ trên trình duyệt (NFC) không thấy.
    text = unicodedata.normalize('NFC', str(value)).strip()
    return text or None


def is_numeric_cell(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def parse_date(value):
    """Nhận ô kiểu ngày hoặc chuỗi dd/mm/yyyy, dd-mm-yyyy, yyyy-mm-dd. Từ chối định dạng mơ hồ."""
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    text = cell_text(value)
    if not text:
        return None
    for fmt in ('%d/%m/%Y', '%d-%m-%Y', '%Y-%m-%d'):
        try:
            return datetime.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(_('Ngày "%s" không hợp lệ (dùng dd/mm/yyyy).', text))


def parse_flag(value):
    """1/x/có -> True; 0/không/trống -> False; không có cột -> None do nơi gọi xử lý."""
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if is_numeric_cell(value):
        if value in (0, 1):
            return bool(value)
        raise ValueError(_('Giá trị "%s" không hợp lệ (chỉ 1 hoặc 0).', value))
    text = norm_text(value)
    if text in ('1', 'x', 'co', 'true', 'yes', 'y'):
        return True
    if text in ('0', '', 'khong', 'false', 'no', 'n'):
        return False
    raise ValueError(_('Giá trị "%s" không hợp lệ (chỉ 1 hoặc 0).', cell_text(value)))


def parse_float(value):
    if value is None:
        return None
    if is_numeric_cell(value):
        return float(value)
    text = cell_text(value)
    try:
        return float(text.replace(',', '.'))
    except (ValueError, AttributeError):
        raise ValueError(_('Giá trị số "%s" không hợp lệ.', text))


def _open_workbook(data):
    try:
        import openpyxl
    except ImportError:  # pragma: no cover
        raise UserError(_('Thiếu thư viện openpyxl để đọc file Excel.'))
    try:
        return openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001
        raise UserError(_('Không đọc được file Excel (.xlsx): %s', exc))


def _blank(row):
    return all(c is None or (isinstance(c, str) and not c.strip()) for c in row)


def _read_rows(sheet, columns):
    """(tiêu đề: list khóa nội bộ hoặc None nếu không tìm thấy, các dòng dữ liệu, có ô nào không trống).

    Dòng tiêu đề là dòng đầu tiên khớp ít nhất 2 tiêu đề đã biết."""
    alias_to_key = {alias: key for key, aliases in columns.items() for alias in aliases}
    header = None
    rows = []
    content = False
    for row_no, row in enumerate(sheet.iter_rows(values_only=True), start=1):
        if _blank(row):
            continue
        content = True
        if header is None:
            normed = [norm_text(c) if c is not None else '' for c in row]
            if sum(1 for h in normed if h in alias_to_key) >= 2:
                header = [alias_to_key.get(h) for h in normed]
            continue
        rec = {}
        for key, value in zip(header, row):
            if key and key not in rec:
                rec[key] = value
        rows.append((row_no, rec))
    return header, rows, content


def read_sheet(data, columns):
    """Đọc sheet đầu tiên.

    Trả về (cột_có_trong_file: set khóa nội bộ, danh_sách [(số_dòng, {khóa_nội_bộ: giá_trị_gốc})]).
    Dòng tiêu đề là dòng đầu tiên khớp ít nhất 2 tiêu đề đã biết.
    """
    workbook = _open_workbook(data)
    try:
        header, rows, _content = _read_rows(workbook.worksheets[0], columns)
    finally:
        workbook.close()
    if header is None:
        raise UserError(_(
            'Không tìm thấy dòng tiêu đề hợp lệ trong file. Hãy dùng file mẫu của hệ thống.'))
    return {k for k in header if k}, rows


def read_named_sheet(data, title_key, columns):
    """Đọc sheet có tên (đã chuẩn hóa bằng `norm_text`) bằng `title_key`, không theo vị trí.

    Trả về None nếu tệp không có sheet đó; ngược lại (vị trí sheet tính từ 0, cột có trong sheet, các dòng dữ liệu). Sheet
    có nội dung mà không có dòng tiêu đề hợp lệ thì báo lỗi; sheet trống trả về không cột, không dòng."""
    workbook = _open_workbook(data)
    try:
        for index, sheet in enumerate(workbook.worksheets):
            if norm_text(sheet.title) != title_key:
                continue
            header, rows, content = _read_rows(sheet, columns)
            if header is None:
                if content:
                    raise UserError(_('Sheet "%s" không có dòng tiêu đề hợp lệ. Hãy dùng file mẫu của hệ thống.',
                                      sheet.title))
                return index, set(), []
            return index, {k for k in header if k}, rows
        return None
    finally:
        workbook.close()
