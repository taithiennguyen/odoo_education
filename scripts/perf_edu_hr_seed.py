# Dựng dữ liệu giả cho đo hiệu năng H7 trên DB thử `edu_hr_test_perf` (chạy qua `odoo-bin shell`, xem perf_edu_hr.ps1).
# Chỉ chạy trên DB tên bắt đầu bằng edu_hr_test; không có dữ liệu thật, không gửi mail.
import os
SIZE = int(os.environ.get('PERF_SIZE', '5000'))
assert env.cr.dbname.startswith('edu_hr_test'), 'Chỉ chạy trên DB thử nghiệm'
quiet = dict(tracking_disable=True, mail_notrack=True, mail_create_nolog=True, no_reset_password=True)
Units = env['hr.department'].with_context(**quiet)
Users = env['res.users'].with_context(**quiet)
today = env['edu.hr.scope.grant']._scope_today()
user_group = env.ref('base.group_user').id


def user(login, groups=()):
    found = Users.search([('login', '=', login)])
    return found or Users.create({'name': login, 'login': login, 'email': login, 'password': 'x' + login * 2,
                                  'group_ids': [(6, 0, [user_group, *groups])]})


def unit(name, kind, parent=None):
    found = Units.search([('name', '=', name)], limit=1)
    return found or Units.create({'name': name, 'company_id': env.company.id, 'parent_id': parent.id if parent else False,
                                  'unit_type_id': env.ref('edu_hr.unit_type_' + kind).id})


if env['hr.employee'].search_count([('staff_code', '=like', 'PX-%')]):
    raise SystemExit('Đã có dữ liệu PX-*: dùng DB mới.')
faculty_a = unit('Khoa A', 'khoa')
faculties = [faculty_a] + [unit('Khoa P%d' % i, 'khoa') for i in range(5)]
subjects = {f.id: [unit('Bộ môn %s-%d' % (f.name, i), 'bo_mon', f) for i in range(8)] for f in faculties}
manager = user('perf_manager@test.local', [env.ref('edu_hr.group_edu_hr_manager').id])
head = user('perf_head@test.local')
deputy = user('perf_deputy@test.local')
rector = user('perf_rector@test.local')
owner_user = user('perf_owner@test.local', [env.ref('edu_hr.group_edu_hr_lecturer').id])
admin = env.ref('base.user_admin')
admin.group_ids = [(4, env.ref('edu_hr.group_edu_hr_manager').id)]
Grant = env['edu.hr.scope.grant'].with_context(**quiet)
grants = {
    'head': Grant.create({'user_id': head.id, 'role': 'head_faculty', 'department_id': faculty_a.id}),
    'deputy': Grant.create({'user_id': deputy.id, 'role': 'deputy_subject', 'department_id': subjects[faculty_a.id][0].id}),
    'rector': Grant.create({'user_id': rector.id, 'role': 'rector'}),
}
a_units, other_units = subjects[faculty_a.id], [u for f in faculties[1:] for u in subjects[f.id]]
Emp = env['hr.employee'].with_context(**quiet)
env['hr.employee'].with_context(**quiet).create({
    'name': 'Chủ trang cá nhân', 'staff_code': 'PX-OWN', 'is_lecturer': True, 'user_id': owner_user.id,
    'work_email': owner_user.email, 'department_id': a_units[0].id})
for start in range(0, SIZE, 1000):
    count = min(1000, SIZE - start)
    employees = Emp.create([{
        'name': 'Nguyễn Văn Thử %05d' % (start + i), 'staff_code': 'PX-%05d' % (start + i),
        'work_email': 'px%05d@test.local' % (start + i), 'is_lecturer': i % 2 == 0, 'is_staff': i % 2 == 1 or i % 3 == 0,
        'department_id': (a_units if i % 2 == 0 else other_units)[((start + i) // 2) % 8].id,
    } for i in range(count)])
    env['edu.hr.reward'].with_context(**quiet).create([{
        'employee_id': e.id, 'date': today - __import__('datetime').timedelta(days=1 + k % 20), 'reward_type': 'Tải',
        'decision_no': 'PX-KT-%s' % e.id} for k, e in enumerate(employees[::5])])
    for e in employees[::50]:
        rec = env['edu.hr.transfer'].with_context(**quiet).create({
            'employee_id': e.id, 'effective_date': today - __import__('datetime').timedelta(days=3),
            'decision_no': 'PX-DC', 'department_to': other_units[e.id % 8].id})
        env.cr.execute("UPDATE edu_hr_transfer SET state = 'applied' WHERE id = %s", [rec.id])
    env.flush_all()
    env.cr.commit()
    print('Đã dựng', start + count, flush=True)
# Hồ sơ "mới tạo trong 30 ngày" thực tế chỉ vài phần trăm: cho phần lớn hồ sơ có ngày tạo cũ (UTC).
env.cr.execute("UPDATE hr_employee SET create_date = create_date - interval '200 days' WHERE staff_code LIKE 'PX-%' AND id % 20 <> 0")
env.cr.commit()
print('Xong. users: manager=%s head=%s deputy=%s rector=%s owner=%s admin=%s; grants=%s' % (
    manager.id, head.id, deputy.id, rector.id, owner_user.id, admin.id, {k: v.id for k, v in grants.items()}))
