# Đo nhập Excel nhân sự lớn (H3) trên DB thử edu_hr_test_perf qua odoo shell. KHÔNG commit: thoát shell = hoàn lại.
import base64, io, os, time, unicodedata
import openpyxl
assert env.cr.dbname.startswith('edu_hr_test'), 'Chỉ chạy trên DB thử nghiệm'
ROWS = int(os.environ.get('IMPORT_ROWS', '5000'))
import odoo.addons.edu_hr.wizard.import_utils as _U
_U.MAX_STAFF_ROWS = int(os.environ.get('IMPORT_CAP', _U.MAX_STAFF_ROWS))   # nâng giới hạn để đo thử cỡ lớn hơn
FORM = os.environ.get('IMPORT_FORM', 'NFC')
depts = env['hr.department'].search([('name', 'like', 'Bộ môn Khoa%')], order='id')
faculties = env['hr.department'].search([('name', 'like', 'Khoa%'), ('parent_id', '=', False)], order='id')
for i, d in enumerate(faculties + depts):
    d.unit_code = 'U%03d' % d.id
subjects = [d for d in depts if d.parent_id]
wb = openpyxl.Workbook(); ws = wb.active
ws.append(['Mã nhân sự', 'Họ và tên', 'Email', 'Mã đơn vị', 'Khoa', 'Bộ môn', 'Giảng viên', 'Chuyên viên'])
ho = ['Nguyễn', 'Trần', 'Lê', 'Phạm', 'Hoàng', 'Đặng', 'Vũ', 'Võ']
ten = ['Thị Hương', 'Văn Đức', 'Quốc Việt', 'Thùy Linh', 'Ngọc Ánh', 'Minh Tuấn', 'Hữu Phước', 'Bích Ngọc']
for i in range(ROWS):
    sub = subjects[i % len(subjects)]
    name = '%s %s %d' % (ho[i % 8], ten[(i // 8) % 8], i)
    ws.append(['IM-%05d' % i, unicodedata.normalize(FORM, name), 'im%05d@test.local' % i,
               sub.unit_code, sub.parent_id.unit_code, sub.unit_code, 1, 0])
buf = io.BytesIO(); wb.save(buf)
print('Tệp xlsx: %.0f KB, %d dòng' % (len(buf.getvalue()) / 1024, ROWS))
manager = env['res.users'].search([('login', '=', 'perf_manager@test.local')], limit=1)
wiz = env['edu.hr.import.wizard'].with_user(manager).create({
    'import_type': 'staff', 'file': base64.b64encode(buf.getvalue()), 'filename': 'big.xlsx'})
t = time.perf_counter(); wiz.action_preview(); t1 = time.perf_counter() - t
from collections import Counter
print('Xem trước: %.1f giây; %s' % (t1, dict(Counter(wiz.line_ids.mapped('action')))))
if os.environ.get('PERF_CHUNKS'):       # thời gian từng lô, để thấy lô sau có chậm dần theo số hồ sơ hay không
    _W = type(wiz); _orig = _W._apply_staff_batch; _log = []
    def _timed(self, plans, reserved):
        t0 = time.perf_counter(); _orig(self, plans, reserved); _log.append(time.perf_counter() - t0)
    _W._apply_staff_batch = _timed
t = time.perf_counter()
if os.environ.get('PERF_PROFILE'):
    import cProfile, io as _io, pstats
    prof = cProfile.Profile(); prof.enable(); wiz.action_confirm(); prof.disable()
    out = _io.StringIO(); pstats.Stats(prof, stream=out).sort_stats(os.environ.get('PERF_SORT','cumulative')).print_stats(40); print(out.getvalue()[:12000])
else:
    wiz.action_confirm()
t2 = time.perf_counter() - t
if os.environ.get('PERF_CHUNKS'):
    step = max(1, len(_log) // 10)
    print('Giây mỗi lô 50 dòng (mỗi %d lô): %s' % (step, ['%.2f' % _log[i] for i in range(0, len(_log), step)]))
print('Xác nhận lưu: %.1f giây; %s' % (t2, dict(Counter(wiz.line_ids.mapped('result')))))
wiz2 = env['edu.hr.import.wizard'].with_user(manager).create({
    'import_type': 'staff', 'file': base64.b64encode(buf.getvalue()), 'filename': 'big.xlsx'})
t = time.perf_counter(); wiz2.action_preview(); t3 = time.perf_counter() - t
print('Nhập lại (xem trước): %.1f giây; %s' % (t3, dict(Counter(wiz2.line_ids.mapped('action')))))
env.cr.rollback()
print('Đã hoàn lại giao dịch (không ghi gì).')
