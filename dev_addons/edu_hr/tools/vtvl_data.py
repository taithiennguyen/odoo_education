"""Dữ liệu tham chiếu Vị trí việc làm (VTVL): dựng CSV, đối chiếu PDF, sinh XML nền.

CÔNG CỤ PHÁT TRIỂN, không chạy trong Odoo và không nằm trong luồng cài đặt. Cần `pdftotext` (xpdf) trên PATH.
Nguồn (Phụ lục I dự thảo và file Link các bản mô tả công việc) KHÔNG nằm trong kho mã; truyền đường dẫn bằng
--pl1 và --link (mặc định là nơi lưu trên máy tác giả).

  python vtvl_data.py extract            # đọc PDF, ghi vtvl_reference.csv
  python vtvl_data.py check              # đối chiếu CSV với CẢ HAI PDF từng dòng; thoát mã 1 nếu có lệch
  python vtvl_data.py xml                # sinh ../data/edu_hr_vtvl.xml từ CSV

Quy ước cột CSV (UTF-8 có BOM để mở bằng Excel):
  code, group (QL/CM/HT), name (cột "Tên VTVL" của Phụ lục I), title (cột "Chức danh tại Trường" của file Link),
  grades (các bậc, cách nhau dấu phẩy; trống nếu không có bậc riêng), grade_mode (own | none | inherit),
  description_url (cột "Link bản mô tả công việc KHUNG"), special_rule (quy tắc đặc biệt, chữ).
"""
import argparse
import csv
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

HERE = Path(__file__).resolve().parent
CSV_PATH = HERE / 'vtvl_reference.csv'
XML_PATH = HERE.parent / 'data' / 'edu_hr_vtvl.xml'
PL1_PDF = r'D:\Khóa luận tốt nghiệp\1. PL1 - danh muc VTVL - bac nghe nghiep.pdf'
LINK_PDF = r'D:\Khóa luận tốt nghiệp\Link cac Ban mo ta cong viec VTVL.pdf'
FIELDS = ['code', 'group', 'name', 'title', 'grades', 'grade_mode', 'description_url', 'special_rule']

# Tên "Tên VTVL" của 22 vị trí quản lý (Phụ lục I, mục I). Chín dòng QL31..QL39 dùng chung một câu, chín dòng QL41..QL49 dùng chung một câu.
HEAD_SENTENCE = ('Trưởng ban, Trưởng phòng, Trưởng khoa, Trưởng trung tâm, Trưởng chi nhánh, Trưởng phân hiệu, '
                 'Trưởng khu vực và tương đương của ĐVSNCL')
DEPUTY_SENTENCE = ('Phó trưởng ban, Phó trưởng phòng, Phó trưởng khoa, Phó trưởng trung tâm, Phó trưởng chi nhánh, '
                   'Phó trưởng phân hiệu, Phó trưởng khu vực và tương đương của ĐVSNCL')
QL_NAMES = {'QL10': 'Người đứng đầu và tương đương của đơn vị sự nghiệp công lập (ĐVSNCL)',
            'QL20': 'Cấp phó người đứng đầu và tương đương của ĐVSNCL',
            'QL50': 'Trưởng bộ môn và tương đương thuộc khoa, phòng, ban, trung tâm, chi nhánh, phân hiệu, khu vực '
                    'và tương đương của ĐVSNCL',
            'QL60': 'Phó trưởng bộ môn và tương đương thuộc khoa, phòng, ban, trung tâm, chi nhánh, phân hiệu, khu vực '
                    'và tương đương của ĐVSNCL'}
for _n in range(31, 40):
    QL_NAMES['QL%d' % _n] = HEAD_SENTENCE
for _n in range(41, 50):
    QL_NAMES['QL%d' % _n] = DEPUTY_SENTENCE

CM76_NAME = ('Giảng viên đại học (gồm: Giảng viên, Giảng viên chính, Giảng viên cao cấp, Giáo sư, Phó Giáo sư)')
SPECIAL = {
    'CM76': ('Giảng viên: bậc 3; Giảng viên chính: bậc 4; Giảng viên cao cấp (bao gồm Giáo sư, Phó giáo sư): bậc 5 '
             '(Phụ lục I, mục II).'),
    'HT55': ('Tiếp tục giữ bậc của vị trí chuyên môn, nghiệp vụ hoặc vị trí hỗ trợ đang giữ (Phụ lục I, chú thích *).'),
    'HT62': ('Căn cứ Điều 31 Luật Giáo dục Đại học số 125/2025/QH15 ngày 10/12/2025 (Phụ lục I, chú thích **).'),
}
# Chức danh quản lý (QL) <-> chức vụ nền của edu_hr (xml_id trong data/edu_hr_data.xml). Kiểm theo tên ở test.
QL_POSITIONS = {
    'QL10': 'position_hieu_truong', 'QL20': 'position_pho_hieu_truong', 'QL31': 'position_truong_khoa',
    'QL32': 'position_vien_truong', 'QL33': 'position_truong_phong', 'QL34': 'position_truong_ban',
    'QL35': 'position_truong_tram_y_te', 'QL36': 'position_giam_doc_trung_tam', 'QL37': 'position_giam_doc_phan_hieu',
    'QL38': 'position_chanh_van_phong_dang_uy', 'QL39': 'position_tong_bien_tap', 'QL41': 'position_pho_khoa',
    'QL42': 'position_vien_pho', 'QL43': 'position_pho_phong', 'QL44': 'position_pho_truong_ban',
    'QL45': 'position_pho_truong_tram_y_te', 'QL46': 'position_pho_giam_doc_trung_tam',
    'QL47': 'position_pho_giam_doc_phan_hieu', 'QL48': 'position_pho_chanh_van_phong_dang_uy',
    'QL49': 'position_pho_tong_bien_tap', 'QL50': 'position_truong_bo_mon', 'QL60': 'position_pho_bo_mon',
}


def norm(text):
    """NFC, gộp khoảng trắng."""
    return unicodedata.normalize('NFC', re.sub(r'\s+', ' ', text or '')).strip()


def squash(text):
    """Bỏ mọi khoảng trắng, thường hóa: so sánh không phụ thuộc cách ngắt dòng của PDF."""
    return re.sub(r'\s+', '', norm(text)).casefold()


def pdf_text(path):
    out = subprocess.run(['pdftotext', '-table', '-enc', 'UTF-8', str(path), '-'], capture_output=True, check=True)
    return out.stdout.decode('utf-8')


def grades_of(text):
    return sorted({int(n) for n in re.findall(r'Bậc\s*(\d)', text)})


# ------------------------------------------------------------------------------------------------
# Đọc file Link: mỗi VTVL một dòng (STT, mã, chức danh, bậc, link)
# ------------------------------------------------------------------------------------------------
def parse_link(text):
    rows = {}
    for line in text.split('\n'):
        match = re.match(r'^\s*(\d+)\s+((?:QL|CM|HT)\d+)\s+(.*)$', line)
        if not match:
            continue
        code, rest = match.group(2), match.group(3)
        cut = re.search(r'Không\s+áp\s+dụng|Bậc\s*\d', rest)
        url = re.search(r'https://\S+', rest)
        if not cut or not url:
            raise ValueError('Dòng Link không đọc được: %r' % line)
        rows[code] = {'title': norm(rest[:cut.start()]), 'grades': grades_of(rest[cut.start():url.start()]),
                      'none_applies': bool(re.match(r'Không', rest[cut.start():])), 'url': url.group(0)}
    return rows


# ------------------------------------------------------------------------------------------------
# Đọc Phụ lục I: mục I (QL) bị ngắt dòng nhiều cột, mục II/III (CM, HT) mỗi VTVL một dòng
# ------------------------------------------------------------------------------------------------
def parse_pl1(text):
    lines = text.split('\n')
    mark = {}
    for index, line in enumerate(lines):
        if re.match(r'^\s*II\.\s+V', line):
            mark['II'] = index
        elif re.match(r'^\s*III\.\s+V', line):
            mark['III'] = index
    ql_lines = lines[:mark['II']]
    # --- QL: cột "Tên VTVL" và cột "Chức danh" nối theo thứ tự dòng (các dòng không chồng nhau giữa hai VTVL).
    codes, name_parts, title_parts = [], [], []
    started = False
    for line in ql_lines:
        stripped = line.strip()
        if not stripped:
            continue
        match = re.match(r'^(\d+)\.\s+(QL\d+)\s+(.*)$', stripped)
        if match:
            started = True
            codes.append(match.group(2))
            segments = re.split(r'\s{2,}', match.group(3))
        elif started and re.match(r'^(Trưởng|Phó|Cấp|Người|ĐVSNCL|nghiệp|trung|nhánh|và|vực|viên|khoa|tập)', stripped) \
                or started and len(line) - len(line.lstrip()) >= 8:
            segments = re.split(r'\s{2,}', stripped)
        else:
            continue
        if started:
            name_parts.append(segments[0])
            if len(segments) > 1:
                title_parts.append(segments[-1])
    # --- CM/HT
    others = {}
    current = None
    for line in lines[mark['II']:]:
        match = re.match(r'^\s*(\d+)\.\s+((?:CM|HT)\d+)\s+(.*)$', line)
        if match:
            current = match.group(2)
            segments = re.split(r'\s{2,}', match.group(3).strip())
            # Tên có thể chứa hai dấu cách (ví dụ "Phụ  trách  kế  toán"): lấy đến cột bậc/chú thích đầu tiên.
            cut = next((i for i, seg in enumerate(segments) if re.match(r'^(Bậc|\*+$)', seg)), len(segments))
            others[current] = {'name': ' '.join(segments[:cut]), 'grades': grades_of(' '.join(segments[cut:])),
                               'extra': ' '.join(segments[cut:]), 'tail': []}
        elif current and line.strip() and not re.match(r'^\s*(STT|Mã|VTVL|nghiệp|\(|III\.|II\.)', line):
            others[current]['tail'].append(line.strip())
    return {'ql_codes': codes, 'ql_names': ''.join(name_parts), 'ql_titles': ''.join(title_parts), 'others': others,
            'full': text}


# ------------------------------------------------------------------------------------------------
# extract: dựng CSV
# ------------------------------------------------------------------------------------------------
def build_rows(link, pl1):
    rows = []
    for code in link:                       # thứ tự của file Link = thứ tự của Phụ lục I
        group = code[:2]
        info = link[code]
        if group == 'QL':
            name, mode, grades = QL_NAMES[code], 'none', []
        else:
            name = norm(pl1['others'][code]['name'])
            if code == 'CM76':
                name = CM76_NAME
            grades = info['grades']
            mode = 'inherit' if info['none_applies'] else 'own'
            if code == 'HT55':
                name = norm(name)
        rows.append({'code': code, 'group': group, 'name': name, 'title': info['title'],
                     'grades': ','.join(map(str, grades)), 'grade_mode': mode, 'description_url': info['url'],
                     'special_rule': SPECIAL.get(code, '')})
    return rows


def write_csv(rows):
    with open(CSV_PATH, 'w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def read_csv():
    with open(CSV_PATH, encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


# ------------------------------------------------------------------------------------------------
# check: đối chiếu từng dòng với Phụ lục I và file Link
# ------------------------------------------------------------------------------------------------
def check(link, pl1):
    rows = read_csv()
    problems, report = [], []
    codes = [row['code'] for row in rows]
    if len(rows) != 56 or len(set(codes)) != 56:
        problems.append('Số dòng CSV %d / mã khác nhau %d (phải là 56)' % (len(rows), len(set(codes))))
    counts = {g: sum(1 for r in rows if r['group'] == g) for g in ('QL', 'CM', 'HT')}
    if counts != {'QL': 22, 'CM': 8, 'HT': 26}:
        problems.append('Số VTVL theo nhóm %s (phải là QL 22, CM 8, HT 26)' % counts)
    if set(codes) != set(link):
        problems.append('Mã CSV và file Link khác nhau: %s' % sorted(set(codes) ^ set(link)))
    pl1_codes = pl1['ql_codes'] + list(pl1['others'])
    if sorted(pl1_codes) != sorted(codes):
        problems.append('Mã CSV và Phụ lục I khác nhau: %s' % sorted(set(pl1_codes) ^ set(codes)))
    if [c for c in codes if c.startswith('QL')] != pl1['ql_codes']:
        problems.append('Thứ tự mã QL trong CSV khác Phụ lục I')

    ql_rows = [r for r in rows if r['group'] == 'QL']
    if squash(''.join(r['name'] for r in ql_rows)) != squash(pl1['ql_names']):
        problems.append('Cột "Tên VTVL" của 22 QL khác Phụ lục I (so nối theo thứ tự dòng)')
    if squash(''.join(r['title'] for r in ql_rows)) != squash(pl1['ql_titles']):
        problems.append('Cột "Chức danh tại Trường" của 22 QL khác Phụ lục I (so nối theo thứ tự dòng)')

    for row in rows:
        code, mark = row['code'], []
        info = link.get(code)
        csv_grades = [int(n) for n in row['grades'].split(',') if n]
        if info:
            if row['title'] != info['title']:
                mark.append('chức danh khác Link (%r / %r)' % (row['title'], info['title']))
            if row['description_url'] != info['url']:
                mark.append('URL khác Link')
            if row['description_url'] != 'https://link.hcmute.edu.vn/vtvl-%s' % code.lower():
                mark.append('URL không theo mẫu vtvl-<mã>')
            if csv_grades != info['grades']:
                mark.append('bậc khác Link %s' % info['grades'])
            if info['none_applies'] != (row['grade_mode'] in ('none', 'inherit')):
                mark.append('"Không áp dụng" của Link không khớp grade_mode')
        if row['group'] != 'QL':
            other = pl1['others'].get(code)
            if other is None:
                mark.append('không có trong Phụ lục I')
            else:
                if code == 'CM76':
                    if squash(row['name']) not in squash(other['name'] + ' ' + ' '.join(other['tail'])):
                        mark.append('tên CM76 khác Phụ lục I')
                    sub = squash(' '.join(other['tail']))
                    for needle in ('GiảngviênBậc3', 'GiảngviênchínhBậc4', 'Giảngviêncaocấp(baogồmGiáosư,Phógiáosư)Bậc5'):
                        if squash(needle) not in sub:
                            mark.append('thiếu dòng bậc "%s" trong Phụ lục I' % needle)
                    pl1_grades = grades_of(' '.join(other['tail']))
                else:
                    if squash(row['name']) != squash(other['name']):
                        mark.append('tên khác Phụ lục I (%r)' % other['name'])
                    if info and squash(row['name']) != squash(info['title']):
                        mark.append('tên khác chức danh của file Link (%r)' % info['title'])
                    pl1_grades = other['grades']
                if code == 'HT55':
                    if '*' not in other['extra'] or pl1_grades:
                        mark.append('HT55 phải có chú thích * và không có bậc trong Phụ lục I')
                elif csv_grades != pl1_grades:
                    mark.append('bậc khác Phụ lục I %s' % pl1_grades)
                if code == 'HT62' and '**' not in other['extra']:
                    mark.append('HT62 phải có chú thích ** trong Phụ lục I')
        if row['group'] == 'QL' and row['grade_mode'] != 'none':
            mark.append('QL phải không có bậc riêng')
        if row['special_rule']:
            key = {'CM76': 'GiảngviênBậc3', 'HT55': 'giữbậccủavịtrí', 'HT62': 'Điều31LuậtGiáodụcĐạihọc'}.get(code)
            if key and squash(key) not in squash(pl1['full']):
                mark.append('quy tắc đặc biệt không thấy trong Phụ lục I')
        report.append((code, row['title'], 'OK' if not mark else '; '.join(mark)))
        problems.extend('%s: %s' % (code, m) for m in mark)
    return report, problems


# ------------------------------------------------------------------------------------------------
# xml: sinh dữ liệu nền (noupdate) từ CSV
# ------------------------------------------------------------------------------------------------
def build_xml(rows):
    out = ['<?xml version="1.0" encoding="utf-8"?>',
           '<!-- SINH TỰ ĐỘNG bởi tools/vtvl_data.py từ tools/vtvl_reference.csv (đối chiếu Phụ lục I dự thảo và file Link).',
           '     KHÔNG sửa tay: sửa CSV rồi chạy lại `vtvl_data.py xml`. Dữ liệu nền noupdate: cài mới/nâng cấp chỉ tạo',
           '     bản ghi còn thiếu; muốn đổi bản ghi đã có thì sửa trên giao diện hoặc viết migration. -->',
           '<odoo noupdate="1">']
    for level in range(1, 6):
        out += ['    <record id="grade_%d" model="edu.hr.grade">' % level,
                '        <field name="name">Bậc %d</field>' % level,
                '        <field name="level">%d</field>' % level,
                '        <field name="sequence">%d</field>' % (level * 10),
                '    </record>']
    for index, row in enumerate(rows, 1):
        out.append('    <record id="vtvl_%s" model="edu.hr.vtvl">' % row['code'].lower())
        out.append('        <field name="code">%s</field>' % row['code'])
        out.append('        <field name="vtvl_group">%s</field>' % row['group'])
        out.append('        <field name="name">%s</field>' % escape(row['name']))
        out.append('        <field name="title">%s</field>' % escape(row['title']))
        out.append('        <field name="grade_mode">%s</field>' % row['grade_mode'])
        if row['grades']:
            refs = ', '.join("ref('grade_%s')" % n for n in row['grades'].split(','))
            out.append('        <field name="grade_ids" eval="[(6, 0, [%s])]"/>' % refs)
        out.append('        <field name="description_url">%s</field>' % escape(row['description_url']))
        if row['special_rule']:
            out.append('        <field name="special_rule">%s</field>' % escape(row['special_rule']))
        out.append('        <field name="sequence">%d</field>' % (index * 10))
        if row['code'] in QL_POSITIONS:
            out.append('        <field name="position_ids" eval="[(4, ref(%s))]"/>' % quoteattr(QL_POSITIONS[row['code']]))
        out.append('    </record>')
    out.append('</odoo>')
    return '\n'.join(out) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=['extract', 'check', 'xml'])
    parser.add_argument('--pl1', default=PL1_PDF)
    parser.add_argument('--link', default=LINK_PDF)
    args = parser.parse_args(argv)
    if args.command == 'xml':
        XML_PATH.write_text(build_xml(read_csv()), encoding='utf-8', newline='\n')
        print('Đã ghi %s' % XML_PATH)
        return 0
    link, pl1 = parse_link(pdf_text(args.link)), parse_pl1(pdf_text(args.pl1))
    if args.command == 'extract':
        write_csv(build_rows(link, pl1))
        print('Đã ghi %s (%d dòng)' % (CSV_PATH, len(read_csv())))
        return 0
    report, problems = check(link, pl1)
    for code, title, status in report:
        print('%-6s %-48s %s' % (code, title[:48], status))
    print('\nTổng: %d dòng đối chiếu, %d lệch.' % (len(report), len(problems)))
    for problem in problems:
        print('LỆCH:', problem)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
