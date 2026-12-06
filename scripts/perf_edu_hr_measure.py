# Đo hiệu năng H7 (chạy qua `odoo-bin shell` trên DB edu_hr_test_perf, xem perf_edu_hr.ps1). Chỉ đọc.
import os
import time
assert env.cr.dbname.startswith('edu_hr_test'), 'Chỉ chạy trên DB thử nghiệm'
PROFILE = os.environ.get('PERF_PROFILE')
login = lambda l: env['res.users'].search([('login', '=', l + '@test.local')], limit=1)
U = {name: login('perf_' + name) for name in ('manager', 'head', 'deputy', 'rector', 'owner')}
U['admin'] = env.ref('base.user_admin')
G = {g.user_id.login.split('@')[0][5:]: g.id for g in env['edu.hr.scope.grant'].search([('user_id', 'in', [U[k].id for k in ('head', 'deputy', 'rector')])])}
Emp = env['hr.employee']
SPEC = {'staff_code': {}, 'name': {}, 'work_email': {}, 'department_id': {'fields': {'display_name': {}}},
        'faculty_id': {'fields': {'display_name': {}}}, 'staff_role': {}, 'work_status': {}, 'active': {}}
as_ = lambda model, who: env[model].with_user(U[who])
subject = env['hr.department'].search([('name', '=', 'Bộ môn Khoa A-0')], limit=1)
cases = [
    ('list: Quản lý', 1.0, lambda: as_('hr.employee', 'manager').web_search_read([], SPEC, limit=80, count_limit=10001)),
    ('tìm kiếm: Quản lý', 1.0, lambda: as_('hr.employee', 'manager').web_search_read(
        ['|', ('name', 'ilike', 'Thử 0012'), ('staff_code', 'ilike', 'PX-0012')], SPEC, limit=80, count_limit=10001)),
    ('list: Trưởng khoa', 1.0, lambda: as_('edu.hr.scoped.profile', 'head').list_profiles('', 0, G['head'])),
    ('tìm kiếm: Trưởng khoa', 1.0, lambda: as_('edu.hr.scoped.profile', 'head').list_profiles('PX-0012', 0, G['head'])),
    ('list: Ban Giám hiệu', 1.0, lambda: as_('edu.hr.scoped.profile', 'rector').list_profiles('', 0, G['rector'])),
    ('tìm kiếm: Ban Giám hiệu', 1.0, lambda: as_('edu.hr.scoped.profile', 'rector').list_profiles('Thử 0012', 0, G['rector'])),
    ('dashboard: Quản lý', 3.0, lambda: as_('edu.hr.dashboard', 'manager').get_dashboard(None, False)),
    ('dashboard: Trưởng khoa', 3.0, lambda: as_('edu.hr.dashboard', 'head').get_dashboard(None, G['head'])),
    ('dashboard: Phó bộ môn', 3.0, lambda: as_('edu.hr.dashboard', 'deputy').get_dashboard(None, G['deputy'])),
    ('dashboard: Ban Giám hiệu', 3.0, lambda: as_('edu.hr.dashboard', 'rector').get_dashboard(None, G['rector'])),
    ('biến động: Quản lý', 3.0, lambda: as_('edu.hr.dashboard', 'manager').list_movements(None, 0, False, False)),
    ('quyết định: Quản lý', 3.0, lambda: as_('edu.hr.dashboard', 'manager').list_decisions('reward', None, False, '', 0, False)),
    ('biến động: Trưởng khoa', 3.0, lambda: as_('edu.hr.dashboard', 'head').list_movements(None, 0, False, G['head'])),
    ('sơ đồ gốc: quản trị', 3.0, lambda: as_('edu.hr.organization.chart', 'admin').get_branch()),
    ('sơ đồ bộ môn: quản trị', 3.0, lambda: as_('edu.hr.organization.chart', 'admin').get_branch(subject.id)),
    ('sơ đồ bộ môn: Trưởng khoa', 3.0, lambda: as_('edu.hr.organization.chart', 'head').get_branch(subject.id)),
    ('sơ đồ gốc: Ban Giám hiệu', 3.0, lambda: as_('edu.hr.organization.chart', 'rector').get_branch()),
    ('trang cá nhân', 1.0, lambda: as_('edu.hr.personal.view', 'owner').get_personal_page()),
]
only = os.environ.get('PERF_ONLY')
total = env['hr.employee'].search_count([('staff_code', '=like', 'PX-%')])
print('Số hồ sơ PX-*: %s' % total)
print('%-28s %9s %8s  %s' % ('Tình huống', 'giây', 'truy vấn', 'ngưỡng'))
for name, limit, func in cases:
    if only and only not in name:
        continue
    func()
    env.invalidate_all()
    q0 = env.cr.sql_log_count
    t0 = time.perf_counter()
    func()
    elapsed = time.perf_counter() - t0
    print('%-28s %8.3fs %8d  %s' % (name, elapsed, env.cr.sql_log_count - q0, 'VƯỢT' if elapsed >= limit else 'ok'), flush=True)
    if PROFILE and only:
        import cProfile, io, pstats
        env.invalidate_all()
        prof = cProfile.Profile(); prof.enable(); func(); prof.disable()
        out = io.StringIO(); st = pstats.Stats(prof, stream=out).sort_stats('cumulative'); st.print_stats(25)
        st.print_callers('select')
        print(out.getvalue()[:9000])
