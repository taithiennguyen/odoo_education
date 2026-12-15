"""Diễn tập nâng cấp A1b trên BẢN SAO của một DB thử nghiệm: nhân bản DB, chạy `-u edu_hr`, rồi báo cáo ánh xạ.

  & "C:\\Program Files\\Odoo 19.0.20261102\\python\\python.exe" -I -X utf8 scripts\\rehearse_a1b_upgrade.py <DB nguồn edu_hr_test*> <DB bản sao edu_hr_test*>

Cả hai tên phải bắt đầu bằng `edu_hr_test`; DB nguồn không bị đổi; DB bản sao phải CHƯA tồn tại. Không đụng `odoo_education`.
Cấu hình thật đặt list_db=False nên chỉ bật list_db trong tiến trình này (không sửa odoo.conf). Không tắt máy chủ thư của DB
nguồn nên dùng `--max-cron-threads=0` (không chạy tác vụ nền) và không gửi thư.
"""
import os
import subprocess
import sys

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'
PY = r'C:\Program Files\Odoo 19.0.20261102\python\python.exe'
if len(sys.argv) != 3 or not all(name.startswith('edu_hr_test') for name in sys.argv[1:]) or sys.argv[1] == sys.argv[2]:
    raise SystemExit('Cách dùng: rehearse_a1b_upgrade.py <DB nguồn edu_hr_test*> <DB bản sao edu_hr_test*>')
SRC, DST = sys.argv[1:]

sys.path.insert(0, SERVER)
from odoo.tools import config  # noqa: E402

run = os.path.join(os.environ['TEMP'], 'edu_hr_test')
os.makedirs(run, exist_ok=True)
config.parse_config(['-c', os.path.join(SERVER, 'odoo.conf'), '--logfile', os.path.join(run, 'rehearse_a1b.log')])
from odoo.service import db  # noqa: E402

config['list_db'] = True
if DST in db.list_dbs(True):
    raise SystemExit('DB bản sao đã tồn tại: %s (xóa bằng drop_edu_hr_test_db.py rồi chạy lại).' % DST)
db.exp_duplicate_database(SRC, DST)
print('Đã nhân bản %s -> %s' % (SRC, DST))
log = os.path.join(run, 'rehearse_a1b_upgrade.log')
result = subprocess.run(
    [PY, '-X', 'utf8', os.path.join(SERVER, 'odoo-bin'), '-c', os.path.join(SERVER, 'odoo.conf'),
     '--addons-path', r'%s\odoo\addons,D:\ERP_EDUCATION\dev_addons' % SERVER, '-d', DST, '--db-filter', '^%s$' % DST,
     '-u', 'edu_hr', '--stop-after-init', '--http-port=8071', '--gevent-port=8074', '--max-cron-threads=0',
     '--logfile', log], cwd=SERVER, capture_output=True)
print('Mã thoát odoo-bin: %d (log: %s)' % (result.returncode, log))
