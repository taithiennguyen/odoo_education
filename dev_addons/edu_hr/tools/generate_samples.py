"""Sinh file Excel mẫu và template cho edu_hr.

Chạy bằng Python của Odoo:
  "C:\\Program Files\\Odoo 19.0.20261102\\python\\python.exe" -I dev_addons\\edu_hr\\tools\\generate_samples.py

Mục tiêu (tham số, không có tham số = sinh tất cả tệp cũ): `template` (mau_nhan_su.xlsx), `sample29` (du_lieu_minh_hoa_29.xlsx và bản
sao ở documentation/edu_hr/mau; Đợt 2.21).

Nguồn dữ liệu: 50 dòng hồ sơ mẫu và 20 dòng đơn vị người dùng đã cung cấp (ảnh/PDF).
Các dòng đơn vị NGOÀI ảnh (bộ môn, trung tâm) được suy ra từ sơ đồ tổ chức và Excel nhân sự;
được đánh dấu trong cột "Ghi chú" (cột này bị bỏ qua khi nhập).
"""
import os
import re
import runpy

import openpyxl
from openpyxl.styles import Font

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'static', 'xls')
DOC_COPY = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'documentation', 'edu_hr', 'mau'))   # bản sao của tệp minh họa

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
    '- Chức vụ quản lý (Hiệu trưởng, Trưởng khoa…) không nhập ở cột Chức vụ của sheet Nhân sự mà cấp bằng sheet "Vai và kiêm nhiệm" '
    '(bên dưới) hoặc ở menu "Ma trận phân quyền".',
]

ROLE_SHEET_TITLE = 'Vai và kiêm nhiệm'
ROLE_HEADERS = ['Loại dòng', 'Mã nhân sự', 'Họ và tên', 'Vai', 'Mã đơn vị', 'Chức vụ kiêm nhiệm', 'Số quyết định',
                'Ngày hiệu lực', 'Ngày kết thúc', 'Số QĐ miễn nhiệm', 'Ghi chú']
ROLE_GUIDE = [
    'Sheet "Vai và kiêm nhiệm" (tùy chọn) – cấp vai quản lý và kiêm nhiệm chuyên viên ngay khi nhập hồ sơ. '
    'Sheet này phải đứng SAU sheet Nhân sự (sheet đầu); không có sheet này thì chỉ nhập hồ sơ như bình thường.',
    '- Một dòng một việc. Cột "Loại dòng": "Vai" hoặc "Kiêm nhiệm". Người ở sheet này là người đã có trong hệ thống hoặc người ở '
    'sheet Nhân sự của cùng tệp (cột "Họ và tên" chỉ để đối chiếu, khác tên trên hồ sơ thì cảnh báo).',
    '- Dòng Vai: cột "Vai" nhận 7 nhãn: Hiệu trưởng, Phó Hiệu trưởng, Trưởng đơn vị, Phó đơn vị, Trưởng bộ môn, Phó bộ môn, '
    'Thư ký khoa; chức danh (mã QL) hệ thống tự suy theo loại đơn vị như ở Ma trận phân quyền. Hiệu trưởng/Phó Hiệu trưởng là vai '
    'toàn trường: để trống Mã đơn vị. Các vai còn lại bắt buộc có Mã đơn vị là đơn vị GIỮ CHỨC (có thể khác đơn vị công tác chính).',
    '- Dòng Kiêm nhiệm: chỉ dành cho giảng viên kiêm chuyên viên. "Mã đơn vị" là đơn vị kiêm nhiệm (khác đơn vị công tác chính), '
    '"Chức vụ kiêm nhiệm" là chức vụ KHÔNG quản lý có trong danh mục (ví dụ "Chuyên viên"); chức vụ quản lý thì nhập ở dòng Vai. '
    'Người chỉ là chuyên viên gốc thì không có dòng Kiêm nhiệm: đánh dấu cột Chuyên viên của sheet Nhân sự.',
    '- Số quyết định và Ngày hiệu lực (dd/mm/yyyy) bắt buộc ở mọi dòng; các dòng được dùng chung một số quyết định. Ngày kết thúc '
    '(nếu có) của dòng Vai phải kèm Số QĐ miễn nhiệm.',
    '- Excel không thay người đang giữ chức vụ một người trong hệ thống và không tự thu hồi vai khác của cùng người ở cùng đơn vị: '
    'muốn thay thì dùng Ma trận phân quyền. Hơn 2 Phó cùng đơn vị (hoặc hơn 2 Phó Hiệu trưởng) chỉ là cảnh báo.',
    '- Cả tệp chỉ được lưu khi không còn dòng Lỗi hoặc Xung đột; lưu hồ sơ trước rồi mới lưu vai và kiêm nhiệm, cùng một lần.',
]
GUIDE_TITLE = 'Hướng dẫn nhập tệp nhân sự'
SAMPLE_UNITS = {                       # sheet Nhân sự của tệp minh họa dùng mã đơn vị của danh mục đơn vị thật (Danhmucdonvi.xlsx)
    'BGH': 'Ban Giám hiệu', 'P-QHDN': 'Phòng Quan hệ Doanh nghiệp', 'KHOA-KT': 'Khoa Kinh tế',
}
SAMPLE_DECISION = 'MH-%02d/QĐ'
SAMPLE_START = '01/09/2026'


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


def save(path, headers, rows, text_cols=(), extra_sheets=(), title=None):
    wb = openpyxl.Workbook()
    ws = wb.active
    if title:
        ws.title = title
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
        for sheet_title, sheet_rows in extra_sheets:
            sheet = wb.create_sheet(sheet_title)
            for row in sheet_rows:
                sheet.append(row)
            for cell in sheet[1]:
                cell.font = Font(bold=True)
            if sheet_title == ROLE_SHEET_TITLE:
                widths = (12, 14, 24, 18, 18, 24, 16, 14, 14, 18, 30)
                for idx, width in enumerate(widths, start=1):
                    sheet.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = width
                for letter in ('B', 'E'):                      # Mã nhân sự, Mã đơn vị: văn bản (giữ số 0 đầu)
                    for cell in sheet[letter]:
                        cell.number_format = '@'
            elif sheet_title == 'Hướng dẫn':
                sheet.column_dimensions['A'].width = 120
            else:
                sheet.column_dimensions['A'].width = 14
                sheet.column_dimensions['C'].width = 70
                sheet.column_dimensions['D'].width = 22
    wb.save(path)
    print('Da ghi', path, len(rows), 'dong')


def guide_sheet():
    return ('Hướng dẫn', [[GUIDE_TITLE]] + [[line] for line in VTVL_GUIDE + ROLE_GUIDE])


def sample_people():
    """29 người của tệp minh họa (dữ liệu GIẢ): 20 người Khoa Kinh tế, 4 Ban Giám hiệu, 5 Phòng Quan hệ doanh nghiệp.
    KT016 (Thư ký khoa) làm việc thẳng ở khoa nên không có Bộ môn (Thiện chốt phương án b, 17/12/2026)."""
    people = [dict(person) for person in runpy.run_path(os.path.join(HERE, 'sample_khoa_kt_20.py'))['KT_PEOPLE']]
    for person in people:
        if person['Mã nhân sự'] == 'KT016':
            person.pop('Bộ môn', None)

    def lecturer(code, name, sex, birth, title, degree, rank, grade):
        person = {'Mã nhân sự': code, 'Họ và tên': name, 'Mã đơn vị': 'BGH', 'Giảng viên': 1, 'Chuyên viên': 0,
                  'Giới tính': sex, 'Ngày sinh': birth, 'Nơi sinh': 'TP. Hồ Chí Minh', 'Quê quán': 'Đồng Nai', 'Dân tộc': 'Kinh',
                  'Tôn giáo': 'Không', 'Chức danh': title, 'Học vị': degree, 'Loại giảng viên': 'Cơ hữu',
                  'Trạng thái nhân sự': 'Đang công tác', 'Mã VTVL': 'CM76', 'Bậc': grade}
        if rank:
            person['Học hàm'] = rank
        return person

    def officer(code, name, sex, birth, title, degree, grade):
        return {'Mã nhân sự': code, 'Họ và tên': name, 'Mã đơn vị': 'P-QHDN', 'Giảng viên': 0, 'Chuyên viên': 1,
                'Giới tính': sex, 'Ngày sinh': birth, 'Nơi sinh': 'Đà Nẵng', 'Quê quán': 'Tây Ninh', 'Dân tộc': 'Kinh',
                'Tôn giáo': 'Không', 'Chức danh': title, 'Học vị': degree, 'Trạng thái nhân sự': 'Đang công tác',
                'Mã VTVL': 'HT34', 'Bậc': grade}

    people += [
        lecturer('BGH001', 'Lâm Quốc Huy', 'Nam', '05/05/1968', 'Giảng viên cao cấp', 'Tiến sĩ', 'Phó Giáo sư', 5),
        lecturer('BGH002', 'Hồ Thị Ngọc Trâm', 'Nữ', '12/08/1971', 'Giảng viên cao cấp', 'Tiến sĩ', 'Phó Giáo sư', 5),
        lecturer('BGH003', 'Ông Văn Khải', 'Nam', '20/03/1974', 'Giảng viên chính', 'Tiến sĩ', '', 4),
        lecturer('BGH004', 'Kiều Văn Sơn', 'Nam', '07/11/1976', 'Giảng viên chính', 'Tiến sĩ', '', 4),
        officer('QHDN001', 'Châu Thanh Bình', 'Nam', '15/06/1980', 'Chuyên viên chính', 'Thạc sĩ', 4),
        officer('QHDN002', 'Mạc Thị Hồng Vân', 'Nữ', '22/09/1983', 'Chuyên viên chính', 'Thạc sĩ', 4),
        officer('QHDN003', 'Lưu Đức Tài', 'Nam', '03/02/1988', 'Chuyên viên', 'Cử nhân', 3),
        officer('QHDN004', 'Tống Ngọc Hân', 'Nữ', '28/10/1992', 'Chuyên viên', 'Cử nhân', 3),
        officer('QHDN005', 'Quách Minh Nhật', 'Nam', '09/12/1994', 'Chuyên viên', 'Cử nhân', 3),
    ]
    return people


def sample_staff_rows(people, headers):
    rows = []
    for index, person in enumerate(people, start=1):
        values = dict(person, STT=index, Email='%s@example.com' % person['Mã nhân sự'].lower())
        rows.append([values.get(header, '') for header in headers])
    return rows


# Bảng vai A' (chốt 16/12/2026; Thư ký khoa KT016 chốt 17/12/2026): (mã nhân sự, nhãn vai, mã đơn vị)
SAMPLE_ROLES = [
    ('KT001', 'Trưởng đơn vị', 'KHOA-KT'), ('KT002', 'Phó đơn vị', 'KHOA-KT'), ('KT003', 'Phó đơn vị', 'KHOA-KT'),
    ('KT016', 'Thư ký khoa', 'KHOA-KT'),
    ('KT007', 'Trưởng bộ môn', 'BM-KT-QTKD'), ('KT013', 'Phó bộ môn', 'BM-KT-QTKD'),
    ('KT008', 'Trưởng bộ môn', 'BM-KT-KTTC'), ('KT014', 'Phó bộ môn', 'BM-KT-KTTC'),
    ('KT010', 'Trưởng bộ môn', 'BM-KT-LOGISTICS'), ('KT004', 'Phó bộ môn', 'BM-KT-LOGISTICS'),
    ('KT011', 'Trưởng bộ môn', 'BM-KT-KDQT'), ('KT006', 'Trưởng bộ môn', 'BM-KT-QTNH'),
    ('KT009', 'Trưởng bộ môn', 'BM-KT-TMDT'),
    ('BGH001', 'Hiệu trưởng', ''), ('BGH002', 'Phó Hiệu trưởng', ''), ('BGH003', 'Phó Hiệu trưởng', ''),
    ('BGH004', 'Phó Hiệu trưởng', ''),
    ('QHDN001', 'Trưởng đơn vị', 'P-QHDN'), ('QHDN002', 'Phó đơn vị', 'P-QHDN'),
    ('KT002', 'Phó đơn vị', 'P-QHDN'),              # vai thứ hai của KT002, ở đơn vị khác đơn vị công tác chính
]


def sample_role_rows(people):
    names = {person['Mã nhân sự']: person['Họ và tên'] for person in people}
    return [['Vai', code, names[code], role, unit, '', SAMPLE_DECISION % number, SAMPLE_START, '', '', '']
            for number, (code, role, unit) in enumerate(SAMPLE_ROLES, start=1)]


def write_template():
    """Mẫu tải từ nút "Tải file mẫu": 2 dòng ví dụ, sheet "Vai và kiêm nhiệm" chỉ có tiêu đề (nhập nguyên trạng không sinh lỗi)."""
    headers = STAFF_HEADERS + STATUS_HEADERS
    template_rows = [row + ['', ''] for row in staff_rows(True)[:2]]
    save(os.path.join(OUT, 'mau_nhan_su.xlsx'), headers + VTVL_HEADERS, template_rows,
         ('Mã nhân sự', 'Mã đơn vị', 'Khoa', 'Bộ môn', 'Số hiệu công chức', 'CCCD', 'Số tài khoản'),
         extra_sheets=((ROLE_SHEET_TITLE, [ROLE_HEADERS]), guide_sheet(),
                       ('Danh mục VTVL', [['Mã VTVL', 'Nhóm', 'Tên VTVL', 'Bậc hợp lệ']] + vtvl_catalog())),
         title='Nhân sự')


def write_sample29():
    """Tệp minh họa 29 người + 20 vai (không có kiêm nhiệm); bản sao đặt ở documentation/edu_hr/mau để người dùng mở thử."""
    headers = STAFF_HEADERS + STATUS_HEADERS + VTVL_HEADERS
    people = sample_people()
    path = os.path.join(OUT, 'du_lieu_minh_hoa_29.xlsx')
    save(path, headers, sample_staff_rows(people, headers),
         ('Mã nhân sự', 'Mã đơn vị', 'Khoa', 'Bộ môn', 'Số hiệu công chức', 'CCCD', 'Số tài khoản'),
         extra_sheets=((ROLE_SHEET_TITLE, [ROLE_HEADERS] + sample_role_rows(people)), guide_sheet(),
                       ('Danh mục VTVL', [['Mã VTVL', 'Nhóm', 'Tên VTVL', 'Bậc hợp lệ']] + vtvl_catalog())),
         title='Nhân sự')
    if os.path.isdir(os.path.dirname(DOC_COPY)):
        os.makedirs(DOC_COPY, exist_ok=True)
        with open(path, 'rb') as source, open(os.path.join(DOC_COPY, os.path.basename(path)), 'wb') as target:
            target.write(source.read())
        print('Da chep ban sao sang', DOC_COPY)


def main(targets=()):
    """Không tham số: sinh toàn bộ tệp cũ (hành vi trước Đợt 2.21). `template` / `sample29`: chỉ sinh mục đó, không đụng tệp khác."""
    os.makedirs(OUT, exist_ok=True)
    if targets:
        for target in targets:
            {'template': write_template, 'sample29': write_sample29}[target]()
        return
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
    write_template()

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
    import sys
    main(sys.argv[1:])
