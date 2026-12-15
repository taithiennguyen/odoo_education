# -*- coding: utf-8 -*-
"""B3 – Bảng quyền theo vai (ma trận chức năng × vai trò), MỘT nguồn cho giao diện, tài liệu và test.

Các ô của ba vai theo phạm vi KHÔNG gõ tay: được tính từ `_Caps.for_grant` của `scoped_profile` (chính hàm mà máy chủ dùng để
cho phép/từ chối), nên bảng không thể lệch với hành vi thật. Test (`tests/test_role_capabilities.py`) đối chiếu từng ô với lời
gọi thật cả hai chiều. Phụ trách nhân sự (Admin kiêm nhóm Phụ trách) và nhân sự thường được mô tả ở khối "chức năng quản trị".
"""
from .scoped_profile import PROCESS_SPECS, _Caps

# (khóa cột, nhãn, loại quyền của `_Caps.for_grant`, phạm vi)
SCOPED_COLUMNS = (
    ('school', 'Hiệu trưởng, Phó Hiệu trưởng', 'school', 'school'),
    ('head', 'Trưởng/Phó đơn vị (khoa, viện, bộ môn, phòng, ban, trung tâm…)', 'head', 'main'),
    ('secretary', 'Thư ký khoa', 'secretary', 'main'),
)
PROFILE_ROWS = (
    ('summary', 'Xem tóm tắt hồ sơ trong phạm vi'),
    ('edit_profile', 'Sửa hồ sơ'),
    ('set_leave', 'Đổi Đang công tác ↔ Tạm nghỉ (có ngày và lý do)'),
    ('delete_profile', 'Xóa mềm hồ sơ'),
    ('end_concurrent', 'Kết thúc kiêm nhiệm'),
)
# Chức năng chỉ Admin kiêm Phụ trách làm được (không vai theo phạm vi nào có), kiểm bằng test riêng.
ADMIN_ROWS = (
    ('matrix', 'Ma trận phân quyền: xem, cấp, kết thúc, hủy vai'),
    ('workspace', 'Dashboard toàn trường (vai Phụ trách trong Trang quản lý)'),
    ('resync', 'Đồng bộ lại vai trò nhân sự'),
)
# Không vai theo phạm vi nào được xem hay sửa các quá trình này (Diễn biến lương chỉ bản thân và Phụ trách).
NO_SCOPED_PROCESSES = (('edu.hr.salary.history', 'Diễn biến lương'),)


def scoped_caps():
    """{khóa cột: `_Caps`} tính bằng đúng hàm máy chủ dùng để phân quyền."""
    return {key: _Caps.for_grant(kind, coverage, set()) for key, _label, kind, coverage in SCOPED_COLUMNS}


def _process_cell(caps, model):
    flags = {'read': model in caps.read, 'create': model in caps.create,
             'update_any': model in caps.update_any, 'update_own': model in caps.update_own,
             'delete_own': model in caps.delete_own}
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
    return {'allowed': bool(parts), 'text': ', '.join(parts) or 'Không', 'flags': flags}


def capability_table():
    caps = scoped_caps()
    columns = [{'key': key, 'label': label} for key, label, _kind, _coverage in SCOPED_COLUMNS]
    rows = []
    for name, label in PROFILE_ROWS:
        cells = {key: {'allowed': bool(getattr(caps[key], name)), 'text': 'Được' if getattr(caps[key], name) else 'Không'}
                 for key in caps}
        rows.append({'key': name, 'label': label, 'cells': cells, 'group': 'profile'})
    for model, (label, _spec) in PROCESS_SPECS.items():
        rows.append({'key': model, 'label': 'Quá trình – %s' % label, 'group': 'process',
                     'cells': {key: _process_cell(caps[key], model) for key in caps}})
    for model, label in NO_SCOPED_PROCESSES:
        rows.append({'key': model, 'label': 'Quá trình – %s' % label, 'group': 'process',
                     'cells': {key: {'allowed': False, 'text': 'Không', 'flags': {}} for key in caps}})
    admin = [{'key': name, 'label': label,
              'cells': {key: {'allowed': False, 'text': 'Không'} for key in caps},
              'manager': {'allowed': True, 'text': 'Chỉ Admin kiêm Phụ trách'}} for name, label in ADMIN_ROWS]
    return {'columns': columns, 'rows': rows, 'admin_rows': admin}
