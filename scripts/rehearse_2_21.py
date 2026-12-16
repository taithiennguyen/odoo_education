"""Diễn tập nâng cấp đợt 2.21 trên BẢN KHÔI PHỤC của một bản sao lưu `odoo_education` (doc 25, bước 5). Không đụng `odoo_education`.

  python -I -X utf8 scripts\\rehearse_2_21.py restore <DB edu_hr_test*> <thư mục sao lưu> [<thư mục addons dev>]
  python -I -X utf8 scripts\\rehearse_2_21.py sql     <DB edu_hr_test*> <tệp .sql> <tệp kết quả>

`restore`: kiểm bản sao lưu (SHA256 của dump và của từng tệp filestore khớp SHA256SUMS.txt, `pg_restore --list` đọc được, số tệp
filestore khớp backup-info.json), khôi phục dump vào DB MỚI bằng hàm của Odoo (`restore_db`, có neutralize: tắt cron, thay máy chủ
thư), rồi chép filestore vào thư mục mang tên DB thử đó. In số đếm, không in dữ liệu cá nhân.
`sql`: chạy một tệp .sql của dự án bằng `psql` ở chế độ CHỈ ĐỌC trên DB thử, ghi kết quả ra tệp (thông tin đăng nhập PostgreSQL lấy
từ cấu hình Odoo trong tiến trình này, không bao giờ in ra).

Chốt an toàn: tên DB phải bắt đầu bằng `edu_hr_test`; thư mục sao lưu phải nằm trong `D:\\ERP_EDUCATION_BACKUPS\\odoo_education\\` và không
có đuôi `_FAILED`; DB đích và thư mục filestore đích phải CHƯA tồn tại; filestore chỉ chép vào thư mục tên đúng bằng tên DB thử.
Cấu hình thật đặt list_db=False nên chỉ bật list_db TRONG tiến trình này (không sửa odoo.conf).
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'
BACKUPS = os.path.normcase(r'D:\ERP_EDUCATION_BACKUPS\odoo_education')
NAME = re.compile(r'^edu_hr_test[A-Za-z0-9_]*$')


def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def read_sums(folder):
    sums = {}
    with open(os.path.join(folder, 'SHA256SUMS.txt'), encoding='utf-8-sig') as handle:
        for line in handle:
            parts = line.rstrip('\r\n').split(None, 1)
            if len(parts) == 2:
                sums[parts[1].strip().replace('\\', '/')] = parts[0].lower()
    return sums


def check_backup(folder):
    """Trả về (đường dẫn dump, thư mục filestore). Dừng nếu bất kỳ kiểm tra nào không đạt."""
    folder = os.path.abspath(folder)
    if os.path.normcase(os.path.dirname(folder)) != BACKUPS or folder.upper().endswith('_FAILED'):
        raise SystemExit('Từ chối: thư mục sao lưu phải nằm trong %s và không có đuôi _FAILED.' % BACKUPS)
    dump = os.path.join(folder, 'odoo_education.dump')
    store = os.path.join(folder, 'filestore', 'odoo_education')
    for path in (dump, store, os.path.join(folder, 'SHA256SUMS.txt'), os.path.join(folder, 'backup-info.json')):
        if not os.path.exists(path):
            raise SystemExit('Thiếu trong bản sao lưu: %s' % os.path.basename(path))
    sums = read_sums(folder)
    if sha256(dump) != sums.get('odoo_education.dump'):
        raise SystemExit('SHA256 của odoo_education.dump KHÔNG khớp SHA256SUMS.txt. Dừng.')
    print('SHA256 dump: khớp.')
    files = 0
    for root, _dirs, names in os.walk(store):
        for name in names:
            full = os.path.join(root, name)
            rel = 'filestore/odoo_education/' + os.path.relpath(full, store).replace('\\', '/')
            if sha256(full) != sums.get(rel):
                raise SystemExit('SHA256 tệp filestore không khớp (%s). Dừng.' % rel[-12:])
            files += 1
    import json
    with open(os.path.join(folder, 'backup-info.json'), encoding='utf-8-sig') as handle:
        info = json.load(handle)
    if files != info.get('filestore_files'):
        raise SystemExit('Số tệp filestore (%d) khác backup-info.json (%s). Dừng.' % (files, info.get('filestore_files')))
    print('SHA256 %d tệp filestore: khớp; số tệp bằng backup-info.json.' % files)
    return dump, store


def boot(addons=None):
    sys.path.insert(0, SERVER)
    from odoo.tools import config
    run = os.path.join(os.environ['TEMP'], 'edu_hr_test')
    os.makedirs(run, exist_ok=True)
    args = ['-c', os.path.join(SERVER, 'odoo.conf'), '--logfile', os.path.join(run, 'rehearse_2_21.log')]
    if addons:
        args += ['--addons-path', r'%s\odoo\addons,%s' % (SERVER, addons)]
    config.parse_config(args)
    config['list_db'] = True
    return config


def cmd_restore(db_name, folder, addons):
    dump, store = check_backup(folder)
    config = boot(addons)
    from odoo.service import db
    from odoo.tools.misc import exec_pg_environ, find_pg_tool
    listing = subprocess.run([find_pg_tool('pg_restore'), '--list', dump], env=exec_pg_environ(), capture_output=True)
    if listing.returncode != 0:
        raise SystemExit('pg_restore --list không đọc được dump. Dừng.')
    print('pg_restore --list: đọc được %d mục.' % len(listing.stdout.splitlines()))
    if db_name in db.list_dbs(True):
        raise SystemExit('DB đã tồn tại: %s (xóa bằng drop_edu_hr_test_db.py rồi chạy lại).' % db_name)
    target = config.filestore(db_name)
    if os.path.basename(target.rstrip('\\/')) != db_name or os.path.exists(target):
        raise SystemExit('Thư mục filestore đích không hợp lệ hoặc đã tồn tại. Dừng.')
    db.restore_db(db_name, dump, copy=True, neutralize_database=True)
    print('Đã khôi phục dump vào %s (đã neutralize).' % db_name)
    shutil.copytree(store, target)
    copied = sum(len(names) for _root, _dirs, names in os.walk(target))
    print('Đã chép filestore vào thư mục tên %s: %d tệp.' % (db_name, copied))
    from odoo.sql_db import db_connect
    with db_connect(db_name).cursor() as cr:
        cr.execute("SELECT name, state, latest_version FROM ir_module_module WHERE name LIKE 'edu_hr%' ORDER BY name")
        for row in cr.fetchall():
            print('  module %s: %s %s' % row)
        cr.execute('SELECT (SELECT count(*) FROM hr_employee), (SELECT count(*) FROM hr_department), (SELECT count(*) FROM edu_hr_position)')
        print('  hr_employee, hr_department, edu_hr_position = %s, %s, %s' % cr.fetchone())


def cmd_sql(db_name, sql_file, out_file):
    boot()
    from odoo.tools.misc import exec_pg_environ, find_pg_tool
    env = exec_pg_environ()
    env['PGOPTIONS'] = '-c default_transaction_read_only=on'
    env['PGCLIENTENCODING'] = 'UTF8'
    with open(out_file, 'wb') as out:
        result = subprocess.run([find_pg_tool('psql'), '--no-password', '-d', db_name, '-f', sql_file],
                                env=env, stdout=out, stderr=subprocess.STDOUT)
    print('psql mã thoát %d; kết quả ở %s' % (result.returncode, out_file))
    return result.returncode


def main(argv):
    if len(argv) < 2 or argv[1] not in ('restore', 'sql'):
        raise SystemExit(__doc__)
    command, rest = argv[1], argv[2:]
    if not rest or not NAME.match(rest[0]):
        raise SystemExit('Từ chối: tên DB phải bắt đầu bằng edu_hr_test.')
    if command == 'restore' and len(rest) in (2, 3):
        return cmd_restore(rest[0], rest[1], rest[2] if len(rest) == 3 else None)
    if command == 'sql' and len(rest) == 3:
        return cmd_sql(*rest)
    raise SystemExit(__doc__)


if __name__ == '__main__':
    sys.exit(main(sys.argv))
