"""Tạo tài khoản thử trong DB THỬ NGHIỆM edu_hr_test (không dùng cho DB thật).

Chạy bằng Python của Odoo:
  & "C:\\Program Files\\Odoo 19.0.20261102\\python\\python.exe" scripts\\setup_edu_hr_test_users.py

Tài khoản (mật khẩu chỉ dùng thử): xem TEST_USERS bên dưới. Chạy lại nhiều lần an toàn.
"""
import os
import sys

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'
DB = sys.argv[1] if len(sys.argv) > 1 else 'edu_hr_test'
# Thư mục dev_addons: tham số thứ hai, mặc định là dev_addons cạnh thư mục scripts chứa file này
# (chạy từ git worktree thì dùng mã của worktree).
DEV_ADDONS = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] else os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'dev_addons'))
PASSWORD = 'Test@2026'
TEST_USERS = [
    # (đăng nhập, tên, danh sách nhóm)
    ('phutrach@test.local', 'Phụ trách nhân sự (thử)', ['edu_hr.group_edu_hr_manager']),
    ('giangvien@test.local', 'Giảng viên (thử)', ['edu_hr.group_edu_hr_lecturer']),
    ('chuyenvien@test.local', 'Chuyên viên (thử)', ['edu_hr.group_edu_hr_staff']),
]

sys.path.insert(0, SERVER)
import odoo  # noqa: E402
from odoo import api  # noqa: E402
from odoo.tools import config  # noqa: E402

if not DB.startswith('edu_hr_test'):
    raise SystemExit('Chỉ được chạy trên DB thử nghiệm.')

config.parse_config([
    '-c', os.path.join(SERVER, 'odoo.conf'),
    '--addons-path', r'%s\odoo\addons,%s' % (SERVER, DEV_ADDONS),
    '-d', DB,
    '--logfile', os.path.join(os.environ['TEMP'], 'edu_hr_test', 'setup_users.log'),
])
from odoo.modules.registry import Registry  # noqa: E402

registry = Registry(DB)
with registry.cursor() as cr:
    env = api.Environment(cr, odoo.SUPERUSER_ID, {})
    env = env(context=dict(env.context, no_reset_password=True, tracking_disable=True,
                           mail_create_nosubscribe=True))
    lang = 'vi_VN' if env['res.lang'].search([('code', '=', 'vi_VN')]) else 'en_US'
    admin = env.ref('base.user_admin')
    admin.write({'lang': lang})
    for login, name, groups in TEST_USERS:
        group_ids = [env.ref(g).id for g in groups]
        user = env['res.users'].with_context(active_test=False).search([('login', '=', login)])
        vals = {
            'name': name, 'login': login, 'email': login, 'lang': lang,
            'group_ids': [(6, 0, group_ids)],
            'password': PASSWORD, 'active': True,
        }
        if user:
            user.write(vals)
            print('Cap nhat', login)
        else:
            env['res.users'].create(vals)
            print('Tao moi', login)
print('Xong. Mat khau thu:', PASSWORD, '| admin: admin/admin (DB thu nghiem)')
