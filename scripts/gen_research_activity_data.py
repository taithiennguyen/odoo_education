"""Sinh dev_addons/edu_hr_research/data/research_activity_data.xml từ CSV quy định NCKH (không có dữ liệu cá nhân).

Chạy (thư mục gốc dự án):  python -I scripts/gen_research_activity_data.py
Nguồn: documentation/edu_hr/loai_hoat_dong_nckh_2025_2026.csv (mô tả trong tài liệu 18).
"""
import csv
import sys
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'documentation' / 'edu_hr' / 'loai_hoat_dong_nckh_2025_2026.csv'
DST = ROOT / 'dev_addons' / 'edu_hr_research' / 'data' / 'research_activity_data.xml'

UNIT = {'cong_trinh': 'work', 'tin_chi': 'credit', 'lan': 'time', 'du_an': 'project'}
SPLIT = {'chinh_chung': 'main_shared', 'moi_nguoi': 'each_full', 'nhap_tay': 'manual'}
MEMBER = {'ĐTG': 'DTG', 'TV': 'TV'}
REGIME2_GROUPS = ('Đề tài cấp Nhà nước', 'Đề tài Quỹ Nafosted và tương đương', 'Đề tài cấp Bộ, Sở và tương đương')
REGIME2_PROJECT = ('Đề tài được ký hợp đồng', 'Đề tài được nghiệm thu đạt')
REGIME2_ARTICLES = (
    'Tạp chí Q1 Scimago', 'Tạp chí Q2 Scimago', 'Tạp chí Q3 Scimago', 'Tạp chí Q4 Scimago',
    'Tạp chí SCIE chưa xếp hạng Q', 'Tạp chí Scopus chưa xếp hạng Q',
)


def regime2(row):
    if row['nhom'] == 'Bài báo khoa học':
        return row['ten_loai'] in REGIME2_ARTICLES
    return row['nhom'] in REGIME2_GROUPS and row['ten_loai'] in REGIME2_PROJECT


def field(name, value):
    return '        <field name="%s">%s</field>' % (name, escape(str(value)))


def main():
    rows = list(csv.DictReader(SRC.open(encoding='utf-8-sig', newline='')))
    groups = []
    for row in rows:
        if row['nhom'] not in groups:
            groups.append(row['nhom'])
    out = ['<?xml version="1.0" encoding="utf-8"?>',
           '<!-- Sinh tự động bởi scripts/gen_research_activity_data.py; sửa CSV rồi sinh lại, không sửa tay. -->',
           '<odoo noupdate="1">']
    for index, name in enumerate(groups, 1):
        out += ['    <record id="research_group_%02d" model="edu.hr.research.group">' % index,
                field('name', name), field('sequence', index * 10), '    </record>']
    regime2_count = 0
    for row in rows:
        stt = int(row['stt'])
        split = SPLIT[row['cach_chia']]
        out.append('    <record id="research_activity_%03d" model="edu.hr.research.activity">' % stt)
        out.append('        <field name="group_id" ref="research_group_%02d"/>' % (groups.index(row['nhom']) + 1))
        out.append(field('name', row['ten_loai']))
        if row['gio_chuan']:
            out.append(field('standard_hours', float(row['gio_chuan'])))
        out.append(field('unit', UNIT[row['don_vi_tinh']]))
        out.append(field('split_method', split))
        if split == 'main_shared':
            out += [field('main_ratio', float(row['ty_le_vai_chinh'])), field('main_label', row['nhan_vai_chinh']),
                    field('member_label', MEMBER[row['nhan_thanh_vien']])]
        if regime2(row):
            regime2_count += 1
            out.append('        <field name="counts_for_regime2" eval="True"/>')
        note = 'Cột Excel: %s' % row['cot_excel'] if row['cot_excel'] else ''
        if row['ghi_chu']:
            note = (note + '. ' if note else '') + row['ghi_chu']
        if note:
            out.append(field('note', note))
        out.append('    </record>')
    out.append('</odoo>')
    assert len(groups) == 16 and len(rows) == 103 and regime2_count == 12, (len(groups), len(rows), regime2_count)
    DST.write_text('\n'.join(out) + '\n', encoding='utf-8', newline='\n')
    print('Đã ghi %s: %d nhóm, %d loại, %d loại tính điều kiện CĐLV 2' % (DST, len(groups), len(rows), regime2_count))


if __name__ == '__main__':
    sys.exit(main())
