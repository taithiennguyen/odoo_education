"""Kiểm tra đầu-cuối qua HTTP/JSON-RPC (như trình duyệt) trên DB thử nghiệm.

Điều kiện: server thử đang chạy ở cổng 8071 với DB edu_hr_test_smoke và đã chạy
scripts\\setup_edu_hr_test_users.py edu_hr_test_smoke.

  & "C:\\Program Files\\Odoo 19.0.20261102\\python\\python.exe" -I -X utf8 scripts\\smoke_http.py
  ... smoke_http.py perm    # chỉ kiểm phân quyền (dữ liệu đã được nhập ở lần chạy trước)
"""
import base64
import http.cookiejar
import json
import os
import sys
import urllib.request

BASE = 'http://127.0.0.1:8071'
DB = 'edu_hr_test_smoke'
PASSWORD = 'Test@2026'
XLS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   'dev_addons', 'edu_hr', 'static', 'xls')
PERM_ONLY = len(sys.argv) > 1 and sys.argv[1] == 'perm'
results = []


def check(name, ok, extra=''):
    results.append(bool(ok))
    print(('[ĐẠT]  ' if ok else '[LỖI]  ') + name + (' -> ' + str(extra) if extra != '' else ''))


class Client:
    def __init__(self, login):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        res = self.rpc('/web/session/authenticate', {'db': DB, 'login': login, 'password': PASSWORD})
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

    def menu_names(self):
        """Menu hiển thị cho người dùng (đúng hàm trình duyệt gọi khi tải giao diện)."""
        menus = self.ok('ir.ui.menu', 'load_web_menus', [[], False])
        return {m['name'] for m in menus.values() if isinstance(m, dict) and m.get('name')}


def import_file(client, kind, filename):
    with open(os.path.join(XLS, filename), 'rb') as handle:
        data = base64.b64encode(handle.read()).decode()
    wiz = client.ok('edu.hr.import.wizard', 'create', [{
        'import_type': kind, 'file': data, 'filename': filename}])
    wiz_id = wiz if isinstance(wiz, int) else wiz[0]
    client.ok('edu.hr.import.wizard', 'action_preview', [[wiz_id]])
    preview = client.ok('edu.hr.import.line', 'search_read', [[('wizard_id', '=', wiz_id)]],
                        {'fields': ['row_no', 'key', 'action', 'message']})
    return wiz_id, preview


def tally(lines):
    out = {}
    for line in lines:
        out[line['action']] = out.get(line['action'], 0) + 1
    return out


def import_phase(mgr):
    wiz_id, preview = import_file(mgr, 'unit', 'du_lieu_don_vi_mau.xlsx')
    check('Xem trước đơn vị: 37 dòng Tạo mới', tally(preview) == {'create': 37}, tally(preview))
    mgr.ok('edu.hr.import.wizard', 'action_confirm', [[wiz_id]])
    units = mgr.ok('hr.department', 'search_read', [[('unit_code', '!=', False)]], {'fields': ['unit_code']})
    check('Đã lưu 37 đơn vị', len(units) == 37, len(units))
    bm = mgr.ok('hr.department', 'search_read', [[('unit_code', '=', 'BM_KTTC')]], {'fields': ['faculty_id']})
    check('Bộ môn BM_KTTC: khoa suy ra từ cây là Khoa Kinh tế',
          bool(bm) and bool(bm[0]['faculty_id']) and 'Kinh tế' in bm[0]['faculty_id'][1], bm)
    wiz_id, preview = import_file(mgr, 'unit', 'du_lieu_don_vi_mau.xlsx')
    check('Nhập lại đơn vị: không thay đổi', tally(preview) == {'nochange': 37}, tally(preview))

    wiz_id, preview = import_file(mgr, 'staff', 'nghiem_thu_10_lan1.xlsx')
    t = tally(preview)
    check('Lần 1: 9 tạo mới + 1 lỗi (0809 thiếu ngày/lý do)', t == {'create': 9, 'error': 1}, t)
    err = [line for line in preview if line['action'] == 'error']
    check('Thông báo lỗi nêu rõ ngày hiệu lực và lý do', bool(err) and 'Ngày hiệu lực' in err[0]['message'])
    users_before = mgr.ok('res.users', 'search_count', [[]], {'context': {'active_test': False}})
    mgr.ok('edu.hr.import.wizard', 'action_confirm', [[wiz_id]])
    users_after = mgr.ok('res.users', 'search_count', [[]], {'context': {'active_test': False}})
    check('Nhập hồ sơ KHÔNG tạo tài khoản', users_before == users_after, (users_before, users_after))

    wiz_id, preview = import_file(mgr, 'staff', 'nghiem_thu_10_lan2.xlsx')
    t = tally(preview)
    check('Lần 2: 8 không đổi, 1 cập nhật (0808), 1 tạo mới (0809)',
          t == {'nochange': 8, 'update': 1, 'create': 1}, t)
    mgr.ok('edu.hr.import.wizard', 'action_confirm', [[wiz_id]])
    wiz_id, preview = import_file(mgr, 'staff', 'nghiem_thu_10_lan2.xlsx')
    check('Nhập lại lần nữa: cả 10 dòng không đổi', tally(preview) == {'nochange': 10}, tally(preview))


def load_staff(mgr):
    emps = mgr.ok('hr.employee', 'search_read', [[('staff_code', '!=', False)]], {
        'fields': ['staff_code', 'staff_role', 'work_status', 'active'],
        'context': {'active_test': False}})
    return {e['staff_code']: e for e in emps}


mgr = Client('phutrach@test.local')
check('Đăng nhập Phụ trách nhân sự', bool(mgr.uid), mgr.uid)
check('Phụ trách nhân sự thấy menu "Nhân sự trường"', 'Nhân sự trường' in mgr.menu_names())

if not PERM_ONLY:
    import_phase(mgr)

by_code = load_staff(mgr)
check('Có đúng 10 hồ sơ, không trùng', len(by_code) == 10, len(by_code))
check('0760 = Cả hai; 0790 = Chuyên viên; 0761 = Giảng viên',
      (by_code['0760']['staff_role'], by_code['0790']['staff_role'], by_code['0761']['staff_role'])
      == ('both', 'staff', 'lecturer'))
check('0808 Tạm nghỉ (còn hoạt động); 0809 Đã nghỉ việc (lưu trữ, vẫn tra cứu được)',
      by_code['0808']['work_status'] == 'on_leave' and by_code['0808']['active']
      and by_code['0809']['work_status'] == 'resigned' and not by_code['0809']['active'])
audit = mgr.ok('edu.hr.audit.log', 'search_count', [[]])
statuses = mgr.ok('edu.hr.status.log', 'search_count', [[]])
check('Có nhật ký thay đổi và lịch sử trạng thái', audit > 0 and statuses >= 2, (audit, statuses))

# --- Quyền: Giảng viên (tài khoản thường) ---
gv = Client('giangvien@test.local')
check('Đăng nhập Giảng viên', bool(gv.uid), gv.uid)
check('Giảng viên KHÔNG thấy menu "Nhân sự trường"', 'Nhân sự trường' not in gv.menu_names())
target = by_code['0760']['id']
check('Giảng viên đọc staff_code qua RPC bị từ chối',
      'error' in gv.call('hr.employee', 'search_read', [[]], {'fields': ['staff_code']}))
check('Giảng viên lọc theo mã nhân sự qua RPC bị từ chối',
      'error' in gv.call('hr.employee', 'search_read', [[('staff_code', '=', '0760')]], {'fields': ['name']}))
check('Giảng viên đọc dữ liệu nhạy cảm (MST, sức khỏe) bị từ chối',
      'error' in gv.call('hr.employee', 'read', [[target], ['tax_code', 'health_status']]))
check('Giảng viên sửa hồ sơ qua RPC bị từ chối',
      'error' in gv.call('hr.employee', 'write', [[target], {'name': 'Hack'}]))
check('Giảng viên không tạo được phiên nhập Excel',
      'error' in gv.call('edu.hr.import.wizard', 'create', [{'import_type': 'staff'}]))
check('Giảng viên không đọc được nhật ký thay đổi',
      'error' in gv.call('edu.hr.audit.log', 'search_read', [[]], {'fields': ['new_value']}))
check('Giảng viên không tự cấp quyền cho mình',
      'error' in gv.call('res.users', 'write', [[gv.uid], {'group_ids': [(4, 1)]}]))

# --- Phụ trách nhân sự không thể cấp quyền quản trị ---
system_id = mgr.ok('ir.model.data', 'check_object_reference', ['base', 'group_system'])[1]
check('Phụ trách nhân sự không gán được quyền quản trị hệ thống',
      'error' in mgr.call('res.users', 'write', [[gv.uid], {'group_ids': [(4, system_id)]}]))

print('\nTỔNG: %d/%d đạt' % (sum(results), len(results)))
raise SystemExit(0 if all(results) else 1)
