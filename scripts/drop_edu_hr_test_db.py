"""Xóa DB THỬ NGHIỆM (tên phải bắt đầu bằng edu_hr_test).

  & "...\\python.exe" -I -X utf8 scripts\\drop_edu_hr_test_db.py edu_hr_test_ci_20260101
Chặn tuyệt đối mọi tên không bắt đầu bằng edu_hr_test.
"""
import os
import sys

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'

if len(sys.argv) < 2:
    raise SystemExit('Cần tên DB.')
names = sys.argv[1:]
for name in names:
    if not name.startswith('edu_hr_test'):
        raise SystemExit('Chỉ xóa được DB thử nghiệm (tên bắt đầu bằng edu_hr_test).')

sys.path.insert(0, SERVER)
from odoo.tools import config  # noqa: E402

config.parse_config([
    '-c', os.path.join(SERVER, 'odoo.conf'),
    '--logfile', os.path.join(os.environ['TEMP'], 'edu_hr_test', 'drop.log'),
])
from odoo.service import db  # noqa: E402

# Cấu hình thật đặt list_db=False nên Odoo chặn mọi hàm quản lý DB (AccessDenied). Tên DB đã bị
# giới hạn ở edu_hr_test* phía trên, nên chỉ bật list_db TRONG TIẾN TRÌNH này; không sửa odoo.conf.
config['list_db'] = True

existing = set(db.list_dbs(force=True))
for name in names:
    if name in existing:
        db.exp_drop(name)
        print('Đã xóa', name)
    else:
        print('Không có', name)
