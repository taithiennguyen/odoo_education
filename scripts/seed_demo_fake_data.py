"""Dựng DỮ LIỆU GIẢ cho demo (ma trận phân quyền, danh mục VTVL) trên DB THỬ NGHIỆM.

Chỉ chạy trên DB có tên bắt đầu bằng `edu_hr_test`. Mọi nhân sự, tài khoản, email là dữ liệu giả:
  * mã nhân sự `DM-xxxx` (nhân sự thường) và `DM-9xxx` (người giữ vai quản lý);
  * email `...@demo.invalid` (tên miền dành riêng, không bao giờ gửi được thư thật);
  * tài khoản vai quản lý có mật khẩu ngẫu nhiên, KHÔNG in ra và không lưu ở đâu (chỉ để giữ quyền theo phạm vi,
    không dùng để đăng nhập; xem Ma trận phân quyền bằng tài khoản `admin` của DB thử, là Admin kiêm Phụ trách; `phutrach@test.local` chỉ có nhóm Phụ trách nên KHÔNG thấy menu đó, dùng để kiểm từ chối).
Không gửi email (ngữ cảnh tắt mời đặt mật khẩu); tên đơn vị lấy theo cơ cấu công khai của trường, người là giả.

Cách dùng (PowerShell, thư mục gốc dự án; thứ tự: dựng DB thử rồi mới nạp dữ liệu giả):
  .\\scripts\\reset_edu_hr_test_db.ps1                       # dừng server thử trước
  & "C:\\Program Files\\Odoo 19.0.20261102\\python\\python.exe" -I -X utf8 scripts\\seed_demo_fake_data.py edu_hr_test 120
Tham số 1 = tên DB (mặc định edu_hr_test), tham số 2 = số nhân sự thường (mặc định 120).
Dựng một lần: có dữ liệu `DM-*` rồi thì dừng (muốn dựng lại thì dùng DB mới).
"""
import os
import secrets
import sys

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'
DB = sys.argv[1] if len(sys.argv) > 1 else 'edu_hr_test'
SIZE = int(sys.argv[2]) if len(sys.argv) > 2 else 120

if not DB.startswith('edu_hr_test'):
    raise SystemExit('Chỉ chạy trên DB thử nghiệm (tên bắt đầu bằng edu_hr_test).')
if not 10 <= SIZE <= 6000:
    raise SystemExit('Số nhân sự thường phải nằm trong khoảng 10..6000.')

sys.path.insert(0, SERVER)
import odoo  # noqa: E402
from odoo import api  # noqa: E402
from odoo.tools import config  # noqa: E402

os.makedirs(os.path.join(os.environ['TEMP'], 'edu_hr_test'), exist_ok=True)
config.parse_config([
    '-c', os.path.join(SERVER, 'odoo.conf'),
    '--addons-path', r'%s\odoo\addons,D:\ERP_EDUCATION\dev_addons' % SERVER,
    '-d', DB, '--db-filter', '^%s$' % DB,
    '--logfile', os.path.join(os.environ['TEMP'], 'edu_hr_test', 'seed_demo_fake.log'),
])
from odoo.modules.registry import Registry  # noqa: E402

# Cơ cấu đơn vị: (loại, tên, [bộ môn...]). Loại là hậu tố của xml_id `edu_hr.unit_type_<loại>`.
STRUCTURE = [
    ('bgh', 'Ban Giám hiệu', []),
    ('khoa', 'Khoa Cơ khí chế tạo máy', ['Bộ môn Cơ sở thiết kế máy', 'Bộ môn Công nghệ chế tạo máy', 'Bộ môn Gia công áp lực']),
    ('khoa', 'Khoa Công nghệ thông tin', ['Bộ môn Công nghệ phần mềm', 'Bộ môn Mạng máy tính', 'Bộ môn Khoa học dữ liệu']),
    ('khoa', 'Khoa Kinh tế', ['Bộ môn Quản trị kinh doanh', 'Bộ môn Kế toán', 'Bộ môn Thương mại điện tử']),
    ('khoa', 'Khoa Ngoại ngữ', ['Bộ môn Tiếng Anh chuyên ngành', 'Bộ môn Biên - phiên dịch']),
    ('vien', 'Viện Sư phạm kỹ thuật', ['Bộ môn Lý luận dạy học', 'Bộ môn Công nghệ giáo dục']),
    ('phong', 'Phòng Tổ chức cán bộ', []),
    ('phong', 'Phòng Đào tạo', []),
    ('phong', 'Phòng Kế hoạch - Tài chính', []),
    ('phong', 'Phòng Hành chính - Tổng hợp', []),
    ('phong', 'Văn phòng Đảng ủy', []),          # loại Phòng nhưng chức danh quản lý là Chánh/Phó Chánh văn phòng
    ('ban', 'Ban Quản lý dự án', []),
    ('tram_y_te', 'Trạm Y tế', []),
    ('trung_tam', 'Trung tâm Tin học', []),
    ('trung_tam', 'Trung tâm Ngoại ngữ', []),
    ('phan_hieu', 'Phân hiệu Đồng Nai', []),
    ('tap_chi', 'Tạp chí Khoa học Giáo dục Kỹ thuật', []),
]
HO = ['Nguyễn', 'Trần', 'Lê', 'Phạm', 'Hoàng', 'Huỳnh', 'Phan', 'Vũ', 'Võ', 'Đặng', 'Bùi', 'Đỗ']
DEM = ['Văn', 'Thị', 'Hữu', 'Minh', 'Thanh', 'Quốc', 'Ngọc']
TEN = ['Anh', 'Bình', 'Chi', 'Dũng', 'Hà', 'Hải', 'Hạnh', 'Hùng', 'Khoa', 'Lan', 'Linh', 'Long', 'Mai', 'Nam',
       'Phong', 'Phúc', 'Quân', 'Sơn', 'Thảo', 'Tuấn', 'Vy']


def fake_name(index):
    """Tên giả xác định theo thứ tự (không trùng trong 1764 người đầu)."""
    return '%s %s %s' % (HO[index % len(HO)], DEM[(index // len(HO)) % len(DEM)],
                         TEN[(index // (len(HO) * len(DEM))) % len(TEN)])


registry = Registry(DB)
with registry.cursor() as cr:
    env = api.Environment(cr, odoo.SUPERUSER_ID, {})
    env = env(context=dict(env.context, no_reset_password=True, tracking_disable=True, mail_notrack=True,
                           mail_create_nolog=True, mail_create_nosubscribe=True))
    assert env.cr.dbname.startswith('edu_hr_test'), 'Chỉ chạy trên DB thử nghiệm'
    if env['hr.employee'].search_count([('staff_code', '=like', 'DM-%')]):
        raise SystemExit('Đã có dữ liệu DM-*: dùng DB mới (reset_edu_hr_test_db.ps1).')

    Dept, Emp, Users = env['hr.department'], env['hr.employee'], env['res.users']
    Grant = env['edu.hr.scope.grant']
    user_group = env.ref('base.group_user').id

    # ---- Đơn vị -------------------------------------------------------------------------------------
    root = Dept.create({'name': 'Trường Đại học Mẫu (dữ liệu giả)', 'company_id': env.company.id,
                        'unit_type_id': env.ref('edu_hr.unit_type_truong').id})
    units, subjects = {}, []
    for kind, name, children in STRUCTURE:
        unit = Dept.create({'name': name, 'company_id': env.company.id, 'parent_id': root.id,
                            'unit_type_id': env.ref('edu_hr.unit_type_' + kind).id,
                            'unit_code': 'VP-DANGUY' if name == 'Văn phòng Đảng ủy' else False})
        units[name] = unit
        for child in children:
            subjects.append(Dept.create({
                'name': child, 'company_id': env.company.id, 'parent_id': unit.id,
                'unit_type_id': env.ref('edu_hr.unit_type_bo_mon').id}))
    non_teaching = [units[n] for _k, n, c in STRUCTURE if _k in ('phong', 'ban', 'tram_y_te', 'trung_tam', 'tap_chi')]

    # ---- Nhân sự thường -----------------------------------------------------------------------------
    # VTVL và bậc giả để demo cột/lọc "Chưa có VTVL", "Chưa có bậc", tự gán bậc: giảng viên CM76 (bậc 3/4/5), chuyên viên HT.
    Vtvl, Grade = env['edu.hr.vtvl'], env['edu.hr.grade']
    cm76 = Vtvl.search([('code', '=', 'CM76')], limit=1)
    ht_list = Vtvl.search([('code', 'in', ['HT46', 'HT47', 'HT58', 'HT62']), ('grade_mode', '=', 'own')])
    cm_cycle = [3, 3, 3, 4, 4, 5]
    people = []
    for i in range(SIZE):
        lecturer = i % 5 != 0                       # 4/5 giảng viên (ở bộ môn), 1/5 chuyên viên (ở phòng/ban/trung tâm)
        unit = subjects[i % len(subjects)] if lecturer else non_teaching[i % len(non_teaching)]
        people.append({
            'name': fake_name(i), 'staff_code': 'DM-%04d' % (i + 1), 'work_email': 'dm%04d@demo.invalid' % (i + 1),
            'is_lecturer': lecturer, 'is_staff': not lecturer or i % 17 == 0, 'department_id': unit.id})
        if i % 11 == 10:
            pass                                    # không gán VTVL: để lọc "Chưa có VTVL"
        elif lecturer and cm76:
            level = cm_cycle[i % len(cm_cycle)]
            people[-1].update(vtvl_id=cm76.id, grade_id=Grade.search([('level', '=', level)], limit=1).id)
        elif ht_list:
            vtvl = ht_list[i % len(ht_list)]
            grades = vtvl.grade_ids.sorted('level')
            people[-1].update(vtvl_id=vtvl.id, grade_id=grades[i % len(grades)].id if i % 7 else False)
    for start in range(0, len(people), 500):
        Emp.create(people[start:start + 500])

    # ---- Người giữ vai quản lý (có tài khoản giả để giữ quyền theo phạm vi) ---------------------------
    # (vai, tên đơn vị hoặc None, bộ môn chính của người đó hoặc None => đơn vị được cấp)
    holders = [
        ('rector', None, None), ('vice_rector', None, None), ('vice_rector', None, None),
        ('head_faculty', 'Khoa Cơ khí chế tạo máy', None), ('deputy_faculty', 'Khoa Cơ khí chế tạo máy', None),
        ('head_faculty', 'Khoa Công nghệ thông tin', None), ('deputy_faculty', 'Khoa Công nghệ thông tin', None),
        ('deputy_faculty', 'Khoa Công nghệ thông tin', None), ('secretary_faculty', 'Khoa Công nghệ thông tin', None),
        ('head_faculty', 'Khoa Kinh tế', None), ('deputy_faculty', 'Khoa Kinh tế', None),
        ('secretary_faculty', 'Khoa Kinh tế', None), ('head_faculty', 'Khoa Ngoại ngữ', None),
        ('head_institute', 'Viện Sư phạm kỹ thuật', None), ('deputy_institute', 'Viện Sư phạm kỹ thuật', None),
        ('head_subject', 'Bộ môn Kế toán', None), ('deputy_subject', 'Bộ môn Kế toán', None),
        ('head_subject', 'Bộ môn Mạng máy tính', None),
        ('head_office', 'Phòng Tổ chức cán bộ', None), ('deputy_office', 'Phòng Tổ chức cán bộ', None),
        ('head_office', 'Phòng Đào tạo', None), ('head_office', 'Phòng Kế hoạch - Tài chính', None),
        ('head_office', 'Văn phòng Đảng ủy', None), ('deputy_office', 'Văn phòng Đảng ủy', None),
        ('head_board', 'Ban Quản lý dự án', None), ('head_clinic', 'Trạm Y tế', None),
        ('head_center', 'Trung tâm Tin học', None),
        # Giảng viên bộ môn kiêm Giám đốc Trung tâm: đơn vị chính là bộ môn, vai quản lý ở Trung tâm.
        ('head_center', 'Trung tâm Ngoại ngữ', 'Bộ môn Tiếng Anh chuyên ngành'),
        ('head_campus', 'Phân hiệu Đồng Nai', None), ('head_journal', 'Tạp chí Khoa học Giáo dục Kỹ thuật', None),
    ]
    by_name = {s.name: s for s in subjects}
    holder_ids = []
    for n, (role, unit_name, main_unit) in enumerate(holders):
        index = SIZE + n
        login = 'dm.vai%02d@demo.invalid' % (n + 1)
        user = Users.create({'name': fake_name(index), 'login': login, 'email': login,
                             'password': secrets.token_urlsafe(24), 'group_ids': [(6, 0, [user_group])]})
        if unit_name is None:
            main = units['Ban Giám hiệu']
        elif main_unit:
            main = by_name[main_unit]
        else:
            main = units.get(unit_name) or by_name[unit_name]
        employee = Emp.create({
            'name': user.name, 'staff_code': 'DM-9%03d' % (n + 1), 'work_email': login, 'user_id': user.id,
            'is_lecturer': bool(main_unit) or main.unit_type_id == env.ref('edu_hr.unit_type_bo_mon'),
            'is_staff': not (bool(main_unit) or main.unit_type_id == env.ref('edu_hr.unit_type_bo_mon')),
            'department_id': main.id})
        vals = {'user_id': user.id, 'role': role}
        if unit_name is not None:
            vals['department_id'] = (units.get(unit_name) or by_name[unit_name]).id
        Grant.create(vals)
        holder_ids.append(employee.id)

    env.flush_all()
    summary = {
        'đơn vị': Dept.search_count([('name', '!=', False)]),
        'nhân sự thường': Emp.search_count([('staff_code', '=like', 'DM-%'), ('staff_code', 'not like', 'DM-9%')]),
        'người giữ vai': Emp.search_count([('staff_code', '=like', 'DM-9%')]),
        'dòng quyền phạm vi': Grant.search_count([('user_id.login', '=like', 'dm.vai%@demo.invalid')]),
    }
    cr.commit()
print('Xong (DB %s): %s' % (DB, summary))
