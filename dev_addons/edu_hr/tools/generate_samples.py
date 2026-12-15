"""Sinh file Excel mẫu và template cho edu_hr.

Chạy bằng Python của Odoo:
  "C:\\Program Files\\Odoo 19.0.20261102\\python\\python.exe" -I dev_addons\\edu_hr\\tools\\generate_samples.py

Nguồn dữ liệu: 50 dòng hồ sơ mẫu và 20 dòng đơn vị người dùng đã cung cấp (ảnh/PDF).
Các dòng đơn vị NGOÀI ảnh (bộ môn, trung tâm) được suy ra từ sơ đồ tổ chức và Excel nhân sự;
được đánh dấu trong cột "Ghi chú" (cột này bị bỏ qua khi nhập).
"""
import os
import re

import openpyxl
from openpyxl.styles import Font

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static', 'xls')

UNIT_HEADERS = ['STT', 'Mã đơn vị', 'Tên đơn vị', 'Loại đơn vị', 'Mã đơn vị cha',
                'Nhóm hiển thị', 'Ghi chú']
UNITS_SEEN = [
    ('truong', 'Ban giám hiệu Trường', 'Trường', '', ''),
    ('K_DDT', 'Khoa Điện – Điện tử', 'Khoa', 'TRUONG', 'Đào tạo'),
    ('K_CKCTM', 'Khoa Cơ khí chế tạo máy', 'Khoa', 'TRUONG', 'Đào tạo'),
    ('K_KT', 'Khoa Kinh tế', 'Khoa', 'TRUONG', 'Đào tạo'),
    ('K_CKDL', 'Khoa Cơ khí động lực', 'Khoa', 'TRUONG', 'Đào tạo'),
    ('K_DTQT', 'Khoa Đào tạo quốc tế', 'Khoa', 'TRUONG', 'Đào tạo'),
    ('K_XD', 'Khoa Xây dựng', 'Khoa', 'TRUONG', 'Đào tạo'),
    ('K_HHTP', 'Khoa CNHH và Thực phẩm', 'Khoa', 'TRUONG', 'Đào tạo'),
    ('K_CNTT', 'Khoa Công nghệ thông tin', 'Khoa', 'TRUONG', 'Đào tạo'),
    ('K_TTDL', 'Khoa Thời trang và Du lịch', 'Khoa', 'TRUONG', 'Đào tạo'),
    ('K_INTT', 'Khoa In và Truyền thông', 'Khoa', 'TRUONG', 'Đào tạo'),
    ('K_NN', 'Khoa Ngoại ngữ', 'Khoa', 'TRUONG', 'Đào tạo'),
    ('K_KHUD', 'Khoa Khoa học ứng dụng', 'Khoa', 'TRUONG', 'Đào tạo'),
    ('K_CTL', 'Khoa Chính trị và Luật', 'Khoa', 'TRUONG', 'Đào tạo'),
    ('V_SPKT', 'Viện Sư phạm kỹ thuật', 'Viện', 'TRUONG', 'Đào tạo'),
    ('P_DT', 'Phòng Đào tạo', 'Phòng', 'TRUONG', 'Chức năng'),
    ('P_DTKCQ', 'Phòng Đào tạo không chính quy', 'Phòng', 'TRUONG', 'Chức năng'),
    ('P_KHCN', 'Phòng Khoa học Công nghệ', 'Phòng', 'TRUONG', 'Chức năng'),
    ('P_TCHC', 'Phòng Tổ chức – Hành chính', 'Phòng', 'TRUONG', 'Chức năng'),
    ('P_KHTC', 'Phòng Kế hoạch – Tài chính', 'Phòng', 'TRUONG', 'Chức năng'),
]
NOTE_INFERRED = 'Suy ra từ sơ đồ tổ chức; mã ngoài ảnh cần xác nhận'
BO_MON = [
    ('BM_KTTC', 'Bộ môn Kế toán tài chính'),
    ('BM_QTKD', 'Bộ môn Quản trị kinh doanh'),
    ('BM_LOG', 'Bộ môn Logistics'),
    ('BM_TMDT', 'Bộ môn Thương mại điện tử'),
    ('BM_KDQT', 'Bộ môn Kinh doanh quốc tế'),
]
TRUNG_TAM = [
    ('TT_DHS', 'Trung tâm Dạy học số', 'Trung tâm'),
    ('TT_STKN', 'Trung tâm Sáng tạo và Khởi nghiệp', 'Trung tâm'),
    ('TT_TTMT', 'Trung tâm Thông tin – Máy tính', 'Trung tâm'),
    ('TT_CNPM', 'Trung tâm Công nghệ Phần mềm', 'Trung tâm'),
    ('TT_GDTC', 'Trung tâm Giáo dục Thể chất', 'Trung tâm'),
    ('TT_GDQPAN', 'Trung tâm Giáo dục Quốc phòng An ninh', 'Trung tâm'),
    ('TT_DV', 'Trung tâm Dịch vụ', 'Trung tâm'),
    ('TR_THKTTH', 'Trường Trung học Kỹ thuật Thực hành', 'Trường'),
    ('TT_TH', 'Trung tâm Tin học', 'Trung tâm'),
    ('TT_VN', 'Trung tâm Việt – Nhật', 'Trung tâm'),
    ('TT_DTNH', 'Trung tâm Đào tạo Ngắn hạn', 'Trung tâm'),
    ('TT_PTNN', 'Trung tâm Phát triển Ngôn ngữ', 'Trung tâm'),
]

STAFF_HEADERS = [
    'STT', 'Mã nhân sự', 'Họ và tên', 'Email', 'Mã đơn vị', 'Khoa', 'Bộ môn', 'Giảng viên',
    'Chuyên viên', 'Số hiệu công chức', 'Tên gọi khác', 'Giới tính', 'Ngày sinh', 'Nơi sinh',
    'Quê quán', 'CCCD', 'Dân tộc', 'Tôn giáo', 'Điện thoại', 'Địa chỉ thường trú',
    'Địa chỉ liên lạc', 'Chức vụ', 'Chức danh', 'Học vị', 'Học hàm', 'Loại giảng viên',
    'Số tài khoản', 'Tên ngân hàng', 'Chiều cao', 'Cân nặng',
    'Tình trạng sức khỏe', 'Nhóm máu', 'Trạng thái nhân sự',
]
STATUS_HEADERS = ['Ngày hiệu lực trạng thái', 'Lý do trạng thái']
VTVL_HEADERS = ['Mã VTVL', 'Bậc']          # A3: cột tùy chọn, chỉ có trong file mẫu/template

VTVL_GUIDE = [
    'Cột "Mã VTVL" và "Bậc" (tùy chọn) – vị trí việc làm và bậc nghề nghiệp của viên chức.',
    '- Mã VTVL: nhập đúng mã CM../HT.. ở sheet "Danh mục VTVL" (không phân biệt hoa/thường, bỏ qua khoảng trắng). '
    'Mã không có, đã ngừng dùng hoặc là mã quản lý (QL..) thì dòng báo lỗi, hệ thống không tự tạo danh mục.',
    '- Bậc: nhập số 1–5 (hoặc "Bậc 3"); phải thuộc các bậc hợp lệ của VTVL đó. Bậc không nhập mà không có VTVL, '
    'hoặc VTVL giữ bậc theo vị trí đang giữ (HT55), thì báo lỗi.',
    '- Ô trống khi cập nhật = giữ dữ liệu cũ. Muốn xóa, nhập [XOA] (xóa Mã VTVL thì Bậc cũng bị xóa).',
    '- Bậc tự xác định khi bỏ trống Bậc mà có Mã VTVL: VTVL chỉ có một bậc thì lấy bậc đó; CM76 (Giảng viên đại học) tự gán '
    'theo cột Chức danh/Học hàm (Giảng viên 3, Giảng viên chính 4, Giảng viên cao cấp/Giáo sư/Phó Giáo sư 5). '
    'VTVL nhiều bậc khác thì để trống và cảnh báo ở bước xem trước, không tự đoán.',
    '- Chức vụ quản lý (Hiệu trưởng, Trưởng khoa…) không nhập ở file này mà cấp ở menu "Ma trận phân quyền".',
]


def vtvl_catalog():
    """Đọc (mã, nhóm, chức danh, các bậc hợp lệ) của VTVL không phải quản lý từ data/edu_hr_vtvl.xml."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'edu_hr_vtvl.xml')
    with open(path, encoding='utf-8') as handle:
        text = handle.read()
    result = []
    for block in re.findall(r'<record id="vtvl_[^"]+" model="edu.hr.vtvl">(.*?)</record>', text, re.S):
        field = lambda name: (re.search(r'<field name="%s">(.*?)</field>' % name, block, re.S) or [None, ''])[1]
        group = field('vtvl_group')
        if group == 'QL':
            continue
        grades = ', '.join(sorted(re.findall(r"ref\('grade_(\d)'\)", block))) or '(giữ bậc đang giữ)'
        result.append([field('code'), group, field('title'), grades])
    return result

NAMES = [
    'Nguyễn Minh An', 'Trần Thu Bình', 'Lê Quốc Cường', 'Phạm Ngọc Diễm', 'Hoàng Đức Duy',
    'Vũ Thanh Hà', 'Đặng Tuấn Hưng', 'Bùi Ngọc Khánh', 'Đỗ Minh Khang', 'Hồ Thị Lan',
    'Ngô Quang Lâm', 'Dương Ngọc Linh', 'Lý Thành Long', 'Mai Thảo My', 'Phan Đức Nam',
    'Võ Hoài Ngân', 'Đinh Hải Phong', 'Đoàn Bảo Quyên', 'Trịnh Minh Quân', 'Tạ Ngọc Thảo',
    'Nguyễn Anh Tuấn', 'Trần Mai Uyên', 'Lê Hoàng Việt', 'Phạm Thanh Xuân', 'Hoàng Gia Bảo',
    'Vũ Ngọc Yến', 'Đặng Quốc Đạt', 'Bùi Thanh Hằng', 'Đỗ Anh Kiệt', 'Hồ Phương Nhi',
    'Ngô Minh Phúc', 'Dương Thu Trang', 'Lý Đức Thành', 'Mai Ngọc Trâm', 'Phan Quang Vinh',
    'Võ Bảo Châu', 'Đinh Minh Đức', 'Đoàn Thùy Dung', 'Trịnh Hải Sơn', 'Tạ Thanh Tâm',
    'Nguyễn Quốc Thắng', 'Trần Ngọc Ánh', 'Lê Gia Huy', 'Phạm Mỹ Hạnh', 'Hoàng Minh Trí',
    'Vũ Thảo Nguyên', 'Đặng Hoài Phúc', 'Bùi Khánh Vy', 'Đỗ Thành Trung', 'Hồ Ngọc Trúc',
]
CITIES = ['TP. Hồ Chí Minh', 'Đồng Nai', 'Tây Ninh', 'Đà Nẵng', 'Hà Nội']
BM_CODES = [code for code, _name in BO_MON]
TT_CODES = [code for code, _name, _t in TRUNG_TAM]


def staff_rows(with_status_extra):
    """50 dòng theo đúng quy luật của dữ liệu mẫu (0760–0809)."""
    rows = []
    for idx in range(50):
        code = '%04d' % (760 + idx)
        lecturer = idx < 30
        both = lecturer and idx % 5 == 0
        if idx < 25:
            unit, faculty, dept = 'K_KT', 'K_KT', BM_CODES[idx % 5]
        elif idx < 28:
            unit, faculty, dept = 'K_DDT', 'K_DDT', ''
        elif idx < 30:
            unit, faculty, dept = 'K_CKCTM', 'K_CKCTM', ''
        else:
            unit, faculty, dept = TT_CODES[(idx - 30) % 12], '', ''
        day, month, year = idx % 27 + 1, idx % 12 + 1, 1980 + idx % 18
        degree = ('Thạc sĩ' if idx % 3 == 0 else 'Cử nhân') if not lecturer else (
            'Tiến sĩ' if idx % 3 == 0 else 'Thạc sĩ')
        status = 'Đang công tác'
        extra = ['', '']
        if idx == 48:
            status = 'Tạm nghỉ'
            extra = ['01/10/2026', 'Nghỉ không lương (dữ liệu minh họa)']
        if idx == 49:
            status = 'Đã nghỉ việc'
            extra = ['31/08/2026', 'Thôi việc theo nguyện vọng (dữ liệu minh họa)']
        row = [
            idx + 1, code, NAMES[idx], '%s@hcmute.edu.vn' % code, unit, faculty, dept,
            1 if lecturer else 0, 1 if (both or not lecturer) else 0, '', '',
            'Nam' if idx % 2 == 0 else 'Nữ', '%02d/%02d/%d' % (day, month, year),
            CITIES[idx % 5], CITIES[(idx + 1) % 5], '', 'Kinh', 'Không', '', '', '', '',
            'Giảng viên' if lecturer else 'Chuyên viên', degree, '',
            'Cơ hữu' if lecturer else '', '', '', '', '', '', '', status,
        ]
        if with_status_extra:
            row += extra
        rows.append(row)
    return rows


def save(path, headers, rows, text_cols=(), extra_sheets=()):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for row in rows:
        ws.append(row)
    for col in text_cols:
        for cell in ws[openpyxl.utils.get_column_letter(headers.index(col) + 1)]:
            cell.number_format = '@'
    for idx, header in enumerate(headers, start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = max(12, len(header) + 4)
    if extra_sheets:
        for title, sheet_rows in extra_sheets:
            sheet = wb.create_sheet(title)
            for row in sheet_rows:
                sheet.append(row)
            for cell in sheet[1]:
                cell.font = Font(bold=True)
            sheet.column_dimensions['A'].width = 14 if title != 'Hướng dẫn' else 120
            if title != 'Hướng dẫn':
                sheet.column_dimensions['C'].width = 70
                sheet.column_dimensions['D'].width = 22
    wb.save(path)
    print('Da ghi', path, len(rows), 'dong')


def main():
    os.makedirs(OUT, exist_ok=True)
    unit_rows = [[i + 1, *row, ''] for i, row in enumerate(UNITS_SEEN)]
    n = len(unit_rows)
    for code, name in BO_MON:
        n += 1
        unit_rows.append([n, code, name, 'Bộ môn', 'K_KT', 'Đào tạo', NOTE_INFERRED])
    for code, name, unit_type in TRUNG_TAM:
        n += 1
        unit_rows.append([n, code, name, unit_type, 'TRUONG', 'Hỗ trợ', NOTE_INFERRED])
    save(os.path.join(OUT, 'du_lieu_don_vi_mau.xlsx'), UNIT_HEADERS, unit_rows, ('Mã đơn vị', 'Mã đơn vị cha'))

    # Template (chỉ tiêu đề + vài dòng ví dụ)
    save(os.path.join(OUT, 'mau_don_vi.xlsx'), UNIT_HEADERS[:-1],
         [[1, 'TRUONG', 'Ban giám hiệu Trường', 'Trường', '', ''],
          [2, 'K_KT', 'Khoa Kinh tế', 'Khoa', 'TRUONG', 'Đào tạo'],
          [3, 'BM_KTTC', 'Bộ môn Kế toán tài chính', 'Bộ môn', 'K_KT', 'Đào tạo']],
         ('Mã đơn vị', 'Mã đơn vị cha'))
    headers = STAFF_HEADERS + STATUS_HEADERS
    full = staff_rows(True)
    # Sheet đầu là dữ liệu (nhập chỉ đọc sheet đầu); hai sheet sau chỉ để tra cứu.
    template_rows = [row + ['', ''] for row in full[:2]]
    save(os.path.join(OUT, 'mau_nhan_su.xlsx'), headers + VTVL_HEADERS, template_rows,
         ('Mã nhân sự', 'Mã đơn vị', 'Khoa', 'Bộ môn', 'Số hiệu công chức', 'CCCD', 'Số tài khoản'),
         extra_sheets=(('Hướng dẫn', [['Hướng dẫn nhập Mã VTVL và Bậc']] + [[line] for line in VTVL_GUIDE]),
                       ('Danh mục VTVL', [['Mã VTVL', 'Nhóm', 'Tên VTVL', 'Bậc hợp lệ']] + vtvl_catalog())))

    # Dữ liệu mẫu
    text_cols = ('Mã nhân sự', 'Mã đơn vị', 'Khoa', 'Bộ môn', 'Số hiệu công chức', 'CCCD', 'Số tài khoản')
    save(os.path.join(OUT, 'du_lieu_nhan_su_mau_50.xlsx'), headers, full, text_cols)
    pick = ['0760', '0761', '0780', '0785', '0788', '0790', '0797', '0799', '0808', '0809']
    # Lần 1: file giống file thật (không có 2 cột ngày hiệu lực/lý do) -> dòng 0809 phải báo lỗi.
    first = [r[:len(STAFF_HEADERS)] for r in staff_rows(False) if r[1] in pick]
    save(os.path.join(OUT, 'nghiem_thu_10_lan1.xlsx'), STAFF_HEADERS, first, text_cols)
    # Lần 2: đã bổ sung ngày hiệu lực và lý do.
    second = [r for r in full if r[1] in pick]
    save(os.path.join(OUT, 'nghiem_thu_10_lan2.xlsx'), headers, second, text_cols)


if __name__ == '__main__':
    main()
