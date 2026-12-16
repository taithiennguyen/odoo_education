"""A7 – Thống kê VTVL và bậc (tab của dashboard): số liệu đúng, tách số người/số lượt vị trí, bộ lọc, khớp báo cáo A4, chỉ Admin kiêm Phụ trách."""
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged

from ..models.process import system_operation
from .test_vtvl_profile import VtvlCase


class StatsCase(VtvlCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.admin2 = cls._make_user('a7_admin', [env.ref('edu_hr.group_edu_hr_manager').id, env.ref('base.group_system').id])
        cls.rector = cls._make_user('a7_rector', [env.ref('base.group_user').id])
        env['edu.hr.scope.grant'].create({'user_id': cls.rector.id, 'role': 'rector'})
        cls.ht50 = env.ref('edu_hr.vtvl_ht50')
        cls.Stats = env['edu.hr.vtvl.stats']
        cls.stats_admin = cls.Stats.with_user(cls.admin2)
        cls.child = env['hr.department'].create({
            'name': 'Bộ môn A7', 'company_id': env.company.id, 'unit_type_id': env.ref('edu_hr.unit_type_bo_mon').id,
            'parent_id': cls.unit.id})
        cls.other_unit = env['hr.department'].create({
            'name': 'Khoa khác A7', 'company_id': env.company.id, 'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})

    def get(self, **filters):
        return self.stats_admin.get_stats(filters.get('year', 2027), filters.get('unit_id', False), filters.get('vtvl_id', False))

    def code_row(self, stats, code):
        return next((row for row in stats['codes'] if row['code'] == code), None)

    def group(self, stats, code):
        return next(row for row in stats['groups'] if row['group'] == code)


@tagged('post_install', '-at_install', 'edu_hr')
class TestVtvlStatsNumbers(StatsCase):

    def test_identified_and_grade_counters(self):
        before = self.get()['identified']
        self.person(vtvl_id=self.cm76.id, grade_id=self.g[4].id)
        self.person(vtvl_id=self.cm76.id)                                          # CM76 nhiều bậc: chưa có bậc
        self.person(vtvl_id=self.ht58.id)                                          # HT58 một bậc: bậc tự xác định
        self.person(vtvl_id=self.ht55.id)                                          # giữ bậc đang giữ: không cần bậc riêng
        self.person()                                                              # chưa có VTVL
        after = self.get()['identified']
        delta = {key: after[key] - before[key] for key in after}
        self.assertEqual(delta, {
            'total': 5, 'with_vtvl': 4, 'without_vtvl': 1, 'needs_grade': 3, 'with_grade': 2, 'without_grade': 1,
            'no_grade_needed': 1, 'with_any_vtvl': 4})

    def test_people_and_position_slots_are_kept_apart(self):
        before = self.get()
        manager = self.person(vtvl_id=self.cm76.id, grade_id=self.g[3].id,
                              position_id=self.env.ref('edu_hr.position_truong_phong').id)      # QL33 + CM76
        lecturer = self.person(vtvl_id=self.cm76.id, grade_id=self.g[4].id)
        # Từ Đợt 2.21 (P4b) kiêm nhiệm MỚI không nhận chức vụ quản lý; thống kê vẫn phải đếm kiêm nhiệm có từ trước (dữ liệu cũ,
        # ghi bằng thao tác hệ thống như migration), nên dựng chúng trong system_operation.
        with system_operation(self.env):
            self.env['edu.hr.concurrent.post'].create({                              # kiêm nhiệm đang hiệu lực: thêm một lượt QL
                'employee_id': lecturer.id, 'department_id': self.other_unit.id,
                'date_from': self.env['edu.hr.scope.grant']._scope_today(),
                'position_id': self.env.ref('edu_hr.position_truong_khoa').id, 'decision_no': 'QĐ-A7'})
            self.env['edu.hr.concurrent.post'].create({                              # người giữ chức vụ chính còn kiêm nhiệm thêm một chức vụ
                'employee_id': manager.id, 'department_id': self.other_unit.id,
                'date_from': self.env['edu.hr.scope.grant']._scope_today(),
                'position_id': self.env.ref('edu_hr.position_pho_khoa').id, 'decision_no': 'QĐ-A7-2'})
        after = self.get()
        self.assertEqual(manager.vtvl_id, self.cm76)
        ql, cm = self.group(after, 'QL'), self.group(after, 'CM')
        ql0, cm0 = self.group(before, 'QL'), self.group(before, 'CM')
        self.assertEqual((ql['people'] - ql0['people'], ql['positions'] - ql0['positions']), (2, 3))
        self.assertEqual((cm['people'] - cm0['people'], cm['positions'] - cm0['positions']), (2, 2))
        self.assertEqual(after['distinct_people'] - before['distinct_people'], 2)           # hai người, không phải năm
        self.assertEqual(after['total_positions'] - before['total_positions'], 5)           # năm lượt vị trí (3 QL + 2 CM)
        self.assertEqual(self.code_row(after, 'QL41')['people'], 1)
        self.assertEqual(self.code_row(after, 'QL33')['people'], 1)
        self.assertEqual(self.code_row(after, 'QL31')['people'], 1)
        self.assertEqual(self.code_row(after, 'QL31')['by_grade'], dict.fromkeys(range(1, 6), 0))   # QL không có bậc riêng

    def test_a_pending_or_ended_concurrent_post_is_not_a_position_slot(self):
        before = self.get()
        person = self.person(vtvl_id=self.cm76.id, grade_id=self.g[4].id)
        today = self.env['edu.hr.scope.grant']._scope_today()
        with system_operation(self.env):                                            # kiêm nhiệm cũ có chức vụ quản lý (xem chú thích ở trên)
            self.env['edu.hr.concurrent.post'].create({
                'employee_id': person.id, 'department_id': self.other_unit.id, 'date_from': today.replace(year=today.year + 1),
                'position_id': self.env.ref('edu_hr.position_truong_khoa').id, 'decision_no': 'QĐ-A7-CHỜ'})
        after = self.get()
        self.assertEqual(self.group(after, 'QL')['positions'], self.group(before, 'QL')['positions'])

    def test_by_code_by_grade_and_missing_grade(self):
        base = self.code_row(self.get(), 'CM76') or {'people': 0, 'by_grade': dict.fromkeys(range(1, 6), 0), 'ungraded': 0}
        self.person(vtvl_id=self.cm76.id, grade_id=self.g[4].id)
        self.person(vtvl_id=self.cm76.id, grade_id=self.g[4].id)
        self.person(vtvl_id=self.cm76.id, grade_id=self.g[5].id)
        self.person(vtvl_id=self.cm76.id)
        stats = self.get()
        row = self.code_row(stats, 'CM76')
        self.assertEqual(row['people'] - base['people'], 4)
        self.assertEqual(row['by_grade'][4] - base['by_grade'][4], 2)
        self.assertEqual(row['by_grade'][5] - base['by_grade'][5], 1)
        self.assertEqual(row['ungraded'] - base['ungraded'], 1)
        grades = {item['level']: item['people'] for item in stats['grades']}
        self.assertEqual(grades[4] - 0, row['by_grade'][4] + sum(
            r['by_grade'][4] for r in stats['codes'] if r['code'] != 'CM76'))
        self.assertEqual(grades[0], stats['identified']['without_grade'])

    def test_only_working_people_are_counted(self):
        before = self.get()['identified']['total']
        leaver = self.person(vtvl_id=self.cm76.id, grade_id=self.g[4].id)
        self.person(vtvl_id=self.cm76.id, grade_id=self.g[4].id).write(
            {'work_status': 'on_leave', 'work_status_date': self.env['edu.hr.scope.grant']._scope_today(),
             'work_status_reason': 'Nghỉ'})
        self.assertEqual(self.get()['identified']['total'] - before, 2)                      # tạm nghỉ vẫn tính
        leaver.with_user(self.env.ref('base.user_admin')).write({
            'work_status': 'resigned', 'work_status_date': self.env['edu.hr.scope.grant']._scope_today(),
            'work_status_reason': 'Thôi việc'})
        self.assertEqual(self.get()['identified']['total'] - before, 1)                      # đã nghỉ việc: không tính


@tagged('post_install', '-at_install', 'edu_hr')
class TestVtvlStatsFilters(StatsCase):

    def test_unit_filter_includes_child_units_and_excludes_others(self):
        mine = self.person(vtvl_id=self.cm76.id, grade_id=self.g[4].id)
        child = self.person(vtvl_id=self.cm76.id, grade_id=self.g[4].id, department_id=self.child.id)
        outside = self.person(vtvl_id=self.cm76.id, grade_id=self.g[4].id, department_id=self.other_unit.id)
        stats = self.get(unit_id=self.unit.id)
        self.assertEqual(stats['identified']['total'], 2)
        self.assertEqual(self.code_row(stats, 'CM76')['people'], 2)
        self.assertEqual(self.get(unit_id=self.child.id)['identified']['total'], 1)
        self.assertEqual(self.get(unit_id=self.other_unit.id)['identified']['total'], 1)
        self.assertTrue(mine and child and outside)

    def test_vtvl_filter_limits_every_section(self):
        self.person(vtvl_id=self.cm76.id, grade_id=self.g[4].id)
        self.person(vtvl_id=self.ht58.id)
        stats = self.get(vtvl_id=self.cm76.id)
        self.assertEqual({row['code'] for row in stats['codes']}, {'CM76'})
        self.assertEqual({line['code'] for line in stats['quota']['lines']}, {'CM76'})
        self.assertEqual(stats['identified']['without_vtvl'], 0)
        self.assertEqual(stats['identified']['total'], self.code_row(stats, 'CM76')['people'])

    def test_year_filter_changes_the_quota_section(self):
        base = {line['code']: line for line in self.get(year=2027)['quota']['lines'] if line['level'] == 4}
        self.assertTrue(base)
        y2026 = self.get(year=2026)['quota']
        self.assertEqual({line['status'] for line in y2026['lines']} - {'ungraded'}, {'actual'})     # 2026: thực trạng
        self.assertEqual(y2026['over_count'], 0)

    def test_bad_filters_are_refused(self):
        for year in (2025, 2032, '2027', 2027.0):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                self.stats_admin.get_stats(year, False, False)
        for unit in ('1', 0.5, -1, True):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                self.stats_admin.get_stats(2027, unit, False)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.stats_admin.get_stats(2027, False, '5')


@tagged('post_install', '-at_install', 'edu_hr')
class TestVtvlStatsMatchTheA4Report(StatsCase):

    def test_actual_numbers_equal_the_quota_report_line_by_line(self):
        for _ in range(3):
            self.person(vtvl_id=self.ht50.id, grade_id=self.g[4].id)                      # vượt chỉ tiêu bậc 4 của HT50
        self.person(vtvl_id=self.cm76.id, grade_id=self.g[3].id)
        self.person(vtvl_id=self.ht50.id)                                                # chưa gán bậc
        for year in (2026, 2027, 2031):
            stats = self.get(year=year)
            report = self.env['edu.hr.grade.quota']._edu_lines(year)
            self.assertEqual(len(stats['quota']['lines']), len(report))
            for mine, theirs in zip(stats['quota']['lines'], report):
                for key in ('vtvl_id', 'grade_id', 'rate', 'headcount', 'cap', 'actual', 'remaining', 'status'):
                    self.assertEqual(mine[key], theirs[key], (year, mine['code'], key))
            by_code = {row['code']: row for row in stats['codes']}
            for line in stats['quota']['lines']:
                if line['status'] != 'ungraded' and line['level']:
                    self.assertEqual(by_code.get(line['code'], {'by_grade': {line['level']: 0}})['by_grade'][line['level']],
                                     line['actual'], (year, line['code'], line['level']))
                elif line['status'] == 'ungraded':
                    self.assertEqual(by_code[line['code']]['ungraded'], line['actual'])
        stats = self.get(year=2027)
        over = [line for line in stats['quota']['lines'] if line['status'] == 'over']
        self.assertEqual([(line['code'], line['level'], line['actual'], line['cap']) for line in over], [('HT50', 4, 3, 2)])
        self.assertEqual(stats['quota']['over_count'], 1)
        self.assertIn('MINH HỌA', stats['quota']['illustrative_label'])

    def test_the_quota_section_ignores_the_unit_filter_because_the_quota_is_school_wide(self):
        self.person(vtvl_id=self.ht50.id, grade_id=self.g[4].id, department_id=self.other_unit.id)
        in_unit = self.get(unit_id=self.unit.id)['quota']['lines']
        school = self.get()['quota']['lines']
        self.assertEqual(in_unit, school)


@tagged('post_install', '-at_install', 'edu_hr')
class TestVtvlStatsAccess(StatsCase):

    def test_only_the_admin_who_is_also_hr_manager_may_call(self):
        self.assertTrue(self.stats_admin.get_stats(2027, False, False))
        self.assertTrue(self.stats_admin.get_filters()['vtvls'])
        for user in (self.manager, self.plain, self.rector):
            for call in (lambda: self.Stats.with_user(user).get_stats(2027, False, False),
                         lambda: self.Stats.with_user(user).get_filters()):
                with self.assertRaises(AccessError), self.env.cr.savepoint():
                    call()

    def test_the_dashboard_exposes_the_tab_flag_to_the_admin_only(self):
        dashboard = self.env['edu.hr.dashboard']
        self.assertTrue(dashboard.with_user(self.admin2).get_dashboard()['scope']['manager'])
        grant = self.env['edu.hr.scope.grant'].search([('user_id', '=', self.rector.id)], limit=1)
        self.assertFalse(dashboard.with_user(self.rector).get_dashboard(None, grant.id)['scope']['manager'])
