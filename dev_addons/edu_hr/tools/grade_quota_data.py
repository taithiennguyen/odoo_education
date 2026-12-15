"""Tỷ lệ bậc nghề nghiệp (Phụ lục II, dự thảo v9): trích từ PDF, kiểm bằng máy, sinh CSV và XML nền.

CÔNG CỤ PHÁT TRIỂN, không chạy trong Odoo. Cần `pdftotext` trên PATH. Nguồn PDF KHÔNG nằm trong kho mã (--pl2).

  python grade_quota_data.py extract   # đọc PDF -> grade_quota_reference.csv (đã kiểm: bậc đúng VTVL, tổng, bội 5%, trần khoản 4)
  python grade_quota_data.py xml        # sinh ../data/edu_hr_grade_quota.xml từ CSV và bảng biên chế MINH HỌA

Không gõ tay số liệu: mọi số lấy từ PDF; sai lệch với danh mục bậc của VTVL (vtvl_reference.csv) hoặc vi phạm trần thì dừng.
Cột 2026 là THỰC TRẠNG (kind=actual), 2027-2031 là lộ trình tỷ lệ (kind=plan). Dấu "-" = chưa có viên chức: không tạo dòng.
"""
import argparse
import csv
import re
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
CSV_PATH = HERE / 'grade_quota_reference.csv'
VTVL_CSV = HERE / 'vtvl_reference.csv'
XML_PATH = HERE.parent / 'data' / 'edu_hr_grade_quota.xml'
PL2_PDF = r'D:\Khóa luận tốt nghiệp\1. PL2 Ty le bac nghe nghiep VTVL 2026-2031_v9_NTB.pdf'
VERSION = 'Phụ lục II v9 (dự thảo)'
YEARS = (2026, 2027, 2028, 2029, 2030, 2031)
# Thứ tự 25 VTVL có bảng trong PDF (Biểu 1: 8 chuyên môn; Biểu 2: 17 hỗ trợ). Các VTVL "Không áp dụng" không có bảng.
ORDER = ['CM76', 'CM79', 'CM80', 'CM63', 'CM64', 'CM65', 'CM103', 'CM113',
         'HT33', 'HT34', 'HT37', 'HT43', 'HT44', 'HT45', 'HT46', 'HT47', 'HT48', 'HT49', 'HT50', 'HT51', 'HT52',
         'HT54', 'HT56', 'HT61', 'HT62']
# Phụ lục A của yêu cầu v2 (15/12/2026): biên chế MINH HỌA, KHÔNG PHẢI biên chế được duyệt; dùng cùng một số cho 2027-2031.
HEADCOUNT = {'CM76': 350, 'CM79': 12, 'CM80': 10, 'CM63': 6, 'CM64': 3, 'CM65': 10, 'CM103': 10, 'CM113': 5,
             'HT33': 15, 'HT34': 8, 'HT37': 6, 'HT43': 10, 'HT44': 5, 'HT45': 10, 'HT46': 20, 'HT47': 3, 'HT48': 3,
             'HT49': 35, 'HT50': 7, 'HT51': 10, 'HT52': 8, 'HT54': 10, 'HT56': 12, 'HT61': 11, 'HT62': 10}
HEADCOUNT_LABEL = 'MINH HỌA, KHÔNG PHẢI BIÊN CHẾ ĐƯỢC DUYỆT'
ROW = re.compile(r'Bậc\s+(\d)\s+((?:(?:-|\d+(?:,\d)?%)\s+){5}(?:-|\d+(?:,\d)?%))\s*$')

# Trần theo tổ hợp bậc (khoản 4 Mục I): {tổ hợp: {bậc: (tối thiểu, tối đa)}}; chỉ nêu những ràng buộc có trong quy định.
CEILINGS = {
    (3, 4, 5): {5: (None, 30), 4: (None, 40), 3: (30, None)},
    (3, 4): {4: (None, 40), 3: (60, None)},
    (2, 3, 4): {4: (None, 40)},
    (2, 3): {3: (None, 50), 2: (50, None)},
    (1, 2, 3): {3: (None, 50)},
}


def read_vtvl_grades():
    with open(VTVL_CSV, encoding='utf-8-sig', newline='') as handle:
        return {row['code']: sorted(int(g) for g in row['grades'].split(',') if g.strip())
                for row in csv.DictReader(handle) if row['grades'].strip()}


def parse_rows(pdf):
    text = subprocess.run(['pdftotext', '-table', '-enc', 'UTF-8', pdf, '-'], capture_output=True, check=True,
                          encoding='utf-8').stdout
    rows = []
    for line in text.splitlines():
        match = ROW.search(line.strip())
        if match:
            rows.append((int(match.group(1)), match.group(2).split()))
    return rows


def number(token):
    return None if token == '-' else float(token.rstrip('%').replace(',', '.'))


def build(rows, grades):
    """Gán các dòng "Bậc N" lần lượt cho từng VTVL theo ORDER (mỗi VTVL đúng số bậc của nó) và kiểm thứ tự bậc."""
    result, index = [], 0
    for code in ORDER:
        wanted = sorted(grades[code], reverse=True)
        taken = rows[index:index + len(wanted)]
        index += len(wanted)
        levels = [level for level, _values in taken]
        if levels != wanted:
            sys.exit('%s: các bậc đọc được %s không khớp bậc của VTVL %s' % (code, levels, wanted))
        for level, values in taken:
            for year, token in zip(YEARS, values):
                rate = number(token)
                if rate is not None:
                    result.append({'vtvl': code, 'grade': level, 'year': year, 'rate': rate,
                                   'kind': 'actual' if year == 2026 else 'plan', 'version': VERSION})
    if index != len(rows):
        sys.exit('Còn %d dòng bậc chưa gán cho VTVL nào (đọc %d, dùng %d).' % (len(rows) - index, len(rows), index))
    return result


def problems(records, grades):
    """Kiểm: tổng 100% (thực trạng sai số ≤ 0,2), bội 5% và trần khoản 4 cho 2027-2031."""
    issues = []
    by = {}
    for rec in records:
        by.setdefault((rec['vtvl'], rec['year']), {})[rec['grade']] = rec['rate']
    for (code, year), rates in sorted(by.items()):
        total = round(sum(rates.values()), 1)
        if abs(total - 100) > (0.2 if year == 2026 else 0):
            issues.append('%s %s: tổng %s%% khác 100%%' % (code, year, total))
        if year > 2026:
            for level, rate in rates.items():
                if rate % 5:
                    issues.append('%s %s bậc %s: %s%% không là bội của 5%%' % (code, year, level, rate))
            for level, (low, high) in CEILINGS.get(tuple(sorted(grades[code])), {}).items():
                value = rates.get(level, 0)
                if (high is not None and value > high) or (low is not None and value < low):
                    issues.append('%s %s bậc %s: %s%% vượt giới hạn khoản 4 (%s..%s)' % (code, year, level, value, low, high))
    return issues


def extract(args):
    grades = read_vtvl_grades()
    rows = parse_rows(args.pl2)
    records = build(rows, grades)
    issues = problems(records, grades)
    if issues:
        print('\n'.join(issues))
        sys.exit('Dữ liệu trích từ PDF vi phạm quy tắc: xem trên (không ghi CSV).')
    with open(CSV_PATH, 'w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, ['vtvl', 'grade', 'year', 'rate', 'kind', 'version'])
        writer.writeheader()
        writer.writerows(records)
    print('Đã ghi %s: %d dòng, %d VTVL, đã kiểm tổng/bội 5%%/trần khoản 4.' % (CSV_PATH.name, len(records), len(ORDER)))


def xml(_args):
    with open(CSV_PATH, encoding='utf-8-sig', newline='') as handle:
        records = list(csv.DictReader(handle))
    out = ['<?xml version="1.0" encoding="utf-8"?>',
           '<!-- Sinh bởi tools/grade_quota_data.py. KHÔNG sửa tay: sửa CSV/PDF rồi sinh lại. -->',
           '<odoo noupdate="1">']
    for rec in records:
        rate = ('%g' % float(rec['rate']))
        out.append('    <record id="quota_%s_b%s_%s" model="edu.hr.grade.quota">' % (rec['vtvl'].lower(), rec['grade'], rec['year']))
        out.append('        <field name="vtvl_id" ref="vtvl_%s"/>' % rec['vtvl'].lower())
        out.append('        <field name="grade_id" ref="grade_%s"/>' % rec['grade'])
        out.append('        <field name="year">%s</field>' % rec['year'])
        out.append('        <field name="rate">%s</field>' % rate)
        out.append('        <field name="kind">%s</field>' % rec['kind'])
        out.append('        <field name="version">%s</field>' % escape(rec['version']))
        out.append('    </record>')
    for code in ORDER:
        for year in YEARS[1:]:
            out.append('    <record id="headcount_%s_%s" model="edu.hr.vtvl.headcount">' % (code.lower(), year))
            out.append('        <field name="vtvl_id" ref="vtvl_%s"/>' % code.lower())
            out.append('        <field name="year">%s</field>' % year)
            out.append('        <field name="headcount">%s</field>' % HEADCOUNT[code])
            out.append('        <field name="illustrative" eval="True"/>')
            out.append('        <field name="source_label">%s</field>' % escape(HEADCOUNT_LABEL))
            out.append('    </record>')
    out.append('</odoo>')
    XML_PATH.write_text('\n'.join(out) + '\n', encoding='utf-8')
    print('Đã ghi %s: %d tỷ lệ, %d biên chế minh họa.' % (XML_PATH.name, len(records), len(ORDER) * 5))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=['extract', 'xml'])
    parser.add_argument('--pl2', default=PL2_PDF)
    args = parser.parse_args()
    {'extract': extract, 'xml': xml}[args.command](args)


if __name__ == '__main__':
    main()
