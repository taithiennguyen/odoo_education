"""Nền dùng chung cho test bản ghi NCKH (GĐ2): năm học, loại hoạt động mẫu, nhân sự, hàm tạo bản ghi."""
from datetime import date

from odoo import Command
from odoo.addons.edu_hr.tests.scope_common import ScopeCase


class RecordCase(ScopeCase):
    """Dùng lại hai khoa, bộ môn, tài khoản theo vai của edu_hr (ScopeCase) và đồng hồ đóng băng 10/12/2026."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.admin = env.ref('base.user_admin')
        cls.Year = env['edu.hr.academic.year']
        cls.Record = env['edu.hr.research.record']
        cls.Part = env['edu.hr.research.participant']
        cls.service = env['edu.hr.research.service']
        # Năm học đang diễn ra (10/12/2026 thuộc năm học 2026-2027) và một năm học khác để thử khóa.
        cls.year = cls.Year.create({
            'name': '2026-2027', 'date_start': date(2026, 8, 22), 'date_end': date(2027, 7, 15)})
        cls.old_year = cls.Year.create({
            'name': '2025-2026', 'date_start': date(2025, 8, 22), 'date_end': date(2026, 7, 15)})
        cls.group = env['edu.hr.research.group'].create({'name': 'Nhóm thử GĐ2'})
        cls.act_main = cls._activity('Bài báo thử (chính + chung)', 800, 'main_shared', ratio=0.3, main_label='TGC',
                                     member_label='DTG')
        cls.act_equal = cls._activity('Hoạt động chia đều', 300, 'equal')
        cls.act_full = cls._activity('Hoạt động mỗi người đủ giờ', 100, 'each_full', unit='credit')
        cls.act_manual = cls._activity('Hoạt động do BGH duyệt', 0, 'manual')
        cls.act_unset = cls._activity('Hoạt động thiếu giờ chuẩn', 0, 'equal')
        # Nhân sự và tài khoản (nhân sự thường có nhóm Giảng viên/Chuyên viên như tài khoản thật).
        cls.staff_group_ids = [env.ref('edu_hr.group_edu_hr_lecturer').id, env.ref('edu_hr.group_edu_hr_staff').id]
        cls.u_a = cls._make_user('r_staff_a', cls.staff_group_ids)
        cls.u_a2 = cls._make_user('r_staff_a2', cls.staff_group_ids)
        cls.u_b = cls._make_user('r_staff_b', cls.staff_group_ids)
        cls.emp_a.user_id = cls.u_a
        cls.emp_a2.user_id = cls.u_a2
        cls.emp_b.user_id = cls.u_b
        cls.ext = env['hr.employee'].create({
            'name': 'NS A1 thứ hai', 'staff_code': 'F-A1B', 'is_lecturer': True, 'department_id': cls.subject_a.id})

    @classmethod
    def _activity(cls, name, hours, method, ratio=0.0, unit='work', main_label=False, member_label=False):
        return cls.env['edu.hr.research.activity'].create({
            'group_id': cls.group.id, 'name': name, 'standard_hours': hours, 'split_method': method,
            'main_ratio': ratio, 'unit': unit, 'main_label': main_label, 'member_label': member_label,
        })

    def make_record(self, activity=None, declarant=None, parts=None, people=None, quantity=1.0, year=None, user=None,
                    name='Công trình thử', **extra):
        """Tạo bản ghi bằng ORM với tư cách Admin kiêm Phụ trách. `parts` = [(nhân sự, 'main'|'member'), ...]."""
        declarant = declarant or self.emp_a
        parts = [(declarant, 'main')] if parts is None else parts
        return self.Record.with_user(user or self.admin).create(dict({
            'year_id': (year or self.year).id,
            'activity_id': (activity or self.act_main).id,
            'name': name,
            'quantity': quantity,
            'total_people': people or max(len(parts), 1),
            'declarant_id': declarant.id,
            'participant_ids': [Command.create({'employee_id': emp.id, 'role': role}) for emp, role in parts],
        }, **extra))

    def hours(self, record):
        return {part.employee_id: part.counted_hours for part in record.participant_ids}

    def call(self, user, method, *args, **kwargs):
        """Gọi dịch vụ NCKH với tư cách `user` (qua ORM như RPC thật)."""
        return getattr(self.service.with_user(user), method)(*args, **kwargs)

    def denied(self, user, method, *args, exc=None):
        from odoo.exceptions import AccessError
        return self.deny(self.call, user, method, *args, exc=exc or AccessError)
