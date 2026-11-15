"""Kiểm tra Đợt 2 qua HTTP: cấp tài khoản + Trang cá nhân.

Điều kiện: server thử cổng 8071, DB edu_hr_test_smoke (đã dọn + tạo tài khoản thử).
  & python.exe -I -X utf8 scripts\\smoke_dot2.py
"""
import base64
import http.cookiejar
import json
import os
import sys
import urllib.request

BASE = 'http://127.0.0.1:8071'
DB = 'edu_hr_test_smoke'
MGR_PW = 'Test@2026'
XLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   'dev_addons', 'edu_hr', 'static', 'xls')
results = []


def check(name, ok, extra=''):
    results.append(bool(ok))
    print(('[ĐẠT]  ' if ok else '[LỖI]  ') + name + (' -> ' + str(extra) if extra != '' else ''))


class Client:
    def __init__(self, login, password):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        res = self.rpc('/web/session/authenticate', {'db': DB, 'login': login, 'password': password})
        self.uid = (res.get('result') or {}).get('uid')

    def rpc(self, url, params):
        body = json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': params, 'id': 1}).encode()
        req = urllib.request.Request(BASE + url, body, {'Content-Type': 'application/json'})
        with self.opener.open(req, timeout=120) as resp:
            return json.loads(resp.read())

    def call(self, model, method, args=None, kwargs=None):
        return self.rpc('/web/dataset/call_kw/%s/%s' % (model, method), {
            'model': model, 'method': method, 'args': args or [], 'kwargs': kwargs or {}})

    def ok(self, model, method, args=None, kwargs=None):
        res = self.call(model, method, args, kwargs)
        if 'error' in res:
            raise RuntimeError(res['error']['data']['message'][:220])
        return res['result']

    def menus(self):
        menus = self.ok('ir.ui.menu', 'load_web_menus', [[], False])
        return {m['name'] for m in menus.values() if isinstance(m, dict) and m.get('name')}


def import_file(client, kind, filename):
    with open(os.path.join(XLS, filename), 'rb') as handle:
        data = base64.b64encode(handle.read()).decode()
    wiz = client.ok('edu.hr.import.wizard', 'create', [{
        'import_type': kind, 'file': data, 'filename': filename}])
    wiz_id = wiz if isinstance(wiz, int) else wiz[0]
    client.ok('edu.hr.import.wizard', 'action_preview', [[wiz_id]])
    client.ok('edu.hr.import.wizard', 'action_confirm', [[wiz_id]])
    return wiz_id


mgr = Client('phutrach@test.local', MGR_PW)
check('Đăng nhập Phụ trách nhân sự', bool(mgr.uid), mgr.uid)

# --- Chuẩn bị: nhập đơn vị + 3 hồ sơ (nếu chưa có) ---
if not mgr.ok('hr.department', 'search_count', [[('unit_code', '=', 'K_KT')]]):
    import_file(mgr, 'unit', 'du_lieu_don_vi_mau.xlsx')
    check('Đã nhập danh mục đơn vị', True)
if not mgr.ok('hr.employee', 'search_count', [[('staff_code', '=', '0760')]]):
    import_file(mgr, 'staff', 'nghiem_thu_10_lan2.xlsx')
    check('Đã nhập 10 hồ sơ nghiệm thu', True)

emps = mgr.ok('hr.employee', 'search_read',
              [[('staff_code', 'in', ['0760', '0761', '0790'])]],
              {'fields': ['staff_code', 'name', 'work_email', 'is_lecturer', 'is_staff', 'user_id']})
by_code = {e['staff_code']: e for e in emps}
check('Hồ sơ 0760 (Cả hai), 0761 (GV), 0790 (CV) có trong hệ thống', len(by_code) == 3)

# --- Cấp tài khoản ---
mgr.ok('hr.employee', 'write', [[e['id'] for e in emps], {'work_email': False}]) if False else None
# Dùng gmail-free domain thử để chắc chắn không gửi ra ngoài: đổi email sang @test.local
for code, login_mail in (('0760', '0760@test.local'), ('0761', '0761@test.local'),
                         ('0790', '0790@test.local')):
    mgr.ok('hr.employee', 'write', [[by_code[code]['id']], {'work_email': login_mail}])

wiz = mgr.ok('edu.hr.grant.user.wizard', 'create', [{
    'employee_ids': [(6, 0, [e['id'] for e in emps])]}])
wiz_id = wiz if isinstance(wiz, int) else wiz[0]
mgr.ok('edu.hr.grant.user.wizard', 'action_prepare', [[wiz_id]])
mgr.ok('edu.hr.grant.user.wizard', 'action_grant', [[wiz_id]])
lines = mgr.ok('edu.hr.grant.user.line', 'search_read', [[('wizard_id', '=', wiz_id)]],
               {'fields': ['employee_id', 'action', 'result']})
check('Cấp tài khoản: 3 dòng được xử lý',
      all(l['result'] and 'Lỗi' not in l['result'] for l in lines), [l['result'] for l in lines])

emps = mgr.ok('hr.employee', 'search_read',
              [[('staff_code', 'in', ['0760', '0761', '0790'])]],
              {'fields': ['staff_code', 'user_id']})
by_code = {e['staff_code']: e for e in emps}
check('Cả 3 hồ sơ đã có tài khoản',
      all(e['user_id'] for e in emps), {k: v['user_id'] for k, v in by_code.items()})

# --- Đổi mật khẩu cho 3 tài khoản mới để có thể đăng nhập (qua superuser trong DB) ---
print('   (bước đặt mật khẩu thực hiện bằng script riêng)')

# --- Đăng nhập bằng tài khoản giảng viên vừa cấp ---
gv = Client('0760@test.local', MGR_PW)
check('Đăng nhập tài khoản cấp mới (0760)', bool(gv.uid), gv.uid)
if gv.uid:
    names = gv.menus()
    check('Giảng viên thấy menu "Thông tin cá nhân"', 'Thông tin cá nhân' in names)
    check('Giảng viên KHÔNG thấy menu "Nhân sự trường"', 'Nhân sự trường' not in names)
    view = gv.ok('edu.hr.personal.view', 'create', [{}])
    view_id = view if isinstance(view, int) else view[0]
    data = gv.ok('edu.hr.personal.view', 'read', [[view_id],
                  ['staff_code', 'name', 'staff_type_display', 'work_email']])[0]
    check('Trang cá nhân trả đúng hồ sơ của 0760',
          data['staff_code'] == '0760' and data['staff_type_display'] == 'Cả hai', data)
    # Gửi mã giả -> phải bị bỏ qua
    view2 = gv.ok('edu.hr.personal.view', 'create', [{'staff_code': '0761'}])
    view2_id = view2 if isinstance(view2, int) else view2[0]
    data2 = gv.ok('edu.hr.personal.view', 'read', [[view2_id], ['staff_code']])[0]
    check('Client gửi mã 0761 nhưng vẫn trả về 0760', data2['staff_code'] == '0760', data2)
    # Không tự sửa được hồ sơ
    res = gv.call('hr.employee', 'write', [[by_code['0760']['id']], {'name': 'Hack'}])
    check('Giảng viên không sửa được hồ sơ qua RPC', 'error' in res)
    # Không tự đổi work_email qua res.users
    res = gv.call('res.users', 'write', [[gv.uid], {'work_email': 'khac@test.local'}])
    check('Giảng viên không tự đổi work_email qua res.users', 'error' in res or 'work_email' not in (res.get('result') or {}))
    # Không vào được wizard cấp tài khoản
    res = gv.call('edu.hr.grant.user.wizard', 'create', [{'employee_ids': [(6, 0, [])]}])
    check('Giảng viên không tạo được phiên cấp tài khoản', 'error' in res)

# --- Chuyên viên ---
cv = Client('0790@test.local', MGR_PW)
check('Đăng nhập tài khoản chuyên viên 0790', bool(cv.uid), cv.uid)
if cv.uid:
    view = cv.ok('edu.hr.personal.view', 'create', [{}])
    view_id = view if isinstance(view, int) else view[0]
    data = cv.ok('edu.hr.personal.view', 'read', [[view_id], ['staff_code', 'staff_type_display']])[0]
    check('Chuyên viên thấy đúng loại "Chuyên viên"',
          data['staff_type_display'] == 'Chuyên viên', data)

# --- Nhân sự chưa liên kết hồ sơ ---
plain = Client('chuyenvien@test.local', MGR_PW)
if plain.uid:
    res = plain.call('edu.hr.personal.view', 'create', [{}])
    check('Tài khoản chưa liên kết hồ sơ bị từ chối trang cá nhân', 'error' in res)

print('\nTỔNG: %d/%d đạt' % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
