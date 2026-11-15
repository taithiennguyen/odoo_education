"""Chuẩn bị dữ liệu nghiệm thu Đợt 2 trên DB THỬ NGHIỆM.

- Nhập danh mục đơn vị + 10 hồ sơ nghiệm thu (nếu chưa có).
- Cấp tài khoản cho các hồ sơ chưa có tài khoản (đúng logic wizard).
- Đặt mật khẩu thử Test@2026 cho các tài khoản vừa cấp (thay email mời, vì DB thử không có SMTP).

  & "...\\python.exe" -I -X utf8 scripts\\seed_dot2_demo.py [edu_hr_test]
Idempotent: chạy lại nhiều lần không tạo trùng.
"""
import base64
import os
import sys

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'
DB = sys.argv[1] if len(sys.argv) > 1 else 'edu_hr_test'
PASSWORD = 'Test@2026'
DEMO_CODES = ['0760', '0761', '0780', '0785', '0788', '0790', '0797', '0799', '0808', '0809']
XLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   'dev_addons', 'edu_hr', 'static', 'xls')

if not DB.startswith('edu_hr_test'):
    raise SystemExit('Chỉ chạy trên DB thử nghiệm (tên bắt đầu bằng edu_hr_test).')

sys.path.insert(0, SERVER)
import odoo  # noqa: E402
from odoo import api  # noqa: E402
from odoo.tools import config  # noqa: E402

config.parse_config([
    '-c', os.path.join(SERVER, 'odoo.conf'),
    '--addons-path', r'%s\odoo\addons,D:\ERP_EDUCATION\dev_addons' % SERVER,
    '-d', DB,
    '--logfile', os.path.join(os.environ['TEMP'], 'edu_hr_test', 'seed_demo.log'),
])
from odoo.modules.registry import Registry  # noqa: E402

registry = Registry(DB)


def run_import(env, kind, filename):
    with open(os.path.join(XLS, filename), 'rb') as handle:
        data = base64.b64encode(handle.read())
    wiz = env['edu.hr.import.wizard'].create({
        'import_type': kind, 'file': data, 'filename': filename})
    wiz.action_preview()
    wiz.action_confirm()
    return wiz


with registry.cursor() as cr:
    env = api.Environment(cr, odoo.SUPERUSER_ID, {})
    env = env(context=dict(env.context, tracking_disable=True, mail_create_nolog=True))

    if not env['hr.department'].search_count([('unit_code', '=', 'K_KT')]):
        wiz = run_import(env, 'unit', 'du_lieu_don_vi_mau.xlsx')
        print('Nhập đơn vị:', len(wiz.line_ids), 'dòng')
    else:
        print('Đơn vị đã có, bỏ qua.')

    have = env['hr.employee'].with_context(active_test=False).search(
        [('staff_code', 'in', DEMO_CODES)]).mapped('staff_code')
    if len(set(have)) < len(DEMO_CODES):
        wiz = run_import(env, 'staff', 'nghiem_thu_10_lan2.xlsx')
        print('Nhập 10 hồ sơ:', len(wiz.line_ids), 'dòng')
    else:
        print('10 hồ sơ đã có, bỏ qua.')

    emps = env['hr.employee'].with_context(active_test=False).search(
        [('staff_code', 'in', DEMO_CODES)])
    pending = emps.filtered(lambda e: not e.user_id and e.work_status in ('active', 'on_leave'))
    # Đổi email mẫu (@hcmute.edu.vn) sang @test.local để không bao giờ gửi ra ngoài
    for emp in pending:
        email = (emp.work_email or '').strip().lower()
        if email.endswith('@hcmute.edu.vn'):
            emp.sudo().with_context(edu_hr_skip_audit=True).write(
                {'work_email': email.split('@')[0] + '@test.local'})
    if pending:
        wiz = env['edu.hr.grant.user.wizard'].create({
            'employee_ids': [(6, 0, pending.ids)]})
        wiz.action_prepare()
        wiz.action_grant()
        for line in wiz.line_ids:
            print('Cấp:', line.key if 'key' in line._fields else line.employee_id.name,
                  '->', line.result)
    else:
        print('Tất cả hồ sơ đã có tài khoản, bỏ qua cấp.')

    # Đặt mật khẩu thử cho tài khoản của các hồ sơ demo
    for emp in emps.filtered('user_id'):
        emp.user_id.sudo().write({'password': PASSWORD, 'active': True})
        print('Đặt mật khẩu:', emp.user_id.login, '| mã nhân sự:', emp.staff_code,
              '|', 'Cả hai' if emp.is_lecturer and emp.is_staff else
              ('Giảng viên' if emp.is_lecturer else 'Chuyên viên'))
    print('\nXong. Mật khẩu thử:', PASSWORD)
