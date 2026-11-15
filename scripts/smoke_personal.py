"""Kiểm tra Trang cá nhân qua HTTP (sau khi đã cấp tài khoản + đặt mật khẩu thử).

  & python.exe -I -X utf8 scripts\\smoke_personal.py
"""
import http.cookiejar
import json
import sys
import urllib.request

BASE = 'http://127.0.0.1:8071'
DB = 'edu_hr_test_smoke'
PW = 'Test@2026'
# id hồ sơ lấy từ lần chạy cấp tài khoản (scripts\\smoke_dot2.py); tra lại nếu khác.
EMP_IDS = {'0760': 8, '0761': 10, '0790': 9}
results = []


def check(name, ok, extra=''):
    results.append(bool(ok))
    print(('[ĐẠT]  ' if ok else '[LỖI]  ') + name + (' -> ' + str(extra) if extra != '' else ''))


class Client:
    def __init__(self, login):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        res = self.rpc('/web/session/authenticate',
                       {'db': DB, 'login': login, 'password': PW})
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
            raise RuntimeError(res['error']['data']['message'][:200])
        return res['result']

    def menus(self):
        menus = self.ok('ir.ui.menu', 'load_web_menus', [[], False])
        return {m['name'] for m in menus.values() if isinstance(m, dict) and m.get('name')}

    def profile(self):
        rec = self.ok('edu.hr.personal.view', 'create', [{}])
        rec_id = rec if isinstance(rec, int) else rec[0]
        return self.ok('edu.hr.personal.view', 'read', [[rec_id], [
            'staff_code', 'name', 'staff_type_display', 'work_email', 'work_status',
            'department_id', 'civil_servant_no']])[0]


for login, expected_code, expected_type in (
        ('0760@test.local', '0760', 'Cả hai'),
        ('0761@test.local', '0761', 'Giảng viên'),
        ('0790@test.local', '0790', 'Chuyên viên')):
    client = Client(login)
    check('Đăng nhập %s' % login, bool(client.uid), client.uid)
    if not client.uid:
        continue
    names = client.menus()
    check('%s thấy menu "Thông tin cá nhân"' % expected_code, 'Thông tin cá nhân' in names)
    check('%s KHÔNG thấy menu "Nhân sự trường"' % expected_code, 'Nhân sự trường' not in names)
    data = client.profile()
    check('%s xem đúng hồ sơ + loại "%s"' % (expected_code, expected_type),
          data['staff_code'] == expected_code and data['staff_type_display'] == expected_type,
          (data['staff_code'], data['staff_type_display']))
    check('%s thấy đơn vị công tác' % expected_code, bool(data['department_id']), data['department_id'])
    # Client gửi mã khác -> bị bỏ qua
    rec = client.ok('edu.hr.personal.view', 'create', [{'staff_code': '9999', 'name': 'HACK'}])
    rec_id = rec if isinstance(rec, int) else rec[0]
    hacked = client.ok('edu.hr.personal.view', 'read', [[rec_id], ['staff_code', 'name']])[0]
    check('%s: gửi mã giả vẫn trả hồ sơ của mình' % expected_code,
          hacked['staff_code'] == expected_code, hacked['staff_code'])
    # Không tự sửa hồ sơ (id hồ sơ của chính mình lấy từ context service - ở đây dùng id đã biết)
    check('%s không sửa được hồ sơ qua RPC (id=%s)' % (expected_code, EMP_IDS[expected_code]),
          'error' in client.call('hr.employee', 'write',
                                 [[EMP_IDS[expected_code]], {'name': 'HACK'}]))
    # Không lọc được theo mã nhân sự (trường riêng)
    check('%s không lọc được theo mã nhân sự' % expected_code,
          'error' in client.call('hr.employee', 'search_read',
                                 [[('staff_code', '=', expected_code)]], {'fields': ['name']}))
    # Không tự đổi hồ sơ qua res.users
    res = client.call('res.users', 'write', [[client.uid], {'work_email': 'x@test.local'}])
    check('%s không tự đổi work_email qua res.users' % expected_code, 'error' in res)
    # Không vào wizard cấp tài khoản
    check('%s không tạo được wizard cấp tài khoản' % expected_code,
          'error' in client.call('edu.hr.grant.user.wizard', 'create', [{}]))

# Tài khoản không liên kết hồ sơ
plain = Client('chuyenvien@test.local')
check('Tài khoản chưa liên kết hồ sơ bị từ chối trang cá nhân',
      bool(plain.uid) and 'error' in plain.call('edu.hr.personal.view', 'create', [{}]))

print('\nTỔNG: %d/%d đạt' % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
