"""Đợt H7: hiệu năng ở 1.000 và 5.000 hồ sơ (danh sách, tìm kiếm, dashboard, sơ đồ tổ chức, trang cá nhân).

Ngưỡng đã duyệt: ở 5.000 hồ sơ, danh sách và tìm kiếm < 1 giây, dashboard < 3 giây, số truy vấn KHÔNG tăng theo số hồ sơ.
Sơ đồ tổ chức (< 3 giây) và trang cá nhân (< 1 giây) dùng cùng tinh thần; đây là ngưỡng do tôi đặt, chưa được duyệt riêng.

Không nằm trong bộ test mặc định (tốn vài phút, đo thời gian nên phụ thuộc máy): chạy bằng
`.\\scripts\\run_edu_hr_tests.ps1 -Tags edu_hr_perf`. Mỗi lần đo xóa bộ đệm bản ghi trước (giống một yêu cầu HTTP mới);
bộ đệm đăng ký (registry) giữ nguyên như dịch vụ đang chạy. Đo bằng đồng hồ thật mà freezegun giữ lại (`freezegun.api.real_perf_counter`)
vì lớp test chạy trên đồng hồ đóng băng."""
import logging
from datetime import timedelta

import freezegun.api as freezegun_api

from odoo.tests import tagged

from .scope_common import ScopeCase

_logger = logging.getLogger(__name__)

LIST_LIMIT = 1.0
DASHBOARD_LIMIT = 3.0
MATRIX_LIMIT = 1.0           # B2: ma trận phân quyền, một trang tối đa 100 dòng; yêu cầu của chủ dự án: dưới 1-2 giây
CHART_LIMIT = 3.0
PERSONAL_LIMIT = 1.0
SIZES = (1000, 5000)
# Trang 100 dòng "nhóm theo đơn vị" lấy những người khác nhau ở mỗi quy mô (sắp theo đơn vị rồi tên), nên số người có vai trên trang
# lệch vài người: cho phép lệch nhỏ, vẫn bắt được truy vấn tăng theo số hồ sơ.
QUERY_TOLERANCE = {'ma trận: 100 dòng nhóm theo đơn vị': 6}
LIST_SPEC = {
    'staff_code': {}, 'name': {}, 'work_email': {}, 'department_id': {'fields': {'display_name': {}}},
    'faculty_id': {'fields': {'display_name': {}}}, 'staff_role': {}, 'work_status': {}, 'active': {},
}


@tagged('post_install', '-at_install', '-standard', 'edu_hr_perf')
class TestPerformanceH7(ScopeCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        Units = env['hr.department']
        cls.admin = env.ref('base.user_admin')
        cls.admin.group_ids = [(4, env.ref('edu_hr.group_edu_hr_manager').id)]
        # Cây đơn vị gần thật: 6 khoa, mỗi khoa 8 bộ môn (Khoa A có thêm hai bộ môn của ScopeCase).
        cls.units = [cls.subject_a, cls.subject_a2, cls.subject_b, cls.center]
        faculties = [cls.faculty_a, cls.faculty_b] + [
            Units.create({'name': 'Khoa P%d' % i, 'company_id': env.company.id,
                          'unit_type_id': env.ref('edu_hr.unit_type_khoa').id}) for i in range(4)]
        for faculty in faculties:
            for i in range(8):
                cls.units.append(Units.create({
                    'name': 'Bộ môn %s-%d' % (faculty.name, i), 'company_id': env.company.id, 'parent_id': faculty.id,
                    'unit_type_id': env.ref('edu_hr.unit_type_bo_mon').id}))
        cls.faculty_a_units = [u for u in cls.units if u.parent_id == cls.faculty_a]
        cls.other_units = [u for u in cls.units if u.parent_id != cls.faculty_a]
        cls.owner = env['hr.employee'].create({
            'name': 'Chủ trang cá nhân', 'staff_code': 'PX-OWN', 'is_lecturer': True, 'user_id': cls.plain.id,
            'work_email': cls.plain.email, 'department_id': cls.subject_a.id})
        cls.total = 0

    # ------------------------------------------------------------------ dữ liệu
    def grow_to(self, size):
        quiet = dict(tracking_disable=True, mail_notrack=True, mail_create_nolog=True)
        count = size - self.total
        base = self.total
        employees = self.env['hr.employee'].with_context(**quiet).create([{
            'name': 'Nguyễn Văn Thử %05d' % (base + i), 'staff_code': 'PX-%05d' % (base + i),
            'work_email': 'px%05d@test.local' % (base + i),
            'is_lecturer': i % 2 == 0, 'is_staff': i % 2 == 1 or i % 3 == 0,
            # Một nửa hồ sơ thuộc Khoa A (phạm vi của Trưởng khoa A); nửa còn lại rải các khoa khác.
            'department_id': (self.faculty_a_units if i % 2 == 0 else self.other_units)[(i // 2) % 10].id,
        } for i in range(count)])
        if base == 0:
            # B2: số vai trò cố định (40) ở mọi quy mô để so số truy vấn giữa 1.000 và 5.000 hồ sơ
            subject_type = self.env.ref('edu_hr.unit_type_bo_mon')
            picked = [emp for emp in employees if emp.department_id.unit_type_id == subject_type][:40]
            self.env['edu.hr.role.assignment'].with_context(**quiet).create([{
                'employee_id': emp.id, 'role': 'deputy_subject', 'department_id': emp.department_id.id,
                'decision_no': 'PX-VT-%s' % emp.id, 'date_from': self.today - timedelta(days=5)} for emp in picked])
        self.env['edu.hr.reward'].with_context(**quiet).create([{
            'employee_id': employee.id, 'date': self.today - timedelta(days=1 + index % 20), 'reward_type': 'Tải',
            'decision_no': 'PX-KT-%s' % employee.id} for index, employee in enumerate(employees[::5])])
        for employee in employees[::50]:
            record = self.env['edu.hr.transfer'].with_context(**quiet).create({
                'employee_id': employee.id, 'effective_date': self.today - timedelta(days=3), 'decision_no': 'PX-DC',
                'department_to': self.units[(employee.id % 5) + 5].id})
            self.env.cr.execute("UPDATE edu_hr_transfer SET state = 'applied' WHERE id = %s", [record.id])
        self.env.flush_all()
        # Dữ liệu vừa chèn trong cùng giao dịch chưa có thống kê nên PostgreSQL chọn kế hoạch sai (dashboard 3,6 giây);
        # DB thật luôn có thống kê (autovacuum), nên phản ánh đúng bằng ANALYZE. Đo ngoài giao dịch: scripts\perf_edu_hr.ps1.
        self.env.cr.execute('ANALYZE hr_employee, hr_version, edu_hr_reward, edu_hr_transfer')
        self.total = size

    # ------------------------------------------------------------------ đo
    def measure(self, func):
        self.env.flush_all()
        self.env.invalidate_all()
        queries = self.env.cr.sql_log_count
        started = freezegun_api.real_perf_counter()   # đọc qua module: freezegun thay mọi tên cục bộ trỏ tới đồng hồ thật
        func()
        elapsed = freezegun_api.real_perf_counter() - started
        return elapsed, self.env.cr.sql_log_count - queries

    def cases(self):
        Emp = self.env['hr.employee']
        search = ['|', ('name', 'ilike', 'Thử 0012'), ('staff_code', 'ilike', 'PX-0012')]
        dash = lambda user, grant=False: (lambda: self.env['edu.hr.dashboard'].with_user(user).get_dashboard(None, grant))
        decisions = lambda user, grant=False: (lambda: (
            self.env['edu.hr.dashboard'].with_user(user).list_movements(None, 0, False, grant),
            self.env['edu.hr.dashboard'].with_user(user).list_decisions('reward', None, False, '', 0, grant)))
        chart = self.env['edu.hr.organization.chart']
        grants = {'head': self.grant_head_a.id, 'deputy': self.grant_deputy_sa.id, 'rector': self.grant_rector.id}
        matrix = self.env['edu.hr.role.matrix'].with_user(self.admin)
        matrix_cases = [
            ('ma trận: trang đầu (50 dòng)', lambda: matrix.search_rows({}, 1, 50)),
            ('ma trận: 100 dòng nhóm theo đơn vị', lambda: matrix.search_rows({'group_by_unit': True}, 1, 100)),
            ('ma trận: tìm theo tên', lambda: matrix.search_rows({'query': 'Thử 0012'}, 1, 50)),
            ('ma trận: lọc Phó bộ môn', lambda: matrix.search_rows({'role': 'deputy_subject'}, 1, 50)),
            ('ma trận: chưa có vai quản lý', lambda: matrix.search_rows({'role': 'none'}, 1, 50)),
            ('ma trận: lọc đơn vị', lambda: matrix.search_rows({'unit_id': self.faculty_a.id}, 1, 50)),
        ]
        return [(name, MATRIX_LIMIT, func) for name, func in matrix_cases] + [
            ('list: Quản lý nhân sự', LIST_LIMIT, lambda: Emp.with_user(self.manager).web_search_read(
                [], LIST_SPEC, limit=80, count_limit=10001)),
            ('tìm kiếm: Quản lý nhân sự', LIST_LIMIT, lambda: Emp.with_user(self.manager).web_search_read(
                search, LIST_SPEC, limit=80, count_limit=10001)),
            ('list: Trưởng khoa', LIST_LIMIT, lambda: self.profiles(self.head_a).list_profiles('', 0, grants['head'])),
            ('tìm kiếm: Trưởng khoa', LIST_LIMIT, lambda: self.profiles(self.head_a).list_profiles(
                'PX-0012', 0, grants['head'])),
            ('list: Ban Giám hiệu', LIST_LIMIT, lambda: self.profiles(self.rector).list_profiles(
                '', 0, grants['rector'])),
            ('tìm kiếm: Ban Giám hiệu', LIST_LIMIT, lambda: self.profiles(self.rector).list_profiles(
                'Thử 0012', 0, grants['rector'])),
            ('dashboard: Quản lý nhân sự', DASHBOARD_LIMIT, dash(self.admin)),
            ('dashboard: Trưởng khoa', DASHBOARD_LIMIT, dash(self.head_a, grants['head'])),
            ('dashboard: Phó bộ môn', DASHBOARD_LIMIT, dash(self.deputy_sa, grants['deputy'])),
            ('dashboard: Ban Giám hiệu', DASHBOARD_LIMIT, dash(self.rector, grants['rector'])),
            ('dashboard (biến động, quyết định): Quản lý', DASHBOARD_LIMIT, decisions(self.admin)),
            ('dashboard (biến động, quyết định): Trưởng khoa', DASHBOARD_LIMIT, decisions(self.head_a, grants['head'])),
            ('sơ đồ gốc: quản trị', CHART_LIMIT, lambda: chart.with_user(self.admin).get_branch()),
            ('sơ đồ bộ môn: quản trị', CHART_LIMIT, lambda: chart.with_user(self.admin).get_branch(self.subject_a.id)),
            ('sơ đồ bộ môn: Trưởng khoa', CHART_LIMIT, lambda: chart.with_user(self.head_a).get_branch(self.subject_a.id)),
            ('sơ đồ gốc: Ban Giám hiệu', CHART_LIMIT, lambda: chart.with_user(self.rector).get_branch()),
            ('trang cá nhân', PERSONAL_LIMIT, lambda: self.env['edu.hr.personal.view'].with_user(
                self.plain).get_personal_page()),
        ]

    def test_thresholds_and_query_counts_at_1000_and_5000_profiles(self):
        results = {}
        for size in SIZES:
            self.grow_to(size)
            for name, limit, func in self.cases():
                self.measure(func)                          # làm nóng bộ đệm đăng ký (ormcache), không tính
                results[(name, size)] = (limit, *self.measure(func))
        lines = ['%-52s %8s %8s %8s %8s' % ('Tình huống', 't@1000', 'q@1000', 't@5000', 'q@5000')]
        problems = []
        for name, limit, _func in self.cases():
            (_l1, t1, q1), (_l2, t2, q2) = results[(name, SIZES[0])], results[(name, SIZES[1])]
            lines.append('%-52s %7.3fs %8d %7.3fs %8d' % (name, t1, q1, t2, q2))
            if t2 >= limit:
                problems.append('%s: %.3fs ≥ %.1fs' % (name, t2, limit))
            if abs(q2 - q1) > QUERY_TOLERANCE.get(name, 0):
                problems.append('%s: số truy vấn tăng %d → %d' % (name, q1, q2))
        _logger.info('H7 – kết quả đo:\n%s', '\n'.join(lines))
        self.assertFalse(problems, 'Vượt ngưỡng:\n%s\n\n%s' % ('\n'.join(problems), '\n'.join(lines)))
