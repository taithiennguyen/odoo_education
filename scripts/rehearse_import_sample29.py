"""Diễn tập "nhập tệp minh họa 29 người" (doc 25, bước 5) như người dùng làm trên giao diện, trên DB THỬ `edu_hr_test*`.

CHẠY TRONG `odoo-bin shell`, không chạy trực tiếp bằng python (gọi qua `cmd /c` để PowerShell 5.1 không làm hỏng tiếng Việt khi chuyển
tệp vào stdin; lệnh đầy đủ ở doc 25):

  cmd /c "set SAMPLE_FILE=<đường dẫn du_lieu_minh_hoa_29.xlsx>&& set DO_CONFIRM=1&& "<python.exe>" -X utf8 "<server>\\odoo-bin" shell
         -c "<server>\\odoo.conf" --addons-path=<addons> -d <DB> --max-cron-threads=0 --logfile=<tệp log> < scripts\\rehearse_import_sample29.py"

Biến môi trường: SAMPLE_FILE (bắt buộc); DO_CONFIRM=1 để xác nhận lưu và commit, bỏ trống thì chỉ xem trước (không ghi gì).
Chỉ in SỐ ĐẾM. Từ chối chạy nếu tên DB không bắt đầu bằng `edu_hr_test`. Dùng tài khoản quản trị `base.user_admin`.
"""
import base64
import os

db = env.cr.dbname
if not db.startswith('edu_hr_test'):
    raise SystemExit('Từ chối: chỉ chạy trên DB thử nghiệm (tên bắt đầu bằng edu_hr_test), không chạy trên %s.' % db)
path = os.environ['SAMPLE_FILE']
confirm = os.environ.get('DO_CONFIRM') == '1'
Wizard = env['edu.hr.import.wizard'].with_user(env.ref('base.user_admin'))
with open(path, 'rb') as handle:
    data = handle.read()


def new_preview():
    wiz = Wizard.create({'import_type': 'staff', 'file': base64.b64encode(data), 'filename': os.path.basename(path)})
    wiz.action_preview()
    return wiz


def tally(lines):
    result = {}
    for line in lines:
        result[line.action] = result.get(line.action, 0) + 1
    return result


wiz = new_preview()
staff = wiz.line_ids.filtered(lambda line: line.sheet == 'staff')
roles = wiz.line_ids.filtered(lambda line: line.sheet == 'roles')
print('XEM TRƯỚC: hồ sơ', len(staff), tally(staff), '| vai', len(roles), tally(roles))
print('  đếm tổng: tạo mới %s, cập nhật %s, không đổi %s, lỗi %s, xung đột %s' % (
    wiz.count_create, wiz.count_update, wiz.count_nochange, wiz.count_error, wiz.count_conflict))
warned = roles.filtered('message')
print('  dòng vai có cảnh báo: %d (%d loại thông báo)' % (len(warned), len(set(warned.mapped('message')))))
notices = {text for line in staff for text in (line.message or '').splitlines() if text}
print('  thông báo ở sheet hồ sơ: %d loại; có loại không bắt đầu bằng "Sẽ tạo mới": %s' % (
    len(notices), any(not text.startswith('Sẽ tạo mới') for text in notices)))
if confirm:
    wiz.action_confirm()
    env.cr.commit()
    print('XÁC NHẬN: trạng thái %s; kết quả dòng %s' % (wiz.state, sorted(set(wiz.line_ids.mapped('result')))))
    assignments = env['edu.hr.role.assignment'].sudo().search([])
    print('  hồ sơ có mã nhân sự: %d; vai: %d; Bổ nhiệm sinh từ vai: %d; kiêm nhiệm: %d; quyền theo phạm vi: %d' % (
        env['hr.employee'].sudo().search_count([('staff_code', '!=', False)]), len(assignments),
        len(assignments.appointment_id), env['edu.hr.concurrent.post'].sudo().search_count([]),
        env['edu.hr.scope.grant'].sudo().search_count([])))
    again = new_preview()
    print('NHẬP LẠI (xem trước): tạo mới %s, cập nhật %s, không đổi %s, lỗi %s, xung đột %s' % (
        again.count_create, again.count_update, again.count_nochange, again.count_error, again.count_conflict))
env.cr.rollback()
