"""Công cụ nhỏ cho script dựng `odoo_education` sạch (`build_odoo_education.ps1`). Chỉ nhận tên DB `odoo_education` hoặc `edu_hr_test*`.

  python -I -X utf8 scripts\\real_db_tools.py exists <db>              # in YES/NO; không tạo, không xóa gì
  python -I -X utf8 scripts\\real_db_tools.py filestore <db>           # in thư mục filestore của dịch vụ cho DB đó và có tồn tại không
  python -I -X utf8 scripts\\real_db_tools.py remove_autocomplete <db> # gỡ `partner_autocomplete` (không module nào phụ thuộc)
  python -I -X utf8 scripts\\real_db_tools.py set_admin <db>           # đặt mật khẩu quản trị mạnh; mật khẩu đọc từ biến môi trường EDU_ADMIN_PW

Không có lệnh xóa DB nào ở đây (quy tắc: script dựng không bao giờ xóa DB). Mật khẩu không bao giờ được in hay ghi vào log.
"""
import os
import re
import sys

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'
ALLOWED = re.compile(r'^(odoo_education|edu_hr_test[A-Za-z0-9_]*)$')


def strong_enough(password):
    """Trả về chuỗi lý do nếu mật khẩu yếu, chuỗi rỗng nếu đạt (không in mật khẩu)."""
    if len(password) < 12:
        return 'ngắn hơn 12 ký tự'
    classes = sum(bool(re.search(p, password)) for p in (r'[a-z]', r'[A-Z]', r'[0-9]', r'[^A-Za-z0-9]'))
    if classes < 3:
        return 'cần ít nhất 3 trong 4 loại ký tự (thường, hoa, số, ký hiệu)'
    lowered = password.lower()
    if any(bad in lowered for bad in ('admin', 'password', 'matkhau', '123456', 'odoo', 'hcmute')):
        return 'chứa chuỗi dễ đoán'
    return ''


def main(argv):
    if len(argv) != 3 or argv[1] not in ('exists', 'filestore', 'remove_autocomplete', 'set_admin'):
        raise SystemExit(__doc__)
    command, name = argv[1], argv[2]
    if not ALLOWED.match(name):
        raise SystemExit('Từ chối: tên DB phải là odoo_education hoặc bắt đầu bằng edu_hr_test.')
    sys.path.insert(0, SERVER)
    from odoo.tools import config
    config.parse_config(['-c', os.path.join(SERVER, 'odoo.conf'),
                         '--logfile', os.path.join(os.environ['TEMP'], 'real_db_tools.log')])
    if command == 'filestore':
        path = os.path.join(config['data_dir'], 'filestore', name)
        # Dấu hiệu ASCII (EXISTS/MISSING): PowerShell giải mã UTF-8 bằng bảng mã OEM nên chữ có dấu bị hỏng
        print(path, 'EXISTS' if os.path.isdir(path) else 'MISSING')
        return 0
    import odoo
    from odoo import api
    if command == 'exists':
        from odoo.sql_db import db_connect
        with db_connect('postgres').cursor() as cr:
            cr.execute('SELECT 1 FROM pg_database WHERE datname = %s', [name])
            print('YES' if cr.fetchone() else 'NO')
        return 0
    from odoo.modules.registry import Registry
    with Registry(name).cursor() as cr:
        env = api.Environment(cr, odoo.SUPERUSER_ID, {})
        if command == 'remove_autocomplete':
            module = env['ir.module.module'].search([('name', '=', 'partner_autocomplete')])
            print('partner_autocomplete:', module.state or 'không có')
            if module.state == 'installed':
                module.button_immediate_uninstall()
            return 0
        password = os.environ.get('EDU_ADMIN_PW', '')
        problem = strong_enough(password)
        if problem:
            raise SystemExit('Mật khẩu không đạt: %s.' % problem)
        admin = env.ref('base.user_admin')          # tài khoản quản trị (id 2), KHÔNG phải siêu người dùng nội bộ id 1
        admin.with_context(no_reset_password=True, mail_notrack=True, tracking_disable=True).write({
            'password': password, 'tz': 'Asia/Ho_Chi_Minh', 'lang': 'vi_VN'})
        env.flush_all()
        env.cr.commit()
        cr.execute('SELECT password FROM res_users WHERE id = %s', [admin.id])
        if not env['res.users']._crypt_context().verify(password, cr.fetchone()[0]):
            raise SystemExit('Lỗi: mật khẩu không được ghi (kiểm lại bằng băm, không in).')
        print('Đã đặt mật khẩu quản trị (không in), múi giờ Asia/Ho_Chi_Minh, ngôn ngữ vi_VN.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
