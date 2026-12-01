"""Kiểm tra báo cáo QWeb render được (không cần trình duyệt).

  & "...\\python.exe" -I -X utf8 scripts\\check_reports.py [edu_hr_test]

Render HTML + PDF qua `_render_qweb_html` / `_render_qweb_pdf` cho:
- Báo cáo danh sách nhân sự (nhiều hồ sơ).
- Sơ yếu lý lịch (một hồ sơ).
Chỉ đọc/ghi trong transaction rồi rollback: không để lại dữ liệu.
"""
import os
import sys

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'
DB = sys.argv[1] if len(sys.argv) > 1 else 'edu_hr_test'

if not DB.startswith('edu_hr_test'):
    raise SystemExit('Chỉ chạy trên DB thử nghiệm (tên bắt đầu bằng edu_hr_test).')

# wkhtmltopdf đi kèm bản cài Odoo (không nằm trong PATH)
thirdparty = os.path.join(os.path.dirname(SERVER), 'thirdparty')
if os.path.isdir(thirdparty):
    os.environ['PATH'] = thirdparty + os.pathsep + os.environ.get('PATH', '')

sys.path.insert(0, SERVER)
import odoo  # noqa: E402
from odoo import api  # noqa: E402
from odoo.tools import config  # noqa: E402

config.parse_config([
    '-c', os.path.join(SERVER, 'odoo.conf'),
    '--addons-path', r'%s\odoo\addons,D:\ERP_EDUCATION\dev_addons' % SERVER,
    '-d', DB,
    '--logfile', os.path.join(os.environ['TEMP'], 'edu_hr_test', 'check_reports.log'),
])
from odoo.modules.registry import Registry  # noqa: E402

ok = True
with Registry(DB).cursor() as cr:
    env = api.Environment(cr, odoo.SUPERUSER_ID, {})
    emps = env['hr.employee'].with_context(active_test=False).search(
        [('staff_code', '!=', False)], limit=3)
    if not emps:
        print('[LOI] Không có hồ sơ nào để in. Nạp dữ liệu mẫu trước.')
        sys.exit(1)

    for xmlid, title, docs in (
            ('edu_hr.action_report_edu_hr_staff_list', 'DANH SÁCH NHÂN SỰ', emps),
            ('edu_hr.action_report_edu_hr_resume', 'SƠ YẾU LÝ LỊCH', emps[:1])):
        report = env.ref(xmlid)
        try:
            html, _ = env['ir.actions.report']._render_qweb_html(
                xmlid, docs.ids)
            text = html.decode('utf-8', 'ignore')
            has_content = title in text
            print('[DAT] %s: HTML %d ký tự, có tiêu đề: %s'
                  % (report.name, len(text), has_content))
            ok = ok and has_content
        except Exception as exc:  # noqa: BLE001
            print('[LOI] %s: %s' % (report.name, exc))
            ok = False
        try:
            pdf, _ = env['ir.actions.report']._render_qweb_pdf(xmlid, docs.ids)
            print('[DAT] %s: PDF %d bytes' % (report.name, len(pdf)))
            ok = ok and len(pdf) > 1000
        except Exception as exc:  # noqa: BLE001
            print('[LOI] %s (PDF): %s' % (report.name, exc))
            ok = False
    cr.rollback()

print('\nKẾT QUẢ:', 'ĐẠT' if ok else 'CÓ LỖI')
sys.exit(0 if ok else 1)
