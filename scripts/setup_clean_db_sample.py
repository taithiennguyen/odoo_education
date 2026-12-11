"""Điền GIÁ TRỊ MẪU (không phải giá trị thật) vào DB THỬ NGHIỆM sạch để kiểm bảng kiểm doc 16 mục 9.5 ở mức kiểm được.

  & "C:\\Program Files\\Odoo 19.0.20261102\\python\\python.exe" -I -X utf8 scripts\\setup_clean_db_sample.py edu_hr_test_clean

Điền: công ty (tên, địa chỉ, MST, điện thoại, email, website, logo mẫu vẽ bằng Pillow, bố cục báo cáo, đầu/chân trang), ngôn ngữ và múi
giờ của quản trị, `web.base.url`, ba khóa Google dạng mẫu (đúng định dạng nhưng KHÔNG có hiệu lực; `edu_hr.google_required` = 0),
tài khoản quản trị đổi tên đăng nhập sang địa chỉ mẫu kèm hồ sơ nhân sự liên kết (cần cho Trang cá nhân và đăng nhập Google).
Tất cả giá trị là mẫu `example.invalid`/`mau`; giá trị thật do chủ dự án cung cấp sau. Không có máy chủ gửi thư nào được tạo (SMTP tắt).
Chỉ chạy trên `edu_hr_test*` (từ chối `edu_hr_test_copy`). Không in mật khẩu; mật khẩu quản trị mẫu lấy từ biến môi trường
`KPI_DEMO_PASSWORD` nếu có (dùng cho tour trình duyệt), nếu không thì ngẫu nhiên và không lưu lại.
"""
import base64
import io
import os
import secrets
import sys

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'
if len(sys.argv) != 2:
    raise SystemExit('Cách dùng: setup_clean_db_sample.py <DB edu_hr_test*>')
DB = sys.argv[1]
if not DB.startswith('edu_hr_test') or DB == 'edu_hr_test_copy':
    raise SystemExit('Từ chối: chỉ chạy trên DB thử nghiệm sạch (edu_hr_test*, không phải edu_hr_test_copy).')

sys.path.insert(0, SERVER)
import odoo  # noqa: E402
from odoo import api  # noqa: E402
from odoo.tools import config  # noqa: E402

os.makedirs(os.path.join(os.environ['TEMP'], 'edu_hr_test'), exist_ok=True)
config.parse_config([
    '-c', os.path.join(SERVER, 'odoo.conf'),
    '--addons-path', r'%s\odoo\addons,D:\ERP_EDUCATION\dev_addons' % SERVER,
    '-d', DB,
    '--logfile', os.path.join(os.environ['TEMP'], 'edu_hr_test', 'setup_clean_db_sample.log'),
])
from odoo.modules.registry import Registry  # noqa: E402

QUIET = dict(tracking_disable=True, mail_notrack=True, mail_create_nolog=True, mail_create_nosubscribe=True,
             no_reset_password=True)


def sample_logo():
    from PIL import Image, ImageDraw, ImageFont
    image = Image.new('RGBA', (480, 160), (255, 255, 255, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((8, 8, 152, 152), radius=24, fill=(69, 29, 63, 255))
    try:
        font = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 64)
        small = ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf', 30)
    except OSError:
        font = small = ImageFont.load_default()
    draw.text((34, 40), 'ĐH', font=font, fill=(255, 79, 0, 255))
    draw.text((172, 36), 'TRƯỜNG ĐẠI HỌC', font=small, fill=(69, 29, 63, 255))
    draw.text((172, 86), 'MẪU (THỬ)', font=small, fill=(26, 26, 26, 255))
    buffer = io.BytesIO()
    image.save(buffer, 'PNG')
    return base64.b64encode(buffer.getvalue())


def main(env):
    company = env.company
    company.write({
        'name': 'Trường Đại học Mẫu (thử nghiệm)', 'street': '1 Võ Văn Ngân, Phường Linh Chiểu', 'city': 'Thành phố Thủ Đức',
        'country_id': env.ref('base.vn').id, 'vat': '0300000000', 'phone': '028 3000 0000', 'email': 'vanthu@truong-mau.example.invalid',
        'website': 'https://truong-mau.example.invalid', 'logo': sample_logo(),
        'external_report_layout_id': env.ref('web.external_layout_standard').id,
        'report_header': 'Trường Đại học Mẫu (thử nghiệm) — dữ liệu giả',
        'report_footer': 'Tài liệu in thử, không có giá trị pháp lý',
    })
    company.partner_id.lang = 'vi_VN'            # PDF in theo ngôn ngữ của đối tác công ty (nhãn Mã số thuế, tên nước)
    vnd = env['res.currency'].with_context(active_test=False).search([('name', '=', 'VND')], limit=1)
    if vnd:
        vnd.active = True
        company.currency_id = vnd
    admin = env.ref('base.user_admin')
    admin.write({'lang': 'vi_VN', 'tz': 'Asia/Ho_Chi_Minh', 'login': 'admin.mau@example.invalid', 'email': 'admin.mau@example.invalid'})
    password = os.environ.get('KPI_DEMO_PASSWORD') or secrets.token_urlsafe(24)
    admin.password = password
    admin.group_ids = [(4, env.ref('edu_hr.group_edu_hr_manager').id)]
    profile = env['hr.employee'].with_context(active_test=False, **QUIET).search([('user_id', '=', admin.id)], limit=1)
    values = {'name': 'Quản trị hệ thống (mẫu)', 'staff_code': 'ADM-001', 'is_staff': True,
              'work_email': 'admin.mau@example.invalid', 'user_id': admin.id}
    if profile:                                  # Odoo tự tạo hồ sơ cho quản trị khi cài `hr`: bổ sung mã nhân sự và email
        profile.write(values)
    else:
        env['hr.employee'].with_context(**QUIET).create(values)
    params = env['ir.config_parameter'].sudo()
    for key, value in (
            ('web.base.url', 'http://localhost:8072'),
            ('edu_hr.google_client_id', '000000000000-mau-khong-that.apps.googleusercontent.com'),
            ('edu_hr.google_client_secret', 'mau-khong-co-hieu-luc'),
            ('edu_hr.google_redirect_uri', 'http://localhost:8072/edu_hr/google/callback'),
            ('edu_hr.google_required', '0')):
        params.set_param(key, value)
    from odoo.addons.edu_hr.google_login import google_config, google_required
    print('Công ty: %s; logo %s byte; bố cục %s; tiền tệ %s' % (
        company.name, len(company.logo or b''), company.external_report_layout_id.key, company.currency_id.name))
    print('Quản trị: lang=%s tz=%s, hồ sơ liên kết: %s' % (admin.lang, admin.tz, env['hr.employee'].search([('user_id', '=', admin.id)]).staff_code))
    print('Google: cấu hình đọc được (đúng định dạng) = %s; bắt buộc = %s' % (bool(google_config(env)), google_required(env)))
    print('Máy chủ gửi thư trong DB: %d (SMTP tắt)' % env['ir.mail_server'].sudo().with_context(active_test=False).search_count([]))


with Registry(DB).cursor() as cr:
    main(api.Environment(cr, odoo.SUPERUSER_ID, {}))
