"""Nền dùng chung cho test dashboard nhân sự (Đợt G): bộ dữ liệu cố định, số liệu mong đợi đã tính tay.

Đơn vị (từ `ScopeCase`): Khoa A (Bộ môn A1, Bộ môn A2), Khoa B (Bộ môn B1), Trung tâm C.
Hồ sơ tính (có mã, chưa xóa mềm) — 11 hồ sơ đang dùng + 2 đã nghỉ:
  Khoa A: emp_fac_a (chuyên viên)                                     -> 1
  A1: emp_a (GV), g_a1_both (cả hai, kiêm nhiệm tại B1), g_a1_leave (GV, Tạm nghỉ)   -> 3
  A2: emp_a2 (GV), g_noclass (chưa có loại)                            -> 2
  B1: emp_b (GV), g_b1_staff (CV)                                      -> 2
  Trung tâm C: emp_c (CV)                                              -> 1
  Chưa có đơn vị: g_none1 (GV), g_none2 (CV)                           -> 2
  Đã nghỉ: g_a1_gone (A1, nghỉ việc), g_b_gone (B1, nghỉ hưu)
  Không tính: g_a1_deleted (xóa mềm), g_nocode (không mã)
"""
from datetime import datetime, time, timedelta

from .attachment_common import make_file
from .common import FROZEN_DATETIME
from .scope_common import ScopeCase

MONEY_WORDS = ('identification', 'tax', 'bank', 'health', 'private', 'salary', 'wage', 'coefficient',
               'birthday', 'phone', 'email', 'address', 'barcode', 'password', 'pin')


def walk(obj, keys=None, values=None):
    """Thu mọi khóa và mọi giá trị chuỗi trong một payload lồng nhau."""
    keys = set() if keys is None else keys
    values = [] if values is None else values
    if isinstance(obj, dict):
        for key, value in obj.items():
            keys.add(str(key))
            walk(value, keys, values)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            walk(item, keys, values)
    elif isinstance(obj, str):
        values.append(obj)
    return keys, values


def period(kind='last30', **extra):
    return dict(kind=kind, **extra)


class DashboardCase(ScopeCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.cr = env.cr
        # Đợt I3: "Phụ trách nhân sự" = quản trị hệ thống kiêm nhóm Phụ trách. `cls.manager` (chỉ có nhóm) KHÔNG còn mở được
        # dashboard; mọi test cần người xem toàn trường dùng `cls.hr_admin`.
        cls.hr_admin = cls._make_user('hr_admin_dash', [
            env.ref('edu_hr.group_edu_hr_manager').id, env.ref('base.group_system').id])
        Emp = env['hr.employee']
        admin = env.ref('base.user_admin')
        today = cls.today

        def emp(name, code, unit, **values):
            return Emp.create({
                'name': name, 'staff_code': code, 'department_id': unit.id if unit else False, **values})

        cls.g_a1_both = emp('G A1 Cả hai', 'G-A1B', cls.subject_a, is_lecturer=True, is_staff=True)
        cls.g_a1_leave = emp('G A1 Tạm nghỉ', 'G-A1L', cls.subject_a, is_lecturer=True)
        cls.g_b1_staff = emp('G B1 Chuyên viên', 'G-B1S', cls.subject_b, is_staff=True)
        cls.g_none1 = emp('G Chưa đơn vị 1', 'G-N1', None, is_lecturer=True)
        cls.g_none2 = emp('G Chưa đơn vị 2', 'G-N2', None, is_staff=True)
        cls.g_noclass = emp('G A2 Chưa loại', 'G-A2N', cls.subject_a2, is_lecturer=True)
        cls.g_a1_gone = emp('G A1 Nghỉ việc', 'G-A1G', cls.subject_a, is_lecturer=True)
        cls.g_b_gone = emp('G B1 Nghỉ hưu', 'G-B1G', cls.subject_b, is_lecturer=True)
        cls.g_a1_deleted = emp('G A1 Đã xóa mềm', 'G-A1D', cls.subject_a, is_lecturer=True)
        cls.g_nocode = Emp.create({'name': 'G Không mã', 'department_id': cls.subject_a.id, 'is_lecturer': True})

        cls.position = env['edu.hr.position'].create({'name': 'Trưởng bộ môn G'})
        # ---- kiêm nhiệm: đang chạy (g_a1_both tại B1), đã kết thúc (emp_b), chờ hiệu lực (emp_a2)
        Post = env['edu.hr.concurrent.post']
        vals = {'position_id': cls.position.id, 'decision_no': 'QĐ-G-KN'}
        Post.create({'employee_id': cls.g_a1_both.id, 'department_id': cls.subject_b.id,
                     'date_from': today - timedelta(days=1), **vals})
        Post.create({'employee_id': cls.emp_b.id, 'department_id': cls.center.id,
                     'date_from': today - timedelta(days=20), 'date_to': today - timedelta(days=1), **vals})
        Post.create({'employee_id': cls.emp_a2.id, 'department_id': cls.center.id,
                     'date_from': today + timedelta(days=5), **vals})

        # ---- điều chuyển (tạo Nháp rồi đặt trạng thái bằng SQL: chỉ dựng hình dạng dữ liệu)
        Transfer = env['edu.hr.transfer']

        def transfer(employee, days, state, kind='unit', **values):
            record = Transfer.create({
                'employee_id': employee.id, 'effective_date': today + timedelta(days=days),
                'decision_no': 'QĐ-G-DC', 'transfer_type': kind, **values})
            cls.cr.execute("UPDATE edu_hr_transfer SET state = %s WHERE id = %s", [state, record.id])
            return record

        transfer(cls.g_b1_staff, -2, 'applied', department_from=cls.center.id, department_to=cls.subject_b.id)
        transfer(cls.emp_a, -20, 'applied', 'position', position_to_id=cls.position.id)
        transfer(cls.emp_a, -40, 'applied', department_to=cls.subject_a.id)         # ngoài kỳ
        transfer(cls.emp_c, 20, 'draft', department_to=cls.subject_b.id)
        transfer(cls.emp_c, 21, 'cancelled', department_to=cls.subject_b.id)
        transfer(cls.emp_c, 22, 'confirmed', department_to=cls.subject_b.id)
        transfer(cls.emp_c, 23, 'superseded', department_to=cls.subject_b.id)

        # ---- nghỉ việc / hưu: quyết định + hồ sơ lưu trữ; một quyết định Nháp bị bỏ qua
        Departure = env['edu.hr.departure'].with_user(admin)

        def departure(employee, kind, days, state):
            record = Departure.create({
                'employee_id': employee.id, 'departure_type': kind,
                'effective_date': today + timedelta(days=days), 'reason': 'Thử dashboard'})
            cls.cr.execute("UPDATE edu_hr_departure SET state = %s WHERE id = %s", [state, record.id])

        departure(cls.g_a1_gone, 'resigned', -7, 'applied')
        departure(cls.g_b_gone, 'retired', -1, 'applied')
        departure(cls.emp_c, 'resigned', 30, 'draft')
        for employee, status, days in ((cls.g_a1_gone, 'resigned', -7), (cls.g_b_gone, 'retired', -1)):
            cls.cr.execute(
                "UPDATE hr_employee SET active = false, work_status = %s, work_status_date = %s, "
                "work_status_reason = 'Thử' WHERE id = %s", [status, today + timedelta(days=days), employee.id])
        cls.cr.execute("UPDATE hr_employee SET active = false, deleted_at = %s WHERE id = %s",
                       [FROZEN_DATETIME, cls.g_a1_deleted.id])
        # ORM không cho hồ sơ không có loại nhân sự: dựng bằng SQL như dữ liệu cũ để kiểm nhóm "Chưa có loại"
        cls.cr.execute("UPDATE hr_employee SET is_lecturer = false, is_staff = false, staff_role = NULL WHERE id = %s",
                       [cls.g_noclass.id])
        cls.cr.execute("UPDATE hr_employee SET work_status = 'on_leave', work_status_date = %s, "
                       "work_status_reason = 'Thử' WHERE id = %s", [today - timedelta(days=4), cls.g_a1_leave.id])

        # ---- lịch sử trạng thái
        Log = env['edu.hr.status.log']
        Log.create({'employee_id': cls.g_a1_leave.id, 'status_from': 'active', 'status_to': 'on_leave',
                    'effective_date': today - timedelta(days=4), 'reason': 'Thử'})
        cls.log_fallback = Log.create({'employee_id': cls.emp_b.id, 'status_from': 'on_leave',
                                       'status_to': 'active', 'reason': 'Thử'})      # thiếu ngày hiệu lực
        cls.cr.execute("UPDATE edu_hr_status_log SET create_date = %s WHERE id = %s",
                       [cls.utc(today - timedelta(days=2), time(12, 0)), cls.log_fallback.id])
        Log.create({'employee_id': cls.emp_c.id, 'status_from': 'active', 'status_to': 'on_leave',
                    'effective_date': today - timedelta(days=50), 'reason': 'Thử'})       # ngoài kỳ
        Log.create({'employee_id': cls.g_b_gone.id, 'status_from': 'active', 'status_to': 'retired',
                    'effective_date': today - timedelta(days=1), 'reason': 'Thử'})        # không đếm trùng với quyết định
        Log.create({'employee_id': cls.g_a1_gone.id, 'status_from': 'active', 'status_to': 'resigned',
                    'effective_date': today - timedelta(days=7), 'reason': 'Thử'})

        # ---- khen thưởng, kỷ luật
        cls.r1 = make_file(env, 'edu.hr.reward', cls.emp_a, 'G-R1', date=today - timedelta(days=3),
                           reward_type='Giấy khen Hiệu trưởng', decision_no='KT-1')
        env['edu.hr.reward'].create({'employee_id': cls.emp_b.id, 'date': today - timedelta(days=10),
                                     'reward_type': 'Bằng khen', 'decision_no': 'KT-2'})
        env['edu.hr.reward'].create({'employee_id': cls.g_none1.id, 'date': today - timedelta(days=1),
                                     'reward_type': 'Lao động tiên tiến', 'decision_no': 'KT-3'})
        env['edu.hr.reward'].create({'employee_id': cls.emp_a.id, 'date': today - timedelta(days=60),
                                     'reward_type': 'Ngoài kỳ', 'decision_no': 'KT-4'})
        cls.s1 = make_file(env, 'edu.hr.discipline', cls.emp_a, 'G-S1', date=today - timedelta(days=2),
                           discipline_type='Khiển trách', decision_no='KL-1', reason='Lý do bí mật kỷ luật')
        env['edu.hr.discipline'].create({'employee_id': cls.emp_b.id, 'date': today - timedelta(days=9),
                                         'discipline_type': 'Cảnh cáo', 'decision_no': 'KL-2',
                                         'reason': 'Lý do bí mật kỷ luật 2'})

        # ---- ngày tạo hồ sơ (ngày nhập): mặc định cũ; vài hồ sơ nằm đúng biên kỳ theo giờ Bangkok
        old = cls.utc(today - timedelta(days=100), time(12, 0))
        for employee in (cls.emp_a, cls.emp_a2, cls.emp_b, cls.emp_c, cls.emp_fac_a, cls.g_a1_both,
                         cls.g_a1_leave, cls.g_b1_staff, cls.g_none1, cls.g_none2, cls.g_noclass,
                         cls.g_a1_gone, cls.g_b_gone, cls.g_a1_deleted, cls.g_nocode):
            cls.cr.execute("UPDATE hr_employee SET create_date = %s WHERE id = %s", [old, employee.id])
        for employee, day, at in ((cls.emp_a, -5, time(12, 0)), (cls.emp_a2, -29, time(0, 0)),
                                  (cls.emp_b, -30, time(23, 59)), (cls.g_a1_both, 0, time(0, 30)),
                                  (cls.g_none1, -1, time(12, 0))):
            cls.cr.execute("UPDATE hr_employee SET create_date = %s WHERE id = %s",
                           [cls.utc(today + timedelta(days=day), at), employee.id])
        env.invalidate_all()

    @staticmethod
    def utc(day, at):
        """Giờ Bangkok (ngày + giờ) -> UTC không múi giờ để ghi vào cột `create_date`."""
        return datetime.combine(day, at) - timedelta(hours=7)

    # ------------------------------------------------------------------
    def dash(self, user=None):
        return self.env['edu.hr.dashboard'].with_user(user or self.hr_admin)

    def day(self, days):
        return (self.today + timedelta(days=days)).isoformat()

    def unit_rows(self, payload):
        return {row['name']: row for row in payload['units']}
