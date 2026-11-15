"""Đặt mật khẩu cho các tài khoản cấp từ wizard (chỉ DB thử nghiệm).

Trong hệ thống thật, người dùng tự đặt mật khẩu qua email mời (action_reset_password).
Trên DB thử không có SMTP, dùng script này để đăng nhập nghiệm thu.

  & "...\\python.exe" -I -X utf8 scripts\\set_test_password.py edu_hr_test 0760@test.local [0761@test.local ...]
"""
import os
import sys

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'
DB = sys.argv[1] if len(sys.argv) > 1 else 'edu_hr_test'
LOGINS = sys.argv[2:] or ['0760@test.local', '0761@test.local', '0790@test.local']
PASSWORD = 'Test@2026'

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
    '--logfile', os.path.join(os.environ['TEMP'], 'edu_hr_test', 'set_pw.log'),
])
from odoo.modules.registry import Registry  # noqa: E402

registry = Registry(DB)
with registry.cursor() as cr:
    env = api.Environment(cr, odoo.SUPERUSER_ID, {})
    for login in LOGINS:
        user = env['res.users'].search([('login', '=', login)])
        if not user:
            print('KHONG TIM THAY:', login)
            continue
        user.write({'password': PASSWORD, 'active': True})
        print('Da dat mat khau:', login, '->', PASSWORD)
