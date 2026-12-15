"""Sinh file mẫu `static/xls/mau_ty_le_bac.xlsx` cho wizard "Nhập tỷ lệ bậc và biên chế (Excel)" từ CSV nền (Phụ lục II v9, dự thảo).

CÔNG CỤ PHÁT TRIỂN. Chạy:
  "C:\\Program Files\\Odoo 19.0.20261102\\python\\python.exe" -I -X utf8 dev_addons\\edu_hr\\tools\\generate_quota_template.py
Sheet "Tỷ lệ bậc" theo cách trình bày của Phụ lục II (mỗi dòng một bậc, các cột 2026..2031); sheet "Biên chế" là số MINH HỌA.
"""
import csv
import importlib.util
from pathlib import Path

import openpyxl
from openpyxl.styles import Font

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / 'static' / 'xls' / 'mau_ty_le_bac.xlsx'
YEARS = (2026, 2027, 2028, 2029, 2030, 2031)
GUIDE = [
    'Hướng dẫn nhập tỷ lệ bậc và biên chế (Excel)',
    'Sheet "Tỷ lệ bậc": mỗi dòng là một bậc của một VTVL; các cột 2026..2031 là tỷ lệ % (ghi 15 hoặc 15%). Dấu "-" hoặc ô trống = chưa có viên chức.',
    '2026 là THỰC TRẠNG (tổng mỗi VTVL phải bằng 100%, sai số làm tròn tối đa 0,2). 2027-2031 là tỷ lệ áp dụng: tổng đúng 100%, mỗi tỷ lệ là bội của 5%, và đúng trần khoản 4 Mục I.',
    'Bậc phải thuộc các bậc của VTVL; VTVL quản lý (QL) hoặc VTVL một bậc không có bảng tỷ lệ.',
    'Sheet "Biên chế": Mã VTVL, Năm (2027-2031), Biên chế (số nguyên), Nguồn (tùy chọn). Số trong file mẫu là MINH HỌA, không phải biên chế được duyệt.',
    'Chỉ lưu khi TOÀN BỘ file hợp lệ. Nạp lại cùng phiên bản thì sửa tại chỗ; nạp phiên bản khác thì tỷ lệ đang dùng của cùng VTVL và năm được lưu trữ (không xóa) và có ghi lịch sử.',
]


def load_data_module():
    spec = importlib.util.spec_from_file_location('grade_quota_data', HERE / 'grade_quota_data.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def number(value):
    value = float(value)
    return int(value) if value.is_integer() else value


def main():
    data = load_data_module()
    with open(HERE / 'grade_quota_reference.csv', encoding='utf-8-sig', newline='') as handle:
        rows = list(csv.DictReader(handle))
    rates = {(r['vtvl'], int(r['grade']), int(r['year'])): number(r['rate']) for r in rows}
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = 'Tỷ lệ bậc'
    sheet.append(['Mã VTVL', 'Bậc'] + [str(year) for year in YEARS])
    for code in data.ORDER:
        for grade in sorted({g for (c, g, _y) in rates if c == code}, reverse=True):
            sheet.append([code, grade] + [rates.get((code, grade, year), '-') for year in YEARS])
    heads = workbook.create_sheet('Biên chế')
    heads.append(['Mã VTVL', 'Năm', 'Biên chế', 'Nguồn'])
    for code in data.ORDER:
        for year in YEARS[1:]:
            heads.append([code, year, data.HEADCOUNT[code], ''])
    guide = workbook.create_sheet('Hướng dẫn')
    for line in GUIDE:
        guide.append([line])
    for ws in (sheet, heads, guide):
        for cell in ws[1]:
            cell.font = Font(bold=True)
    guide.column_dimensions['A'].width = 140
    OUT.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(OUT)
    print('Da ghi', OUT, sheet.max_row - 1, 'dong ty le,', heads.max_row - 1, 'dong bien che')


if __name__ == '__main__':
    main()
