"""Nền dùng chung cho test phân quyền theo phạm vi (Đợt F1)."""
from datetime import timedelta

from odoo.exceptions import AccessError

from .common import EduHrCase

# Giá trị tối thiểu hợp lệ cho từng loại quá trình (đơn vị của Bổ nhiệm do test thêm vào).
MIN_VALUES = {
    'edu.hr.personal.history': {'date_from': '2020-01-01', 'content': 'Nội dung lịch sử'},
    'edu.hr.work.history': {'date_from': '2010-01-01', 'content': 'Cơ quan cũ'},
    'edu.hr.training': {'date_start': '2010-09-01', 'training_level': 'Thạc sĩ'},
    'edu.hr.refresher': {'date_from': '2021-01-01', 'content': 'Bồi dưỡng', 'place': 'Hà Nội'},
    'edu.hr.appointment': {'date_from': '2024-01-01', 'decision_no': 'QĐ-BN-1'},
    'edu.hr.reward': {'date': '2024-05-01', 'reward_type': 'Giấy khen', 'decision_no': 'QĐ-KT-1'},
    'edu.hr.discipline': {'date': '2024-05-01', 'discipline_type': 'Khiển trách', 'decision_no': 'QĐ-KL-1'},
}
UNIT_MODELS = (
    'edu.hr.personal.history', 'edu.hr.work.history', 'edu.hr.training',
    'edu.hr.refresher', 'edu.hr.appointment', 'edu.hr.reward',
)
SCHOOL_MODELS = ('edu.hr.appointment', 'edu.hr.reward', 'edu.hr.discipline')
ALL_PROCESS_MODELS = tuple(MIN_VALUES) + ('edu.hr.salary.history',)


class ScopeCase(EduHrCase):
    """Hai khoa (mỗi khoa một bộ môn), một trung tâm, các tài khoản theo vai và nhân sự mẫu."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.grants = env['edu.hr.scope.grant']
        cls.today = cls.grants._scope_today()
        user_group = env.ref('base.group_user').id
        units = env['hr.department']
        company = env.company.id

        def unit(name, kind, parent=None):
            return units.create({
                'name': name, 'company_id': company, 'unit_type_id': env.ref('edu_hr.unit_type_' + kind).id,
                'parent_id': parent.id if parent else False,
            })

        cls.faculty_a = unit('Khoa A', 'khoa')
        cls.subject_a = unit('Bộ môn A1', 'bo_mon', cls.faculty_a)
        cls.subject_a2 = unit('Bộ môn A2', 'bo_mon', cls.faculty_a)
        cls.faculty_b = unit('Khoa B', 'khoa')
        cls.subject_b = unit('Bộ môn B1', 'bo_mon', cls.faculty_b)
        cls.center = unit('Trung tâm C', 'trung_tam')
        cls.head_a = cls._make_user('f_head_a', [user_group])
        cls.deputy_sa = cls._make_user('f_deputy_sa', [user_group])
        cls.head_b = cls._make_user('f_head_b', [user_group])
        cls.rector = cls._make_user('f_rector', [user_group])
        cls.secretary_user = cls._make_user('f_secretary_a', [user_group])
        cls.grant_head_a = cls.grants.create({
            'user_id': cls.head_a.id, 'role': 'head_faculty', 'department_id': cls.faculty_a.id})
        cls.grant_deputy_sa = cls.grants.create({
            'user_id': cls.deputy_sa.id, 'role': 'deputy_subject', 'department_id': cls.subject_a.id})
        cls.grant_head_b = cls.grants.create({
            'user_id': cls.head_b.id, 'role': 'head_faculty', 'department_id': cls.faculty_b.id})
        cls.grant_rector = cls.grants.create({'user_id': cls.rector.id, 'role': 'rector'})
        employees = env['hr.employee']
        cls.emp_a, cls.emp_a2, cls.emp_b, cls.emp_c, cls.emp_fac_a = employees.create([
            {'name': 'NS A1', 'staff_code': 'F-A1', 'is_lecturer': True, 'department_id': cls.subject_a.id},
            {'name': 'NS A2', 'staff_code': 'F-A2', 'is_lecturer': True, 'department_id': cls.subject_a2.id},
            {'name': 'NS B1', 'staff_code': 'F-B1', 'is_lecturer': True, 'department_id': cls.subject_b.id},
            {'name': 'NS C', 'staff_code': 'F-C', 'is_staff': True, 'department_id': cls.center.id},
            {'name': 'NS Khoa A', 'staff_code': 'F-FA', 'is_staff': True, 'department_id': cls.faculty_a.id},
        ])

    # ------------------------------------------------------------------
    def profiles(self, user):
        return self.env['edu.hr.scoped.profile'].with_user(user)

    def deny(self, func, *args, exc=AccessError, **kwargs):
        """Lời gọi phải bị từ chối bằng `exc` (một lớp lỗi hoặc tuple); savepoint để lỗi không hỏng giao dịch."""
        try:
            with self.env.cr.savepoint():
                func(*args, **kwargs)
        except exc:
            return
        self.fail('Lời gọi lẽ ra phải bị từ chối bằng %s.' % (exc,))

    def values(self, model, **extra):
        return {**MIN_VALUES[model], **extra}

    def make_record(self, model, employee, **extra):
        """Tạo bản ghi quá trình bằng ORM (người tạo là OdooBot, không phải người đang kiểm thử)."""
        return self.env[model].create({'employee_id': employee.id, **self.values(model, **extra)})

    def make_secretary(self, unit=None):
        """Thư ký khoa (tạo muộn để các test khác không phụ thuộc vai mới)."""
        return self.grants.create({
            'user_id': self.secretary_user.id, 'role': 'secretary_faculty',
            'department_id': (unit or self.faculty_a).id,
        })

    def link_account(self, employee, user):
        employee.user_id = user

    def yesterday(self):
        return (self.today - timedelta(days=1)).isoformat()
