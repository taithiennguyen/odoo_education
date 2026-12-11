"""Kiểm tra DB THỬ NGHIỆM sạch (kế hoạch làm sạch, doc 16 mục 9–10): dữ liệu nền, quyền tự cấp theo chức vụ nền,
phiên bản mồ côi, và đếm email khi đi hết luồng NCKH + KPI với máy chủ thư tắt.

  & "C:\\Program Files\\Odoo 19.0.20261102\\python\\python.exe" -I -X utf8 scripts\\check_clean_db.py edu_hr_test_clean

An toàn: chỉ nhận DB tên bắt đầu bằng `edu_hr_test` (từ chối `edu_hr_test_copy` vì là bản sao dữ liệu thật). Script GHI vào DB thử
(tạo đơn vị, nhân sự, tài khoản, quyết định, năm học, kỳ có hậu tố "(kiểm)" hoặc tiền tố `CK-`/`chk_`); không dùng cho DB khác.
Không in mật khẩu; tài khoản tạo với mật khẩu ngẫu nhiên, địa chỉ `@example.invalid`. Không gọi cron.
"""
import os
import secrets
import sys
from datetime import date

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'
if len(sys.argv) != 2:
    raise SystemExit('Cách dùng: check_clean_db.py <tên DB bắt đầu bằng edu_hr_test>')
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
    '--logfile', os.path.join(os.environ['TEMP'], 'edu_hr_test', 'check_clean_db.log'),
])
from odoo.modules.registry import Registry  # noqa: E402

QUIET = dict(tracking_disable=True, mail_notrack=True, mail_create_nolog=True, mail_create_nosubscribe=True,
             no_reset_password=True)
DOMAIN = 'example.invalid'
RESULTS = []
START = {}


def report(name, ok, detail=''):
    RESULTS.append((name, ok, detail))
    print('%s  %s%s' % ('ĐẠT ' if ok else 'LỖI ', name, (' — ' + detail) if detail else ''))


def main(env):
    from odoo.addons.edu_hr.dates import bangkok_today
    today = bangkok_today(env)
    cr = env.cr
    START['mail.mail'] = env['mail.mail'].sudo().search_count([])
    print('  (mail.mail có sẵn lúc bắt đầu: %d — thư bảo mật của Odoo khi đổi tên đăng nhập/mật khẩu quản trị, không do module edu_hr)' % START['mail.mail'])

    # ------------------------------------------------------------------ 0. máy chủ thư và module
    report('Không có máy chủ gửi thư nào trong DB', env['ir.mail_server'].sudo().with_context(active_test=False).search_count([]) == 0)
    states = dict(env['ir.module.module'].sudo().search([('name', 'in', (
        'edu_hr', 'edu_hr_openeducat', 'edu_hr_research', 'edu_hr_kpi', 'openeducat_core', 'openeducat_erp'))]).mapped(lambda m: (m.name, m.state)))
    report('Năm module chính đã cài', all(state == 'installed' for state in states.values()) and len(states) == 6, str(states))
    cr.execute("SELECT count(*) FROM ir_module_module WHERE state='installed'")
    print('  (tổng số module đã cài: %d)' % cr.fetchone()[0])

    # ------------------------------------------------------------------ B. phiên bản mồ côi
    cr.execute('SELECT count(*) FROM hr_version WHERE employee_id IS NULL')
    orphans = cr.fetchone()[0]
    report('Không có hr_version nào employee_id rỗng sau khi cài', orphans == 0, '%d dòng rỗng' % orphans)

    # ------------------------------------------------------------------ dữ liệu nền
    positions = env['edu.hr.position'].search_count([])
    unit_types = env['edu.hr.unit.type'].search_count([])
    activities = env['edu.hr.research.activity'].search_count([])
    groups = env['edu.hr.research.group'].search_count([])
    report('Dữ liệu nền: 14 chức vụ, 10 loại đơn vị', positions == 14 and unit_types == 10, '%d chức vụ, %d loại đơn vị' % (positions, unit_types))
    report('Dữ liệu nền NCKH: 103 loại hoạt động', activities == 103, '%d loại hoạt động, %d nhóm' % (activities, groups))
    crons = env['ir.cron'].sudo().search([('cron_name', 'ilike', 'Nhân sự')])
    report('Ba cron nhân sự có mặt và đang bật', len(crons) == 3 and all(crons.mapped('active')), ', '.join(crons.mapped('cron_name')))

    # ------------------------------------------------------------------ dựng người dùng và đơn vị kiểm
    password = secrets.token_urlsafe(24)
    group_user = env.ref('base.group_user').id
    quiet = env(context=dict(env.context, **QUIET))

    def user(login, groups=()):
        return quiet['res.users'].create({
            'name': login, 'login': '%s@%s' % (login, DOMAIN), 'email': '%s@%s' % (login, DOMAIN), 'password': password,
            'group_ids': [(6, 0, [group_user, *groups])]})

    admin = user('chk_admin', [env.ref('base.group_system').id, env.ref('edu_hr.group_edu_hr_manager').id])

    def unit(name, code, kind, parent=None):
        return quiet['hr.department'].create({
            'name': name, 'unit_code': code, 'company_id': env.company.id, 'parent_id': parent.id if parent else False,
            'unit_type_id': env.ref('edu_hr.unit_type_' + kind).id})

    faculty = unit('Khoa kiểm', 'CK-KHOA', 'khoa')
    subject = unit('Bộ môn kiểm', 'CK-BM', 'bo_mon', faculty)
    center = unit('Trung tâm kiểm', 'CK-TT', 'trung_tam')
    office = unit('Phòng kiểm', 'CK-PH', 'phong')
    institute = unit('Viện kiểm', 'CK-VIEN', 'vien')
    unit_for = {'khoa': faculty, 'bo_mon': subject, 'trung_tam': center, 'phong': office, 'vien': institute}
    counter = [0]

    def person(login_prefix, department, lecturer=True, with_user=True, groups=()):
        counter[0] += 1
        account = user('%s_%02d' % (login_prefix, counter[0]), groups) if with_user else False
        return quiet['hr.employee'].create({
            'name': 'Nhân sự kiểm %02d' % counter[0], 'staff_code': 'CK-%03d' % counter[0], 'is_lecturer': lecturer,
            'is_staff': not lecturer, 'work_email': 'ck%03d@%s' % (counter[0], DOMAIN),
            'department_id': department.id, 'user_id': account.id if account else False})

    # ------------------------------------------------------------------ A. quyền tự cấp theo chức vụ nền
    as_admin = env(user=admin.id)
    mails_a = {m: env[m].sudo().search_count([]) for m in ('mail.mail', 'mail.notification')}
    cases = [
        ('position_giam_doc_trung_tam', 'trung_tam', 'head_center'), ('position_pho_giam_doc_trung_tam', 'trung_tam', 'deputy_center'),
        ('position_truong_bo_mon', 'bo_mon', 'head_subject'), ('position_pho_bo_mon', 'bo_mon', 'deputy_subject'),
        ('position_truong_khoa', 'khoa', 'head_faculty'), ('position_pho_khoa', 'khoa', 'deputy_faculty'),
        ('position_thu_ky_khoa', 'khoa', 'secretary_faculty'), ('position_truong_phong', 'phong', 'head_office'),
        ('position_pho_phong', 'phong', 'deputy_office'), ('position_vien_truong', 'vien', 'head_institute'),
        ('position_vien_pho', 'vien', 'deputy_institute'), ('position_hieu_truong', None, 'rector'),
        ('position_pho_hieu_truong', None, 'vice_rector'), ('position_khong', 'khoa', None),
    ]
    Transfer = as_admin['edu.hr.transfer']
    for number, (xmlid, unit_key, role) in enumerate(cases, 1):
        employee = person('chk_cv', unit_for.get(unit_key) or faculty, groups=[env.ref('edu_hr.group_edu_hr_lecturer').id])
        transfer = Transfer.create({
            'employee_id': employee.id, 'transfer_type': 'position', 'effective_date': today,
            'position_to_id': env.ref('edu_hr.' + xmlid).id,
            'department_to': unit_for[unit_key].id if unit_key else False, 'decision_no': 'CK-%02d' % number})
        transfer.action_confirm()
        Transfer._cron_apply_due_transfers()
        grants = env['edu.hr.scope.grant'].sudo().with_context(active_test=False).search([('user_id', '=', employee.user_id.id)])
        if role is None:
            ok = transfer.state == 'applied' and not grants
            detail = 'không cấp quyền (đúng)' if ok else 'state=%s, quyền=%s' % (transfer.state, grants.mapped('role'))
        else:
            ok = (transfer.state == 'applied' and len(grants) == 1 and grants.role == role
                  and (grants.department_id == unit_for[unit_key] if unit_key else not grants.department_id))
            detail = 'quyền %s%s' % (grants.mapped('role'), (' tại ' + grants.department_id.name) if grants.department_id else ' toàn trường')
        report('Chức vụ nền %s → %s' % (env.ref('edu_hr.' + xmlid).name, role or 'không cấp'), ok, detail)
    mail_delta = {m: env[m].sudo().search_count([]) - mails_a[m] for m in mails_a}
    report('Cấp quyền tự động không sinh mail.mail / mail.notification', not any(mail_delta.values()), str(mail_delta))

    # ------------------------------------------------------------------ C. không phát sinh email khi đi hết luồng NCKH và KPI
    # Dùng NGỮ CẢNH MẶC ĐỊNH (không tắt theo dõi, không tắt thông báo) để thử đúng đường người dùng đi.
    def counts():
        return {m: env[m].sudo().search_count([]) for m in ('mail.mail', 'mail.notification', 'mail.message', 'mail.activity',
                                                              'mail.tracking.value', 'mail.followers')}

    group_lecturer = env.ref('edu_hr.group_edu_hr_lecturer').id
    head_person = person('chk_head', faculty, groups=[group_lecturer])
    quiet['edu.hr.scope.grant'].create({'user_id': head_person.user_id.id, 'role': 'head_faculty', 'department_id': faculty.id})
    people = [person('chk_gv', subject, groups=[group_lecturer]) for _ in range(3)]
    env.flush_all()
    before = counts()

    year = as_admin['edu.hr.academic.year'].create({
        'name': '2031-2032 (kiểm)', 'date_start': date(2031, 8, 22), 'date_end': date(2032, 7, 15)})
    activity = as_admin['edu.hr.research.activity'].search([('standard_hours', '>', 0)], limit=1)
    records = []
    for index, employee in enumerate(people):
        record = as_admin['edu.hr.research.record'].create({
            'year_id': year.id, 'activity_id': activity.id, 'name': 'Công trình kiểm %d' % index, 'quantity': 1.0,
            'total_people': 1, 'declarant_id': employee.id,
            'participant_ids': [(0, 0, {'employee_id': employee.id, 'role': 'main'})]})
        record.action_submit()
        if index == 1:
            record._do_return('Thiếu minh chứng, bổ sung và gửi lại')
            record.action_submit()
        record.action_approve()
        records.append(record)
    template = as_admin['edu.hr.kpi.template'].create({
        'name': 'KPI kiểm (kiểm)', 'staff_group': 'lecturer',
        'band_ids': [(0, 0, {'name': n, 'score_from': a, 'score_to': b}) for n, a, b in
                     (('Tốt', 80, 100), ('Đạt', 50, 79.99), ('Chưa đạt', 0, 49.99))],
        'criterion_ids': [
            (0, 0, {'code': 'NCKH', 'name': 'Giờ NCKH', 'weight': 50, 'measure': 'hours', 'target': 100.0,
                    'source': 'research_hours', 'uom': '', 'sequence': 10}),
            (0, 0, {'code': 'HT', 'name': 'Hoàn thành nhiệm vụ', 'weight': 50, 'measure': 'percent', 'target': 100.0,
                    'source': 'manual', 'uom': '', 'sequence': 20})]})
    template.action_publish()
    period = as_admin['edu.hr.kpi.period'].create({'year_id': year.id, 'name': 'Kỳ KPI kiểm'})
    period.action_open()
    service = env['edu.hr.kpi.service']
    for index, employee in enumerate(people):
        sheet = period.sheet_ids.filtered(lambda s, e=employee: s.employee_id == e)
        detail = service.with_user(employee.user_id).get_sheet(sheet.id)
        by_code = {line['code']: line['id'] for line in detail['lines']}
        service.with_user(employee.user_id).save_self(sheet.id, [{'line_id': by_code['HT'], 'value': 80 + index}])
        service.with_user(employee.user_id).submit_sheet(sheet.id)
        head = head_person.user_id
        if index == 1:
            service.with_user(head).return_sheet(sheet.id, 'Số liệu chưa khớp, kiểm tra lại')
            service.with_user(employee.user_id).submit_sheet(sheet.id)
        detail = service.with_user(head).get_sheet(sheet.id)
        by_code = {line['code']: line['id'] for line in detail['lines']}
        service.with_user(head).evaluate_sheet(sheet.id, [{'line_id': by_code['HT'], 'value': 80 + index}], 'Nhận xét kiểm')
    year.action_lock()
    period.action_lock()
    template.action_retire()           # trả chỗ cho bộ tiêu chí khác (seed_kpi_demo.py chạy sau script này)
    env.flush_all()
    after = counts()
    delta = {m: after[m] - before[m] for m in after}
    states = sorted(set(period.sheet_ids.mapped('state')))
    report('Luồng NCKH + KPI đi hết (3 công trình, 3 phiếu, 1 lần trả lại mỗi loại, khóa năm và kỳ)', states == ['locked'] and period.state == 'locked',
           'phiếu %s, kỳ %s' % (states, period.state))
    report('Luồng NCKH + KPI không sinh mail.mail và mail.notification', delta['mail.mail'] == 0 and delta['mail.notification'] == 0,
           'chênh lệch: ' + ', '.join('%s %+d' % item for item in delta.items()))

    # ------------------------------------------------------------------ chuẩn bị cho tour giao diện: kỳ nháp để đổi tên
    draft = as_admin['edu.hr.kpi.period'].create({'year_id': as_admin['edu.hr.academic.year'].create({
        'name': '2032-2033 (kiểm)', 'date_start': date(2032, 8, 22), 'date_end': date(2033, 7, 15)}).id, 'name': 'Kỳ nháp kiểm'})
    env.flush_all()
    print('  kỳ nháp để đổi tên bằng giao diện: id=%d' % draft.id)


with Registry(DB).cursor() as cr:
    main(api.Environment(cr, odoo.SUPERUSER_ID, {}))

# Phần đổi tên (theo dõi) chạy ở giao dịch riêng rồi COMMIT, đọc lại ở giao dịch khác: giá trị theo dõi được ghi ở precommit,
# đúng như khi người dùng bấm Lưu (đọc trong cùng giao dịch chưa commit sẽ thấy 0 dòng).
NEW_NAME = 'Kỳ nháp kiểm (đã đổi tên)'
with Registry(DB).cursor() as cr:
    env = api.Environment(cr, odoo.SUPERUSER_ID, {})
    period = env['edu.hr.kpi.period'].search([('name', '=', 'Kỳ nháp kiểm')], limit=1)
    admin = env['res.users'].search([('login', '=', 'chk_admin@%s' % DOMAIN)], limit=1)
    period.with_user(admin).write({'name': NEW_NAME})
    period_id = period.id
with Registry(DB).cursor() as cr:
    env = api.Environment(cr, odoo.SUPERUSER_ID, {})
    values = env['mail.tracking.value'].sudo().search([
        ('mail_message_id.model', '=', 'edu.hr.kpi.period'), ('mail_message_id.res_id', '=', period_id)])
    report('Đổi tên kỳ nháp (ORM, có commit): chatter có dòng thay đổi tên',
           any(v.old_value_char == 'Kỳ nháp kiểm' and v.new_value_char == NEW_NAME for v in values),
           '%d giá trị theo dõi: %s' % (len(values), [(v.field_id.name, v.old_value_char, v.new_value_char) for v in values]))
    mails = env['mail.mail'].sudo().search_count([])
    report('Sau toàn bộ phần kiểm, số mail.mail không đổi so với lúc bắt đầu', mails == START['mail.mail'],
           '%d lúc bắt đầu, %d lúc kết thúc' % (START['mail.mail'], mails))

failed = [item for item in RESULTS if not item[1]]
print('\nTổng: %d kiểm tra, %d lỗi.' % (len(RESULTS), len(failed)))
sys.exit(1 if failed else 0)
