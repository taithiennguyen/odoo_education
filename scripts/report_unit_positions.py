"""Báo cáo ánh xạ đơn vị -> chức danh quản lý (A1b) trên DB THỬ NGHIỆM; chỉ ĐỌC, trừ bước nhập Excel tùy chọn.

  & "C:\\Program Files\\Odoo 19.0.20261102\\python\\python.exe" -I -X utf8 scripts\\report_unit_positions.py <DB edu_hr_test*> [tệp.xlsx]

Có tệp .xlsx và DB CHƯA có đơn vị mang mã đơn vị: nhập tệp bằng trình nhập đơn vị chuẩn (như người dùng thao tác, tài khoản
`phutrach@test.local` nếu có, không thì quản trị), rồi báo cáo. DB đã có đơn vị thì chỉ báo cáo.
Chỉ chạy trên `edu_hr_test*`; không đụng `odoo_education`. Không gửi thư (ngữ cảnh tắt theo dõi).
"""
import base64
import collections
import os
import sys

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'
if len(sys.argv) < 2 or not sys.argv[1].startswith('edu_hr_test'):
    raise SystemExit('Cách dùng: report_unit_positions.py <DB edu_hr_test*> [tệp.xlsx]')
DB = sys.argv[1]
XLSX = sys.argv[2] if len(sys.argv) > 2 else None

sys.path.insert(0, SERVER)
import odoo  # noqa: E402
from odoo import api  # noqa: E402
from odoo.tools import config  # noqa: E402

os.makedirs(os.path.join(os.environ['TEMP'], 'edu_hr_test'), exist_ok=True)
config.parse_config([
    '-c', os.path.join(SERVER, 'odoo.conf'),
    '--addons-path', r'%s\odoo\addons,D:\ERP_EDUCATION\dev_addons' % SERVER,
    '-d', DB, '--db-filter', '^%s$' % DB,
    '--logfile', os.path.join(os.environ['TEMP'], 'edu_hr_test', 'report_unit_positions.log'),
])
from odoo.modules.registry import Registry  # noqa: E402

registry = Registry(DB)
with registry.cursor() as cr:
    env = api.Environment(cr, odoo.SUPERUSER_ID, dict(tracking_disable=True, mail_notrack=True,
                                                     mail_create_nolog=True, mail_create_nosubscribe=True))
    Dept = env['hr.department'].with_context(active_test=False)
    if XLSX and not Dept.search_count([('unit_code', '!=', False)]):
        user = env['res.users'].search([('login', '=', 'phutrach@test.local')], limit=1) or env.user
        with open(XLSX, 'rb') as handle:
            data = base64.b64encode(handle.read())
        wiz = env['edu.hr.import.wizard'].with_user(user).create(
            {'import_type': 'unit', 'file': data, 'filename': os.path.basename(XLSX)})
        wiz.action_preview()
        wiz.action_confirm()
        print('Đã nhập %d dòng từ %s (kết quả: %s)' % (
            len(wiz.line_ids), os.path.basename(XLSX), dict(collections.Counter(wiz.line_ids.mapped('result')))))
    units = Dept.search([('unit_code', '!=', False)], order='unit_type_id, unit_code')
    print('Tổng đơn vị có mã: %d' % len(units))
    table = collections.OrderedDict()
    unmapped = []
    for unit in units:
        head, deputy = unit._edu_manager_positions()
        key = (unit.unit_type_id.name or '(chưa có loại)', head.vtvl_id.code or '-', deputy.vtvl_id.code or '-',
               'ngoại lệ mức đơn vị' if unit.head_position_id or unit.deputy_position_id else 'theo loại')
        table.setdefault(key, []).append(unit)
        if not head or not deputy:
            unmapped.append(unit)
    print('\n%-14s %-8s %-8s %-22s %s' % ('Loại đơn vị', 'Trưởng', 'Phó', 'Nguồn', 'Số đơn vị'))
    for (type_name, head, deputy, source), members in table.items():
        print('%-14s %-8s %-8s %-22s %d' % (type_name, head, deputy, source, len(members)))
        if source != 'theo loại':
            for unit in members:
                print('      - %s (%s)' % (unit.name, unit.unit_code))
    print('\nĐơn vị KHÔNG có ánh xạ đầy đủ: %d' % len(unmapped))
    for unit in unmapped:
        print('  - %s | %s | loại: %s' % (unit.unit_code, unit.name, unit.unit_type_id.name or '(chưa có loại)'))
    no_code = Dept.search([('unit_code', '=', False)], order='unit_type_id, name')
    print('\nĐơn vị CHƯA có mã đơn vị: %d' % len(no_code))
    for unit in no_code:
        head, deputy = unit._edu_manager_positions()
        print('  - %s | loại: %s | Trưởng %s | Phó %s' % (unit.name, unit.unit_type_id.name or '(chưa có loại)',
                                                        head.vtvl_id.code or '-', deputy.vtvl_id.code or '-'))
    cr.rollback()    # báo cáo chỉ đọc; bước nhập (nếu có) chỉ để xem, không giữ lại
