"""Nạp dữ liệu cầu nối OpenEduCat mẫu trên DB THỬ NGHIỆM có openeducat_core.

- Tạo 2 khoa OpenEduCat (K_KT, K_CK) nếu chưa có.
- Tạo 1 bản ghi ánh xạ đơn vị edu_hr ↔ OpenEduCat theo mã (chỉ nếu chưa có).
- Không đồng bộ tự động hai chiều.

  & "...\\python.exe" -I -X utf8 scripts\\seed_dot4_bridge.py edu_hr_test_oe
"""
import os
import sys

SERVER = r'C:\Program Files\Odoo 19.0.20261102\server'
DB = sys.argv[1] if len(sys.argv) > 1 else 'edu_hr_test_oe'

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
    '--logfile', os.path.join(os.environ['TEMP'], 'edu_hr_test', 'seed_dot4.log'),
])
from odoo.modules.registry import Registry  # noqa: E402

with Registry(DB).cursor() as cr:
    env = api.Environment(cr, odoo.SUPERUSER_ID, {})
    env = env(context=dict(env.context, tracking_disable=True, mail_create_nolog=True))

    if not env['ir.module.module'].sudo().search_count(
            [('name', '=', 'edu_hr_openeducat'), ('state', '=', 'installed')]):
        print('[LOI] edu_hr_openeducat chưa cài trên DB này. Cài trước:')
        print('      -i edu_hr_openeducat với -d %s' % DB)
        sys.exit(1)

    created = []

    # 0. Nếu DB trống: tạo đơn vị edu_hr + khoa OpenEduCat mẫu để có dữ liệu nghiệm thu
    if not env['hr.department'].search_count([('unit_code', '!=', False)]):
        for unit_code, name in [
                ('TRUONG', 'Trường'), ('K_KT', 'Khoa Kinh tế'), ('K_CK', 'Khoa Cơ khí')]:
            if not env['hr.department'].search([('unit_code', '=', unit_code)]):
                env['hr.department'].sudo().create({'name': name, 'unit_code': unit_code})
                created.append('hr.department %s' % unit_code)
        for code, name in [('K_KT', 'Khoa Kinh tế'), ('K_CK', 'Khoa Cơ khí')]:
            if not env['op.department'].search([('code', '=', code)]):
                env['op.department'].sudo().create({'name': name, 'code': code})
                created.append('op.department %s' % code)
        # 1 hồ sơ giảng viên mẫu
        if not env['hr.employee'].search([('staff_code', '=', '0760')]):
            k_kt = env['hr.department'].search([('unit_code', '=', 'K_KT')], limit=1)
            emp = env['hr.employee'].sudo().create({
                'name': 'Nguyễn Minh An', 'staff_code': '0760',
                'work_email': '0760@test.local',
                'is_lecturer': True, 'department_id': k_kt.id,
            })
            created.append('hr.employee 0760')

    # 1. Bảng ánh xạ theo mã
    pairs = [('K_KT', 'Khoa Kinh tế'), ('K_CK', 'Khoa Cơ khí'), ('K_DT', 'Khoa Điện tử')]
    op_by_code = {d.code.strip().upper(): d for d in env['op.department'].search([])}
    for unit_code, dept_name in pairs:
        hr_unit = env['hr.department'].with_context(active_test=False).search(
            [('unit_code', '=', unit_code)], limit=1)
        op_dept = op_by_code.get(unit_code)
        if hr_unit and op_dept and not env['edu.hr.dept.map'].search(
                [('hr_department_id', '=', hr_unit.id)]):
            env['edu.hr.dept.map'].sudo().create({
                'hr_department_id': hr_unit.id,
                'op_department_id': op_dept.id,
                'note': 'Ánh xạ mẫu theo mã %s' % unit_code,
            })
            created.append('map %s ↔ %s' % (unit_code, op_dept.name))

    # 2. Liên kết giảng viên: lấy 1 hồ sơ có is_lecturer chưa liên kết
    if not env['op.faculty'].search([('emp_id', '!=', False)], limit=1):
        emp = env['hr.employee'].sudo().search(
            [('is_lecturer', '=', True), ('staff_code', '!=', False), ('active', '=', True)],
            order='staff_code', limit=1)
        if emp and not env['op.faculty'].search([('emp_id', '=', emp.id)]):
            partner = env['res.partner'].create({'name': emp.name})
            env['op.faculty'].sudo().create({
                'partner_id': partner.id,
                'first_name': emp.name.split()[-1],
                'last_name': ' '.join(emp.name.split()[:-1]) or emp.name,
                'gender': 'male', 'birth_date': '1990-01-01',
                'emp_id': emp.id,
            })
            created.append('op.faculty ↔ %s (%s)' % (emp.name, emp.staff_code))

    print('Đã tạo %d liên kết: %s' % (len(created), '; '.join(created) or 'không'))
