"""Tạo dữ liệu quá trình mẫu cho Đợt 3 trên DB THỬ NGHIỆM.

- 8 nhóm quá trình cho vài hồ sơ nghiệm thu.
- 1 kiêm nhiệm đang hiệu lực, 1 quyết định điều chuyển tương lai (nháp/xác nhận).

  & "...\\python.exe" -I -X utf8 scripts\\seed_dot3_processes.py [edu_hr_test]
Idempotent: chạy lại không tạo trùng.
"""
import os
import sys

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'
DB = sys.argv[1] if len(sys.argv) > 1 else 'edu_hr_test'

if not DB.startswith('edu_hr_test'):
    raise SystemExit('Chỉ chạy trên DB thử nghiệm (tên bắt đầu bằng edu_hr_test).')

sys.path.insert(0, SERVER)
import odoo  # noqa: E402
from odoo import api  # noqa: E402
from odoo.tools import config  # noqa: E402

config.parse_config([
    '-c', os.path.join(SERVER, 'odoo.conf'),
    '--addons-path', r'%s\odoo\addons,D:\ERP_EDUCATION\dev_addons' % SERVER,
    '-d', DB,
    '--logfile', os.path.join(os.environ['TEMP'], 'edu_hr_test', 'seed_dot3.log'),
])
from odoo.modules.registry import Registry  # noqa: E402

DEMO = {
    '0760': {
        'salary': [('2018-09-01', '01.003', 3.00), ('2022-09-01', '01.003', 3.33)],
        'personal': [(1995, 2001, 'Học phổ thông tại TP.HCM')],
        'prior': [('2012-09-01', '2016-06-30', 'Giảng dạy tại Trường CĐ Kinh tế')],
        'training': [(2007, 2011, 'Đại học'), (2012, 2014, 'Thạc sĩ')],
        'refresher': [('2021-03-01', '2021-03-15', 'Nghiệp vụ sư phạm', 'ĐH Sư phạm TP.HCM', 'CC-2021-08')],
        'appointment': [('QĐ-112/QĐ-UTE', '2023-04-01', 'Phó Trưởng khoa', 0.3, '2023-04-01')],
        'reward': [('QĐ-55/KT', '2023-09-02', 'Chiến sĩ thi đua cấp trường', 'Hoàn thành xuất sắc nhiệm vụ')],
        'discipline': [],
    },
    '0761': {
        'salary': [('2019-01-01', '01.002', 2.67)],
        'personal': [(1997, 2003, 'Học phổ thông tại Đồng Nai')],
        'prior': [],
        'training': [(2009, 2013, 'Đại học'), (2015, 2017, 'Thạc sĩ')],
        'refresher': [('2022-08-01', '2022-08-05', 'Chuyển đổi số trong giảng dạy', 'ĐHQG', 'CC-2022-31')],
        'appointment': [],
        'reward': [('QĐ-77/KT', '2024-09-02', 'Lao động tiên tiến', 'Hoàn thành tốt nhiệm vụ')],
        'discipline': [],
    },
    '0790': {
        'salary': [('2020-05-01', '01.005', 2.34)],
        'personal': [(1998, 2004, 'Học phổ thông tại Bình Dương')],
        'prior': [('2014-07-01', '2018-12-31', 'Chuyên viên tại Sở GD&ĐT')],
        'training': [(2010, 2014, 'Đại học')],
        'refresher': [('2023-05-10', '2023-05-20', 'Kỹ năng hành chính', 'Học viện Hành chính', 'CC-2023-12')],
        'appointment': [('QĐ-09/TR', '2023-01-01', 'Phụ trách Trung tâm', 0.2, '2023-01-01')],
        'reward': [],
        'discipline': [('QĐ-03/KL', '2022-06-01', 'Nhắc nhở', 'Chậm nộp báo cáo')],
    },
}


def has(env, model, domain):
    return env[model].sudo().search_count(domain)


with Registry(DB).cursor() as cr:
    env = api.Environment(cr, odoo.SUPERUSER_ID, {})
    env = env(context=dict(env.context, tracking_disable=True, mail_create_nolog=True))
    created = 0
    for code, data in DEMO.items():
        emp = env['hr.employee'].with_context(active_test=False).sudo().search(
            [('staff_code', '=', code)], limit=1)
        if not emp:
            print('Bỏ qua %s: không có hồ sơ.' % code)
            continue
        for date_from, grade, coeff in data['salary']:
            if not has(env, 'edu.hr.salary.history',
                       [('employee_id', '=', emp.id), ('date_from', '=', date_from)]):
                env['edu.hr.salary.history'].sudo().create({
                    'employee_id': emp.id, 'date_from': date_from,
                    'salary_grade_code': grade, 'coefficient': coeff})
                created += 1
        for y1, y2, content in data['personal']:
            if not has(env, 'edu.hr.personal.history',
                       [('employee_id', '=', emp.id), ('date_from', '=', '%s-01-01' % y1)]):
                # dữ liệu mẫu chỉ biết năm -> ngày ước lượng (từ 01/01 đến 31/12)
                env['edu.hr.personal.history'].sudo().create({
                    'employee_id': emp.id, 'date_from': '%s-01-01' % y1, 'date_to': '%s-12-31' % y2,
                    'date_approx': True, 'content': content})
                created += 1
        for d1, d2, content in data['prior']:
            if not has(env, 'edu.hr.work.history',
                       [('employee_id', '=', emp.id), ('date_from', '=', d1)]):
                env['edu.hr.work.history'].sudo().create({
                    'employee_id': emp.id, 'date_from': d1, 'date_to': d2, 'content': content})
                created += 1
        for y1, y2, level in data['training']:
            if not has(env, 'edu.hr.training',
                       [('employee_id', '=', emp.id), ('date_start', '=', '%s-01-01' % y1)]):
                env['edu.hr.training'].sudo().create({
                    'employee_id': emp.id, 'date_start': '%s-01-01' % y1, 'date_end': '%s-12-31' % y2,
                    'date_approx': True, 'training_level': level})
                created += 1
        for d1, d2, content, place, cert in data['refresher']:
            if not has(env, 'edu.hr.refresher',
                       [('employee_id', '=', emp.id), ('date_from', '=', d1)]):
                env['edu.hr.refresher'].sudo().create({
                    'employee_id': emp.id, 'date_from': d1, 'date_to': d2,
                    'content': content, 'place': place, 'certificate': cert})
                created += 1
        for no, date, title, coeff, enjoy in data['appointment']:
            if not has(env, 'edu.hr.appointment',
                       [('employee_id', '=', emp.id), ('decision_no', '=', no)]):
                env['edu.hr.appointment'].sudo().create({
                    'employee_id': emp.id, 'decision_no': no, 'date': date,
                    'position_title': title, 'allowance_coefficient': coeff,
                    'date_enjoyed': enjoy})
                created += 1
        for no, date, rtype, reason in data['reward']:
            if not has(env, 'edu.hr.reward',
                       [('employee_id', '=', emp.id), ('decision_no', '=', no)]):
                env['edu.hr.reward'].sudo().create({
                    'employee_id': emp.id, 'decision_no': no, 'date': date,
                    'reward_type': rtype, 'reason': reason})
                created += 1
        for no, date, dtype, reason in data['discipline']:
            if not has(env, 'edu.hr.discipline',
                       [('employee_id', '=', emp.id), ('decision_no', '=', no)]):
                env['edu.hr.discipline'].sudo().create({
                    'employee_id': emp.id, 'decision_no': no, 'date': date,
                    'discipline_type': dtype, 'reason': reason})
                created += 1

    # Kiêm nhiệm mẫu: 0760 kiêm nhiệm tại một trung tâm khác đơn vị chính
    emp = env['hr.employee'].sudo().search([('staff_code', '=', '0760')], limit=1)
    if emp:
        other = env['hr.department'].sudo().search(
            [('id', '!=', emp.department_id.id), ('unit_code', '!=', False)], limit=1)
        if other and not has(env, 'edu.hr.concurrent.post',
                             [('employee_id', '=', emp.id), ('department_id', '=', other.id)]):
            env['edu.hr.concurrent.post'].sudo().create({
                'employee_id': emp.id, 'department_id': other.id,
                'position_title': 'Phụ trách câu lạc bộ học thuật',
                'date_from': '2024-09-01', 'decision_no': 'QĐ-KN-01',
                'decision_date': '2024-08-20'})
            created += 1

    # Điều chuyển mẫu: ngày hiệu lực trong tương lai -> KHÔNG đổi công tác hiện tại
    emp = env['hr.employee'].sudo().search([('staff_code', '=', '0761')], limit=1)
    if emp:
        target = env['hr.department'].sudo().search(
            [('id', '!=', emp.department_id.id), ('unit_code', '!=', False)], limit=1)
        if target and not has(env, 'edu.hr.transfer', [('employee_id', '=', emp.id)]):
            trf = env['edu.hr.transfer'].sudo().create({
                'employee_id': emp.id, 'department_to': target.id,
                'effective_date': '2099-01-01', 'decision_no': 'QĐ-DC-01',
                'decision_date': '2026-11-01',
                'note': 'Quyết định mẫu, hiệu lực tương lai (chưa áp dụng).'})
            trf.action_confirm()
            created += 1

    print('Đã tạo %d dòng dữ liệu quá trình mẫu.' % created)
