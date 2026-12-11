"""Dựng DỮ LIỆU GIẢ cho NCKH và KPI trên DB THỬ NGHIỆM (GĐ6b): đơn vị, nhân sự, tài khoản, bản ghi NCKH, bộ tiêu chí và ba kỳ KPI.

Cách chạy (PowerShell, thư mục D:\\ERP_EDUCATION; cần `edu_hr`, `edu_hr_research`, `edu_hr_kpi` đã cài trong DB đích):

  & "C:\\Program Files\\Odoo 19.0.20261102\\python\\python.exe" -I -X utf8 scripts\\seed_kpi_demo.py edu_hr_test
  & "C:\\Program Files\\Odoo 19.0.20261102\\python\\python.exe" -I -X utf8 scripts\\seed_kpi_demo.py edu_hr_test_copy --allow-copy

Quy tắc an toàn (CLAUDE.md mục 2):
* Từ chối mọi DB có tên không bắt đầu bằng `edu_hr_test` (kể cả `odoo_education`).
* `edu_hr_test_copy` là bản sao của dữ liệu thật: chỉ chạy khi có `--allow-copy`, và cờ đó chỉ nhận ĐÚNG tên `edu_hr_test_copy`;
  trên DB này còn đòi bản sao đã `neutralize` (không còn máy chủ gửi thư nào đang bật).
* Không gửi email: địa chỉ dạng `@example.invalid`, ngữ cảnh tắt theo dõi và thông báo; cuối script kiểm số `mail.mail` không đổi.
* Không in, không ghi mật khẩu. Tài khoản tạo với mật khẩu ngẫu nhiên không lưu lại; muốn đăng nhập thử, đặt mật khẩu bằng
  biến môi trường `KPI_DEMO_PASSWORD` khi chạy (chỉ nên dùng trên DB thử có dữ liệu giả) hoặc dùng `scripts\\set_test_password.py`.
* Dữ liệu giả có tiền tố `KD-` (mã nhân sự, mã đơn vị) và hậu tố "(demo)" ở năm học, bộ tiêu chí, kỳ. Chạy lại không tạo trùng
  (thấy dữ liệu `KD-` thì dừng). Bộ tiêu chí mẫu chỉ do script này tạo, không nằm trong dữ liệu của module (quyết định Q6).
* Không gọi cron, không gửi thư, không sửa tài khoản Admin có sẵn (tạo Admin riêng `kd_admin@example.invalid`).

Kết quả: 3 khoa × 2 bộ môn, 64 nhân sự (56 giảng viên, trong đó 7 người kiêm nhóm Chuyên viên, và 8 chuyên viên), 3 Trưởng khoa, 1 Phó bộ môn, 1 Hiệu trưởng
(quyền theo phạm vi), 3 năm học: 2024-2025 (kỳ KPI đã khóa, mọi phiếu đã đánh giá), 2025-2026 (kỳ đang đánh giá, đủ trạng thái
phiếu: đang thực hiện, đã gửi, bị trả lại, đã đánh giá) và 2026-2027 (kỳ nháp).
"""
import os
import secrets
import sys
from datetime import date

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'
COPY_DB = 'edu_hr_test_copy'


def parse_args(argv):
    args = [arg for arg in argv[1:] if not arg.startswith('--')]
    flags = {arg for arg in argv[1:] if arg.startswith('--')}
    if len(args) != 1 or flags - {'--allow-copy'}:
        raise SystemExit('Cách dùng: seed_kpi_demo.py <tên DB bắt đầu bằng edu_hr_test> [--allow-copy]')
    db, allow_copy = args[0], '--allow-copy' in flags
    if not db.startswith('edu_hr_test'):
        raise SystemExit('Từ chối: chỉ chạy trên DB thử nghiệm (tên bắt đầu bằng edu_hr_test).')
    if allow_copy and db != COPY_DB:
        raise SystemExit('Từ chối: --allow-copy chỉ nhận đúng tên %s.' % COPY_DB)
    if db == COPY_DB and not allow_copy:
        raise SystemExit('Từ chối: %s là bản sao của dữ liệu thật; cần --allow-copy và bản sao đã neutralize.' % COPY_DB)
    return db, allow_copy


DB, ALLOW_COPY = parse_args(sys.argv)

sys.path.insert(0, SERVER)
import odoo  # noqa: E402
from odoo import api  # noqa: E402
from odoo.tools import config  # noqa: E402

os.makedirs(os.path.join(os.environ['TEMP'], 'edu_hr_test'), exist_ok=True)
config.parse_config([
    '-c', os.path.join(SERVER, 'odoo.conf'),
    '--addons-path', r'%s\odoo\addons,D:\ERP_EDUCATION\dev_addons' % SERVER,
    '-d', DB,
    '--logfile', os.path.join(os.environ['TEMP'], 'edu_hr_test', 'seed_kpi_demo.log'),
])
from odoo.modules.registry import Registry  # noqa: E402

QUIET = dict(tracking_disable=True, mail_notrack=True, mail_create_nolog=True, mail_create_nosubscribe=True,
             no_reset_password=True)
DOMAIN = 'example.invalid'
FIRST = ['An', 'Bình', 'Chi', 'Dũng', 'Giang', 'Hà', 'Hải', 'Khoa', 'Lan', 'Minh', 'Nam', 'Phúc', 'Quân', 'Sơn', 'Thảo', 'Vy']
LAST = ['Nguyễn', 'Trần', 'Lê', 'Phạm', 'Hoàng', 'Vũ', 'Đặng', 'Bùi']


def person_name(index):
    return '%s Demo %s %02d' % (LAST[index % len(LAST)], FIRST[index % len(FIRST)], index)


def main(env):
    if env['hr.employee'].sudo().with_context(active_test=False).search_count([('staff_code', '=like', 'KD-%')]):
        raise SystemExit('Đã có dữ liệu KD-* trong %s: dừng, không tạo trùng.' % DB)
    for model in ('edu.hr.academic.year', 'edu.hr.kpi.period', 'edu.hr.kpi.template'):
        if model not in env:
            raise SystemExit('Thiếu model %s: cài edu_hr_research và edu_hr_kpi trong DB này trước.' % model)
    if DB == COPY_DB and env['ir.mail.server'].sudo().search_count([('active', '=', True)]):
        raise SystemExit('Từ chối: bản sao còn máy chủ gửi thư đang bật; chạy `odoo-bin neutralize` trước.')
    mails_before = env['mail.mail'].sudo().search_count([])

    quiet = env(context=dict(env.context, **QUIET))
    password = os.environ.get('KPI_DEMO_PASSWORD') or secrets.token_urlsafe(24)

    # ------------------------------------------------------------------ đơn vị
    def unit(name, code, kind, parent=None):
        return quiet['hr.department'].create({
            'name': name, 'unit_code': code, 'company_id': env.company.id, 'parent_id': parent.id if parent else False,
            'unit_type_id': env.ref('edu_hr.unit_type_' + kind).id})

    faculties = [unit('Khoa Cơ khí (demo)', 'KD-CK', 'khoa'), unit('Khoa Công nghệ thông tin (demo)', 'KD-IT', 'khoa'),
                 unit('Khoa Kinh tế (demo)', 'KD-KT', 'khoa')]
    subjects = {faculty.id: [unit('Bộ môn %s %d (demo)' % (faculty.unit_code[3:], i), '%s-BM%d' % (faculty.unit_code, i), 'bo_mon', faculty)
                             for i in (1, 2)] for faculty in faculties}
    all_subjects = [subject for faculty in faculties for subject in subjects[faculty.id]]

    # ------------------------------------------------------------------ nhân sự và tài khoản
    group_user = env.ref('base.group_user').id
    group_lecturer = env.ref('edu_hr.group_edu_hr_lecturer').id
    group_staff = env.ref('edu_hr.group_edu_hr_staff').id

    def user(login, groups, name):
        return quiet['res.users'].create({
            'name': name, 'login': '%s@%s' % (login, DOMAIN), 'email': '%s@%s' % (login, DOMAIN), 'password': password,
            'group_ids': [(6, 0, [group_user, *groups])]})

    admin = user('kd_admin', [env.ref('base.group_system').id, env.ref('edu_hr.group_edu_hr_manager').id], 'Admin Demo KPI')
    employees = env['hr.employee']
    lecturers, staff = [], []
    for index in range(1, 65):
        subject = all_subjects[(index - 1) % len(all_subjects)]
        is_staff = index % 8 == 0 or index > 56            # 8 chuyên viên; vài người cả hai nhóm
        is_lecturer = index <= 56
        employee = quiet['hr.employee'].create({
            'name': person_name(index), 'staff_code': 'KD-%03d' % index, 'is_lecturer': is_lecturer, 'is_staff': is_staff,
            'work_email': 'kd%03d@%s' % (index, DOMAIN),
            'department_id': (subject if is_lecturer else subject.parent_id).id})
        employees |= employee
        (lecturers if is_lecturer else staff).append(employee)
    heads, deputies = {}, {}
    Grant = quiet['edu.hr.scope.grant']
    for faculty, lecturer in zip(faculties, lecturers[:3]):
        account = user('kd_head_%s' % faculty.unit_code[3:].lower(), [group_lecturer], 'Trưởng %s' % faculty.name)
        lecturer.user_id = account
        Grant.create({'user_id': account.id, 'role': 'head_faculty', 'department_id': faculty.id})
        heads[faculty.id] = account
    deputy_account = user('kd_deputy', [group_lecturer], 'Phó bộ môn Demo')
    lecturers[3].user_id = deputy_account
    Grant.create({'user_id': deputy_account.id, 'role': 'deputy_subject', 'department_id': lecturers[3].department_id.id})
    rector = user('kd_rector', [], 'Hiệu trưởng Demo')
    Grant.create({'user_id': rector.id, 'role': 'rector'})
    for number, lecturer in enumerate(lecturers[4:12], 1):
        lecturer.user_id = user('kd_giangvien%02d' % number, [group_lecturer] + ([group_staff] if lecturer.is_staff else []),
                                'Giảng viên Demo %02d' % number)

    # ------------------------------------------------------------------ NCKH
    as_admin = env(user=admin.id, context=dict(env.context, **QUIET))
    years = {}
    for label, start in (('2024-2025', 2024), ('2025-2026', 2025), ('2026-2027', 2026)):
        years[label] = as_admin['edu.hr.academic.year'].create({
            'name': '%s (demo)' % label, 'date_start': date(start, 8, 22), 'date_end': date(start + 1, 7, 15)})
    activities = []
    for method in ('main_shared', 'equal', 'each_full'):
        found = as_admin['edu.hr.research.activity'].search(
            [('split_method', '=', method), ('standard_hours', '>', 0)], limit=3)
        activities += list(found)
    if not activities:
        raise SystemExit('Danh mục loại hoạt động NCKH trống: cần dữ liệu của edu_hr_research.')

    def record(year, index, people, state='approved'):
        activity = activities[index % len(activities)]
        parts = [(emp, 'main' if pos == 0 else 'member') for pos, emp in enumerate(people)]
        rec = as_admin['edu.hr.research.record'].create({
            'year_id': year.id, 'activity_id': activity.id, 'name': 'Công trình demo %s-%02d' % (year.name[:9], index),
            'quantity': 1.0, 'total_people': len(people), 'declarant_id': people[0].id,
            'participant_ids': [(0, 0, {'employee_id': emp.id, 'role': role}) for emp, role in parts]})
        if state in ('submitted', 'returned', 'approved'):
            rec.action_submit()
        if state == 'returned':
            rec._do_return('Thiếu minh chứng, bổ sung và gửi lại')
        if state == 'approved':
            rec.action_approve()
        return rec

    made = {'approved': 0, 'submitted': 0, 'returned': 0, 'draft': 0}
    for label, year in years.items():
        for index in range(1, 29):
            who = [lecturers[(index * 3 + k * 7) % len(lecturers)] for k in range(1 + index % 3)]
            who = list(dict.fromkeys(who))
            state = 'approved'
            if label == '2025-2026' and index % 9 == 0:
                state = 'submitted'
            elif label == '2025-2026' and index % 11 == 0:
                state = 'returned'
            elif label == '2026-2027' and index % 4 == 0:
                state = 'draft'
            try:
                with env.cr.savepoint():
                    record(year, index, who, state)
                made[state] += 1
            except Exception as exc:                    # ví dụ loại hoạt động đòi trường bổ sung: bỏ qua, không dừng seed
                print('  bỏ qua công trình %s-%02d: %s' % (label, index, str(exc).splitlines()[0][:80]))

    # ------------------------------------------------------------------ KPI: bộ tiêu chí (chỉ do script này tạo)
    Template = as_admin['edu.hr.kpi.template']

    def template(name, group, rows, bands):
        bands_cmd = [(0, 0, {'name': label, 'score_from': low, 'score_to': high})
                     for label, low, high in (('Xuất sắc', 90, 100), ('Tốt', 80, 89.99), ('Đạt', 50, 79.99),
                                              ('Chưa đạt', 0, 49.99))] if bands else []
        rec = Template.create({
            'name': name, 'staff_group': group, 'band_ids': bands_cmd,
            'criterion_ids': [(0, 0, {'code': code, 'name': title, 'weight': weight, 'measure': measure, 'target': target,
                                       'source': source, 'uom': '', 'sequence': 10 * index})
                              for index, (code, title, weight, measure, target, source) in enumerate(rows, 1)]})
        rec.action_publish()
        return rec

    tpl_lecturer = template('KPI Giảng viên mẫu (demo)', 'lecturer', [
        ('GD', 'Hoàn thành giờ giảng', 30, 'percent', 100.0, 'manual'),
        ('NCKH', 'Giờ NCKH', 30, 'hours', 600.0, 'research_hours'),
        ('HD', 'Hướng dẫn đồ án, đề tài', 20, 'count', 2.0, 'manual'),
        ('KL', 'Chấp hành quy chế', 20, 'pass_fail', 0.0, 'manual')], bands=True)
    tpl_staff = template('KPI Chuyên viên mẫu (demo)', 'staff', [
        ('HT', 'Hoàn thành nhiệm vụ', 70, 'percent', 100.0, 'manual'),
        ('KL', 'Chấp hành quy chế', 30, 'pass_fail', 0.0, 'manual')], bands=False)

    # ------------------------------------------------------------------ KPI: ba kỳ ở các trạng thái khác nhau
    Period = as_admin['edu.hr.kpi.period']
    periods = {label: Period.create({'year_id': year.id, 'name': 'Kỳ KPI %s (demo)' % label}) for label, year in years.items()}

    def fill(sheet, seed):
        """Kết quả giả, ổn định theo `seed`: phần trăm 55–100, hướng dẫn 0–3, chấp hành đa số Đạt."""
        for line in sheet.line_ids.filtered(lambda l: l.source == 'manual'):
            if line.measure == 'percent':
                value = 55 + (seed * 7) % 46
            elif line.measure == 'count':
                value = (seed * 3) % 4
            else:
                value = 0 if seed % 13 == 0 else 1
            line.write({'self_value': value})

    for label in ('2024-2025', '2025-2026'):
        period = periods[label]
        period.action_open()
        sheets = period.sheet_ids.sorted('id')
        for number, sheet in enumerate(sheets):
            fill(sheet, number + 1)
            if label == '2025-2026' and number % 5 == 0:
                continue                                   # còn Đang thực hiện
            sheet.sudo()._do_submit()
            if label == '2025-2026':
                if number % 5 == 1:
                    continue                               # Đã gửi, chờ đơn vị
                if number % 5 == 2:
                    sheet.sudo()._do_return('Số liệu giảng dạy chưa khớp, kiểm tra lại')
                    continue                               # Bị trả lại
            sheet.sudo()._do_evaluate(None, 'Đã đối chiếu số liệu (demo)')
    periods['2024-2025'].action_lock()
    years['2024-2025'].action_lock()

    # ------------------------------------------------------------------ kiểm tra cuối
    assert env['mail.mail'].sudo().search_count([]) == mails_before, 'Không được phát sinh mail.mail'
    print('Đã dựng dữ liệu giả trong %s:' % DB)
    print('  đơn vị: %d khoa, %d bộ môn; nhân sự: %d (giảng viên %d, chuyên viên %d); tài khoản kd_*@%s: %d'
          % (len(faculties), len(all_subjects), len(employees), len(lecturers), len(staff), DOMAIN,
             env['res.users'].sudo().search_count([('login', '=like', 'kd_%@' + DOMAIN)])))
    print('  bản ghi NCKH: %s' % made)
    for label, period in periods.items():
        counts = {}
        for sheet in period.sheet_ids:
            counts[sheet.state] = counts.get(sheet.state, 0) + 1
        print('  kỳ %s: %s; phiếu %s' % (label, period.state, counts))


with Registry(DB).cursor() as cr:
    main(api.Environment(cr, odoo.SUPERUSER_ID, {}))
