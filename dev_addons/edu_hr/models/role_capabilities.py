# -*- coding: utf-8 -*-
"""B3 – Bảng quyền theo vai (ma trận chức năng × vai trò), MỘT nguồn cho giao diện, màn chỉ đọc, tài liệu và test.

Sáu cột: Giảng viên, Chuyên viên (quyền của CHÍNH MÌNH, không cộng gì ngoài Trang cá nhân), Hiệu trưởng/Phó HT, Trưởng/Phó đơn vị,
Thư ký khoa (quyền theo phạm vi, CỘNG THÊM vào quyền của chính mình) và Phụ trách nhân sự (Admin kiêm nhóm Phụ trách).
Các ô của ba vai theo phạm vi KHÔNG gõ tay: được tính từ `_Caps.for_grant` của `scoped_profile` (chính hàm mà máy chủ dùng để
cho phép/từ chối). Các ô còn lại khai báo ở `ROLE_CAPABILITIES`/các hằng bên dưới; test (`tests/test_role_capabilities.py`)
đối chiếu TỪNG Ô với lời gọi thật cả hai chiều và đỏ nếu thêm một dòng mà không viết cách kiểm.

Hai phần: **Document** (hồ sơ và quá trình của nhân sự) và **Technical** (AAA: xác thực, phân quyền, kiểm toán; Sysadmin;
Dashboard), theo ghi chú của thầy hướng dẫn.
"""
from markupsafe import Markup, escape

from odoo import _, api, fields, models
from odoo.exceptions import AccessError

from .scoped_profile import PROCESS_SPECS, _Caps

# (khóa cột, nhãn, loại quyền của `_Caps.for_grant` hoặc None, phạm vi). Thứ tự cột là thứ tự hiển thị.
COLUMNS = (
    ('lecturer', 'Giảng viên', None, None),
    ('staff', 'Chuyên viên', None, None),
    ('school', 'Hiệu trưởng, Phó Hiệu trưởng', 'school', 'school'),
    ('head', 'Trưởng/Phó đơn vị (khoa, viện, bộ môn, phòng, ban, trung tâm…)', 'head', 'main'),
    ('secretary', 'Thư ký khoa', 'secretary', 'main'),
    ('manager', 'Phụ trách nhân sự (Admin kiêm nhóm Phụ trách)', None, None),
)
SCOPED_COLUMNS = tuple(col for col in COLUMNS if col[2])
SELF_COLUMNS = ('lecturer', 'staff')
ALL_KEYS = tuple(col[0] for col in COLUMNS)

SECTIONS = (
    ('document', 'Document – hồ sơ và quá trình'),
    ('technical', 'Technical – hệ thống'),
)
SUBGROUPS = (
    ('profile', 'document', 'Hồ sơ nhân sự (trong phạm vi được giao)'),
    ('process', 'document', 'Quá trình của nhân sự (trong phạm vi được giao)'),
    ('self', 'document', 'Hồ sơ của chính mình (Trang cá nhân)'),
    ('aaa_authn', 'technical', 'AAA – Xác thực (Authentication)'),
    ('aaa_authz', 'technical', 'AAA – Phân quyền (Authorization)'),
    ('aaa_acct', 'technical', 'AAA – Kiểm toán (Accounting)'),
    ('sysadmin', 'technical', 'Sysadmin – thiết lập hệ thống và tài khoản'),
    ('dashboard', 'technical', 'Dashboard'),
)

PROFILE_ROWS = (
    ('summary', 'Xem tóm tắt hồ sơ người khác'),
    ('edit_profile', 'Sửa hồ sơ người khác'),
    ('set_leave', 'Đổi Đang công tác ↔ Tạm nghỉ (có ngày và lý do)'),
    ('delete_profile', 'Xóa mềm hồ sơ'),
    ('end_concurrent', 'Kết thúc kiêm nhiệm'),
)
# Quá trình mà không vai theo phạm vi nào được xem hay sửa (Diễn biến lương và Xếp bậc chỉ bản thân và Phụ trách).
NO_SCOPED_PROCESSES = (('edu.hr.salary.history', 'Diễn biến lương'), ('edu.hr.grade.decision', 'Xếp bậc'))

YES, NO = True, False
MANAGER_PROFILE_TEXT = 'Được (màn hình Nhân sự của Odoo)'
MANAGER_PROCESS_FLAGS = {'read': True, 'create': True, 'update_any': True, 'update_own': True, 'delete_own': True}

# Hàng khai báo tay: khóa → (phân nhóm, nhãn, {cột: (được?, chữ hiển thị)}). Cột không nêu = "Không".
# Mọi ô đều có lời gọi kiểm trong test; ô "Được" và ô "Không" đều được kiểm.
_ALL_OWN = {key: (YES, 'Được') for key in ALL_KEYS}
_MANAGER_ONLY = {'manager': (YES, 'Chỉ Admin kiêm Phụ trách')}
ROLE_CAPABILITIES = {
    'self_read': ('self', 'Xem hồ sơ và các quá trình của chính mình (chỉ đọc; cần nhóm Giảng viên, Chuyên viên hoặc Phụ trách)', _ALL_OWN),
    'self_payslip': ('self', 'Xem bảng lương mẫu (MINH HỌA, chưa có số liệu thật)', _ALL_OWN),
    'self_edit': ('self', 'Tự sửa hồ sơ của mình', {'manager': (YES, 'Được (màn hình Nhân sự của Odoo)')}),
    'aaa_password': ('aaa_authn', 'Đổi mật khẩu của chính mình', _ALL_OWN),
    'matrix': ('aaa_authz', 'Ma trận phân quyền: xem, cấp, kết thúc, hủy vai', _MANAGER_ONLY),
    'resync': ('sysadmin', 'Đồng bộ lại vai trò nhân sự', _MANAGER_ONLY),
    'aaa_audit': ('aaa_acct', 'Xem nhật ký thay đổi hồ sơ (ai sửa gì, khi nào)', {'manager': (YES, 'Được (chỉ đọc)')}),
    'sys_import': ('sysadmin', 'Nhập Excel nhân sự', {'manager': (YES, 'Được')}),
    'sys_catalog': ('sysadmin', 'Quản lý danh mục (chức vụ, VTVL, bậc, tỷ lệ bậc…)', {'manager': (YES, 'Được')}),
    'sys_grant_account': ('sysadmin', 'Cấp tài khoản cho nhân sự', {'manager': (YES, 'Được')}),
    'workspace': ('dashboard', 'Dashboard toàn trường của Phụ trách nhân sự (trong Trang quản lý)', _MANAGER_ONLY),
    'vtvl_stats': ('dashboard', 'Thống kê VTVL và bậc (tab trong dashboard: đã/chưa xác định, theo nhóm, mã, bậc, so với tỷ lệ)', _MANAGER_ONLY),
    'school_dashboard': ('dashboard', 'Dashboard toàn trường của Ban Giám hiệu (số liệu tổng, chỉ đọc)',
                         {'school': (YES, 'Được')}),
    'personal_dashboard': ('dashboard', 'Trang cá nhân (hồ sơ, quá trình, bảng lương mẫu; cần nhóm Giảng viên, Chuyên viên hoặc Phụ trách)', _ALL_OWN),
}


def scoped_caps():
    """{khóa cột: `_Caps`} tính bằng đúng hàm máy chủ dùng để phân quyền."""
    return {key: _Caps.for_grant(kind, coverage, set()) for key, _label, kind, coverage in SCOPED_COLUMNS}


def _flags_text(flags):
    parts = []
    if flags['read']:
        parts.append('Đọc')
    if flags['create']:
        parts.append('Nhập')
    if flags['update_any']:
        parts.append('Sửa mọi bản ghi')
    elif flags['update_own']:
        parts.append('Sửa bản do mình nhập')
    if flags['delete_own']:
        parts.append('Xóa bản do mình nhập')
    return ', '.join(parts)


def _process_cell(caps, model):
    flags = {'read': model in caps.read, 'create': model in caps.create,
             'update_any': model in caps.update_any, 'update_own': model in caps.update_own,
             'delete_own': model in caps.delete_own}
    text = _flags_text(flags)
    return {'allowed': bool(text), 'text': text or 'Không', 'flags': flags}


def _no(flags=False):
    cell = {'allowed': False, 'text': 'Không'}
    if flags:
        cell['flags'] = {name: False for name in ('read', 'create', 'update_any', 'update_own', 'delete_own')}
    return cell


def _row(key, subgroup, label, cells):
    section = next(sec for sub, sec, _label in SUBGROUPS if sub == subgroup)
    return {'key': key, 'label': label, 'subgroup': subgroup, 'section': section, 'group': subgroup, 'cells': cells}


def capability_table():
    caps = scoped_caps()
    rows = []
    for name, label in PROFILE_ROWS:
        cells = {key: _no() for key in SELF_COLUMNS}
        for key in caps:
            allowed = bool(getattr(caps[key], name))
            cells[key] = {'allowed': allowed, 'text': 'Được' if allowed else 'Không'}
        cells['manager'] = {'allowed': True, 'text': MANAGER_PROFILE_TEXT}
        rows.append(_row(name, 'profile', label, cells))
    processes = [(model, label) for model, (label, _spec) in PROCESS_SPECS.items()] + list(NO_SCOPED_PROCESSES)
    for model, label in processes:
        cells = {key: _no(True) for key in SELF_COLUMNS}
        for key in caps:
            cells[key] = _process_cell(caps[key], model) if model in PROCESS_SPECS else _no(True)
        cells['manager'] = {'allowed': True, 'text': _flags_text(MANAGER_PROCESS_FLAGS), 'flags': dict(MANAGER_PROCESS_FLAGS)}
        rows.append(_row(model, 'process', 'Quá trình – %s' % label, cells))
    for key, (subgroup, label, given) in ROLE_CAPABILITIES.items():
        cells = {col: ({'allowed': given[col][0], 'text': given[col][1]} if col in given else _no()) for col in ALL_KEYS}
        rows.append(_row(key, subgroup, label, cells))
    order = {sub: index for index, (sub, _sec, _label) in enumerate(SUBGROUPS)}
    rows.sort(key=lambda row: order[row['subgroup']])             # sắp ổn định: giữ thứ tự khai báo trong từng phân nhóm
    columns = [{'key': key, 'label': label, 'scoped': bool(kind)} for key, label, kind, _coverage in COLUMNS]
    return {'columns': columns,
            'sections': [{'key': key, 'label': label} for key, label in SECTIONS],
            'subgroups': [{'key': key, 'section': section, 'label': label} for key, section, label in SUBGROUPS],
            'rows': rows}


def capability_html(table=None):
    """Bảng quyền dạng HTML chỉ đọc (cho màn hình "Bảng quyền theo vai" và để chụp hình báo cáo), sinh từ chính `capability_table()`."""
    table = table or capability_table()
    sections = {item['key']: item['label'] for item in table['sections']}
    head = Markup('').join(Markup('<th scope="col">%s</th>') % col['label'] for col in table['columns'])
    body = []
    for group in table['subgroups']:
        rows = [row for row in table['rows'] if row['subgroup'] == group['key']]
        body.append(Markup('<tr class="table-light"><th colspan="%d" scope="colgroup">%s › %s</th></tr>') % (
            len(table['columns']) + 1, sections[group['section']], group['label']))
        for row in rows:
            cells = Markup('').join(
                Markup('<td class="%s" data-allowed="%s">%s</td>') % (
                    'text-success' if row['cells'][col['key']]['allowed'] else 'text-muted',
                    '1' if row['cells'][col['key']]['allowed'] else '0', row['cells'][col['key']]['text'])
                for col in table['columns'])
            body.append(Markup('<tr data-row="%s"><th scope="row">%s</th>%s</tr>') % (row['key'], row['label'], cells))
    return Markup(
        '<table class="table table-bordered table-sm" data-hook="capability-screen">'
        '<thead><tr><th scope="col">Chức năng</th>%s</tr></thead><tbody>%s</tbody></table>') % (head, Markup('').join(body))


class EduHrCapabilityScreen(models.TransientModel):
    _name = 'edu.hr.capability.screen'
    _description = 'Bảng quyền theo vai (màn hình chỉ đọc)'

    name = fields.Char(default='Bảng quyền theo vai', readonly=True)
    note = fields.Char(readonly=True, default=lambda self: _(
        'Bảng được sinh từ chính các quy tắc máy chủ dùng để phân quyền; vai theo phạm vi cộng thêm vào quyền của chính mình. '
        'Chỉ đọc.'))
    table_html = fields.Html('Bảng quyền', compute='_compute_table_html', sanitize=False, readonly=True)

    @api.depends('name')
    def _compute_table_html(self):
        if not self.env.user._edu_is_hr_admin():
            raise AccessError(_('Chỉ Admin kiêm Phụ trách nhân sự được xem bảng quyền theo vai.'))
        html = capability_html()
        for rec in self:
            rec.table_html = html
