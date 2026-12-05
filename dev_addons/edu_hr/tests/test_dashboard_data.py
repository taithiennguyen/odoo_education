"""Đợt G: số liệu dashboard trên bộ dữ liệu cố định, biên kỳ theo giờ Bangkok, định nghĩa từng chỉ số.

Người xem là tài khoản Phụ trách nhân sự (không quản trị) nên đây cũng là số liệu toàn trường.
"""
from datetime import timedelta

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .dashboard_common import DashboardCase, period

KINDS = ('new_profile', 'transfer_unit', 'promotion', 'resigned', 'retired', 'on_leave', 'returned')


@tagged('post_install', '-at_install', 'edu_hr')
class TestDashboardTotals(DashboardCase):

    def test_totals_types_and_statuses_on_the_fixed_dataset(self):
        data = self.dash().get_dashboard()
        self.assertEqual(data['totals'], {'active': 11, 'concurrent': 1, 'unassigned': 2})
        self.assertEqual(data['by_type'], {'lecturer': 5, 'staff': 4, 'both': 1, 'none': 1})
        self.assertEqual(data['by_status'], {'active': 10, 'on_leave': 1, 'resigned': 1, 'retired': 1})
        self.assertEqual(data['scope'], {'kind': 'school', 'label': 'Toàn trường', 'show_discipline': True})

    def test_unit_tree_rolls_subjects_up_into_the_faculty(self):
        rows = self.unit_rows(self.dash().get_dashboard())
        expected = {
            'Khoa A': (1, 0, 6, 0), 'Bộ môn A1': (3, 1, 3, 1), 'Bộ môn A2': (2, 0, 2, 1),
            'Khoa B': (0, 0, 2, 0), 'Bộ môn B1': (2, 0, 2, 1), 'Trung tâm C': (1, 0, 1, 0),
        }
        self.assertEqual({name for name in rows if name in expected}, set(expected))
        for name, (own, concurrent, total, depth) in expected.items():
            with self.subTest(unit=name):
                row = rows[name]
                self.assertEqual((row['own'], row['concurrent'], row['total'], row['depth']),
                                 (own, concurrent, total, depth))
        self.assertEqual(rows['Bộ môn A1']['parent_id'], self.faculty_a.id)
        self.assertFalse(rows['Khoa A']['parent_id'])
        self.assertEqual(set(rows['Khoa A']), {'id', 'name', 'type', 'parent_id', 'depth', 'own', 'concurrent', 'total'})

    def test_units_without_people_are_not_listed(self):
        empty = self.env['hr.department'].create({
            'name': 'Đơn vị rỗng G', 'company_id': self.env.company.id,
            'unit_type_id': self.env.ref('edu_hr.unit_type_phong').id})
        data = self.dash().get_dashboard()
        self.assertNotIn(empty.name, self.unit_rows(data))
        self.assertNotIn(empty.id, [item['id'] for item in data['filters']['units']])

    def test_unit_rows_add_up_to_the_totals(self):
        data = self.dash().get_dashboard()
        top = [row for row in data['units'] if row['depth'] == 0]
        self.assertEqual(sum(row['total'] for row in top) + data['totals']['unassigned'], data['totals']['active'])

    def test_profiles_without_code_or_soft_deleted_or_departed_are_not_counted_as_active(self):
        data = self.dash().get_dashboard()
        self.assertEqual(data['totals']['active'], 11)              # không mã, xóa mềm, đã nghỉ: không nằm trong 11
        self.assertEqual(data['by_status']['resigned'], 1)          # xóa mềm KHÔNG thành "nghỉ việc"
        self.assertEqual(sum(data['by_status'].values()), 13)

    def test_concurrent_counts_people_once_and_only_running_posts(self):
        rows = self.unit_rows(self.dash().get_dashboard())
        self.assertEqual(rows['Bộ môn A1']['concurrent'], 1)        # đơn vị chính của người kiêm nhiệm
        self.assertEqual(rows['Bộ môn B1']['concurrent'], 0)        # nơi kiêm nhiệm không được đếm
        self.assertEqual(rows['Trung tâm C']['concurrent'], 0)      # kiêm nhiệm đã kết thúc / chưa hiệu lực
        post = self.env['edu.hr.concurrent.post'].search([('employee_id', '=', self.g_a1_both.id)])
        second = self.env['edu.hr.concurrent.post'].create({
            'employee_id': self.g_a1_both.id, 'department_id': self.center.id, 'decision_no': 'QĐ-G-KN2',
            'position_id': self.position.id, 'date_from': self.today})
        self.assertEqual(post.employee_id, second.employee_id)
        self.assertEqual(self.dash().get_dashboard()['totals']['concurrent'], 1)      # một người, hai kiêm nhiệm

    def test_staff_without_unit_form_their_own_group_only_for_school_scope(self):
        data = self.dash().get_dashboard()
        self.assertEqual(data['totals']['unassigned'], 2)
        self.assertNotIn('Chưa phân đơn vị', [row['name'] for row in data['units']])

    def test_list_filters_expose_every_unit_with_people_and_nothing_else(self):
        data = self.dash().get_dashboard()
        names = {item['name'] for item in data['filters']['units']}
        self.assertEqual(names, {'Khoa A', 'Bộ môn A1', 'Bộ môn A2', 'Khoa B', 'Bộ môn B1', 'Trung tâm C'})
        self.assertEqual(set(data['filters']['units'][0]), {'id', 'name'})


@tagged('post_install', '-at_install', 'edu_hr')
class TestDashboardPeriods(DashboardCase):

    def counts(self, spec=None, user=None):
        return self.dash(user).get_dashboard(spec)['movements']['counts']

    def test_default_period_is_the_last_30_days_including_today(self):
        data = self.dash().get_dashboard()
        self.assertEqual(data['period']['kind'], 'last30')
        self.assertEqual((data['period']['from'], data['period']['to']), (self.day(-29), self.day(0)))
        self.assertEqual(self.dash().get_dashboard(None)['period'], self.dash().get_dashboard({})['period'])

    def test_movement_counts_on_the_fixed_dataset(self):
        data = self.dash().get_dashboard()
        self.assertEqual(data['movements']['counts'], {
            'new_profile': 4, 'transfer_unit': 1, 'promotion': 1, 'resigned': 1,
            'retired': 1, 'on_leave': 1, 'returned': 1})
        self.assertEqual(data['movements']['total'], 10)

    def test_period_edges_follow_bangkok_time(self):
        edge = lambda days: period('custom', **{'from': self.day(days), 'to': self.day(days)})   # noqa: E731
        self.assertEqual(self.counts(edge(-29))['new_profile'], 1)       # emp_a2: 00:00 giờ Bangkok của ngày đầu kỳ
        self.assertEqual(self.counts(edge(-30))['new_profile'], 1)       # emp_b: 23:59 giờ Bangkok, ngày liền trước
        self.assertEqual(self.counts(edge(0))['new_profile'], 1)         # g_a1_both: 00:30 giờ Bangkok = UTC hôm trước
        self.assertEqual(self.counts(edge(-1))['new_profile'], 1)        # g_none1
        self.assertEqual(self.counts(period('custom', **{'from': self.day(-30), 'to': self.day(-30)}))['new_profile'], 1)
        self.assertEqual(self.counts(period('custom', **{'from': self.day(-28), 'to': self.day(-6)}))['new_profile'], 0)

    def test_effective_date_is_used_and_missing_dates_fall_back_to_record_date(self):
        self.assertEqual(self.counts(period('custom', **{'from': self.day(-2), 'to': self.day(-2)}))['returned'], 1)
        self.assertEqual(self.counts(period('custom', **{'from': self.day(-3), 'to': self.day(-3)}))['returned'], 0)
        self.assertEqual(self.counts(period('custom', **{'from': self.day(-4), 'to': self.day(-4)}))['on_leave'], 1)
        self.assertEqual(self.counts(period('custom', **{'from': self.day(-50), 'to': self.day(-50)}))['on_leave'], 1)

    def test_only_applied_decisions_count_and_departures_are_not_double_counted(self):
        wide = period('custom', **{'from': self.day(-90), 'to': self.day(40)})
        counts = self.counts(wide)
        self.assertEqual((counts['transfer_unit'], counts['promotion']), (2, 1))      # Nháp, Đã hủy, Đã xác nhận, Đã thay thế bị bỏ
        self.assertEqual((counts['resigned'], counts['retired']), (1, 1))             # quyết định Nháp bị bỏ; không cộng thêm từ lịch sử trạng thái
        self.assertEqual(counts['on_leave'], 2)                                       # lịch sử trạng thái: 1 trong kỳ cũ + 1 gần đây

    def test_period_kinds_are_resolved_on_the_server(self):
        cases = (
            (period('month', value='2026-02'), '2026-02-01', '2026-02-28'),
            (period('month', value='2028-02'), '2028-02-01', '2028-02-29'),
            (period('month', value='2026-12'), '2026-12-01', '2026-12-31'),
            (period('quarter', value='2026-Q1'), '2026-01-01', '2026-03-31'),
            (period('quarter', value='2026-Q4'), '2026-10-01', '2026-12-31'),
            (period('year', value='2026'), '2026-01-01', '2026-12-31'),
            (period('custom', **{'from': '2026-03-05', 'to': '2026-03-05'}), '2026-03-05', '2026-03-05'),
        )
        for spec, date_from, date_to in cases:
            with self.subTest(spec=spec):
                result = self.dash().get_dashboard(spec)['period']
                self.assertEqual((result['from'], result['to']), (date_from, date_to))
                self.assertTrue(result['label'])

    def test_invalid_periods_are_rejected(self):
        bad = (
            'last30', 5, ['month'], {'kind': 'week'}, {'kind': None}, {'kind': 'month'},
            period('month', value='2026-13'), period('month', value='2026-00'), period('month', value='26-01'),
            period('month', value='2026-1'), period('quarter', value='2026-Q5'), period('quarter', value='2026-Q0'),
            period('year', value='99'), period('year', value='1899'), period('year', value='2101'),
            period('year', value=2026), period('custom'), period('custom', **{'from': '2026-03-05'}),
            period('custom', **{'from': '2026-03-06', 'to': '2026-03-05'}),
            period('custom', **{'from': '2000-01-01', 'to': '2026-12-31'}),            # quá 10 năm
            period('custom', **{'from': '2026-02-30', 'to': '2026-03-05'}),
            period('custom', **{'from': "2026-01-01'; drop table x;--", 'to': '2026-03-05'}),
        )
        for spec in bad:
            with self.subTest(spec=spec):
                with self.assertRaises(ValidationError):
                    with self.env.cr.savepoint():
                        self.dash().get_dashboard(spec)
                with self.assertRaises(ValidationError):
                    with self.env.cr.savepoint():
                        self.dash().list_movements(spec)


@tagged('post_install', '-at_install', 'edu_hr')
class TestDashboardLists(DashboardCase):

    def test_movement_rows_are_sorted_paged_and_have_a_closed_shape(self):
        page = self.dash().list_movements()
        self.assertEqual(page['total'], 10)
        self.assertEqual(len(page['rows']), 10)
        self.assertFalse(page['has_next'])
        dates = [row['date'] for row in page['rows']]
        self.assertEqual(dates, sorted(dates, reverse=True))
        for row in page['rows']:
            self.assertEqual(set(row), {'kind', 'label', 'date', 'name', 'staff_code', 'unit', 'detail'})
            self.assertIn(row['kind'], KINDS)
        labels = {row['kind']: row['label'] for row in page['rows']}
        self.assertIn('ngày nhập hồ sơ', labels['new_profile'])
        self.assertEqual({labels[k] for k in ('transfer_unit', 'promotion', 'resigned', 'retired', 'on_leave', 'returned')},
                         {'Chuyển đơn vị', 'Lên chức vụ', 'Nghỉ việc', 'Nghỉ hưu', 'Tạm nghỉ', 'Trở lại công tác'})
        first = self.dash().list_movements(None, 0, False)['rows']
        self.assertEqual([row['name'] for row in first], [row['name'] for row in page['rows']])

    def test_movement_filter_by_kind_and_paging(self):
        only = self.dash().list_movements(None, 0, 'new_profile')
        self.assertEqual((only['total'], {row['kind'] for row in only['rows']}), (4, {'new_profile'}))
        self.assertEqual(only['rows'][0]['unit'] in ('Chưa phân đơn vị', 'Bộ môn A1', 'Bộ môn A2'), True)
        with self.assertRaises(ValidationError):
            self.dash().list_movements(None, 0, 'không-có-loại-này')
        for offset in (-1, '1', None, 1.5):
            with self.subTest(offset=offset):
                with self.assertRaises(ValidationError):
                    self.dash().list_movements(None, offset)

    def test_movement_detail_shows_where_people_moved_for_the_whole_school(self):
        rows = {row['kind']: row for row in self.dash().list_movements()['rows']}
        self.assertEqual(rows['transfer_unit']['detail'], 'Trung tâm C → Bộ môn B1')
        self.assertEqual(rows['promotion']['detail'], 'Trưởng bộ môn G')
        self.assertEqual(rows['transfer_unit']['unit'], 'Bộ môn B1')
        unassigned = [row for row in self.dash().list_movements(None, 0, 'new_profile')['rows']
                      if row['staff_code'] == 'G-N1']
        self.assertEqual(unassigned[0]['unit'], 'Chưa phân đơn vị')

    def test_reward_list_on_the_fixed_dataset(self):
        page = self.dash().list_decisions('reward')
        self.assertEqual(page['total'], 3)
        self.assertEqual({row['decision_no'] for row in page['rows']}, {'KT-1', 'KT-2', 'KT-3'})
        for row in page['rows']:
            self.assertEqual(set(row), {'id', 'name', 'staff_code', 'unit', 'type', 'date', 'decision_no', 'files'})
        by_no = {row['decision_no']: row for row in page['rows']}
        self.assertEqual((by_no['KT-1']['name'], by_no['KT-1']['unit'], by_no['KT-1']['type']),
                         ('NS A1', 'Bộ môn A1', 'Giấy khen Hiệu trưởng'))
        self.assertEqual(by_no['KT-3']['unit'], 'Chưa phân đơn vị')
        dates = [row['date'] for row in page['rows']]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_discipline_list_hides_the_reason_and_links_files_through_the_f2_route_ids(self):
        page = self.dash().list_decisions('discipline')
        self.assertEqual((page['total'], {row['decision_no'] for row in page['rows']}), (2, {'KL-1', 'KL-2'}))
        self.assertNotIn('bí mật', repr(page))
        self.assertNotIn('reason', repr(page))
        row = next(item for item in page['rows'] if item['decision_no'] == 'KL-1')
        attachment = self.s1[1]
        self.assertEqual(row['files'], [{'id': attachment.id, 'name': attachment.name}])
        # chỉ trả mã tệp (tải qua /edu_hr/attachment/<id> của F2), không có đường dẫn hay nội dung tệp
        self.assertEqual(set(row['files'][0]), {'id', 'name'})

    def test_decision_filters_period_unit_and_search(self):
        wide = period('custom', **{'from': self.day(-90), 'to': self.day(0)})
        self.assertEqual(self.dash().list_decisions('reward', wide)['total'], 4)
        self.assertEqual(self.dash().list_decisions('reward', period('last30'))['total'], 3)
        by_unit = self.dash().list_decisions('reward', None, self.faculty_a.id)
        self.assertEqual({row['decision_no'] for row in by_unit['rows']}, {'KT-1'})       # khoa A gồm cả bộ môn con
        self.assertEqual(self.dash().list_decisions('reward', None, self.subject_b.id)['total'], 1)
        self.assertEqual(self.dash().list_decisions('reward', None, False, 'NS B')['total'], 1)
        self.assertEqual(self.dash().list_decisions('reward', None, False, 'F-A1')['total'], 1)
        self.assertEqual(self.dash().list_decisions('reward', None, False, 'không có ai')['total'], 0)
        with self.assertRaises(ValidationError):
            self.dash().list_decisions('reward', None, 'abc')
        with self.assertRaises(ValidationError):
            self.dash().list_decisions('reward', None, False, 'x' * 101)

    def test_decision_paging_is_consistent(self):
        for index in range(25):
            self.env['edu.hr.reward'].create({
                'employee_id': self.emp_a.id, 'date': self.today - timedelta(days=1), 'reward_type': 'Phân trang',
                'decision_no': 'PT-%02d' % index})
        first = self.dash().list_decisions('reward')
        second = self.dash().list_decisions('reward', None, False, '', 20)
        self.assertEqual((first['total'], len(first['rows']), first['has_next']), (28, 20, True))
        self.assertEqual((second['total'], len(second['rows']), second['has_next']), (28, 8, False))
        ids = [row['id'] for row in first['rows'] + second['rows']]
        self.assertEqual(len(ids), len(set(ids)))

    def test_unknown_decision_kinds_and_unit_ids_are_rejected(self):
        for kind in ('salary', 'appointment', '', None, 5, ['reward']):
            with self.subTest(kind=kind):
                with self.assertRaises(ValidationError):
                    self.dash().list_decisions(kind)
        with self.assertRaises(ValidationError):
            self.dash().list_decisions('reward', None, 987654321)
