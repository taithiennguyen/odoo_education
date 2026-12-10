"""GĐ3: thống kê/báo cáo NCKH (RPC `edu.hr.research.report`, báo cáo in) và thẻ tổng hợp của chính nhân sự."""
from datetime import timedelta

from odoo.exceptions import AccessError
from odoo.tests import tagged

from .test_research_service import ServiceCase
from .test_summary import SummaryCase


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestReport(ServiceCase, SummaryCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.report = cls.env['edu.hr.research.report']

    def _data(self, user):
        return self.report.with_user(user).get_report(self.year.id)

    def _seed(self):
        """Khoa A: A1 (vai chính) và A2 (thành viên); khoa B: B1. Định mức: A1 600 (đạt), A2 600 (thiếu), B1 600 (thiếu)."""
        self.approved()                                                         # A1 520, A2 280
        self.approved(parts=[(self.emp_b, 'main')], declarant=self.emp_b, name='Của khoa B', activity=self.act_equal, people=1)   # B1 300
        for emp in (self.emp_a, self.emp_a2, self.emp_b):
            self.row(emp).write({'quota': 500 if emp == self.emp_a else 600})

    def test_admin_sees_the_whole_school_grouped_by_faculty(self):
        self._seed()
        data = self._data(self.admin)
        self.assertEqual(data['scope'], 'school')
        totals = data['totals']
        self.assertEqual((totals['people'], totals['done'], totals['not_done'], totals['no_quota']), (3, 1, 2, 0))
        self.assertAlmostEqual(totals['total_hours'], 520 + 280 + 300)
        self.assertAlmostEqual(totals['completion_rate'], 33.3)
        units = {unit['name']: unit for unit in data['units']}
        self.assertEqual(set(units), {'Khoa A', 'Khoa B'})
        self.assertAlmostEqual(units['Khoa A']['total_hours'], 800)
        self.assertEqual((units['Khoa A']['done'], units['Khoa A']['not_done']), (1, 1))
        self.assertAlmostEqual(units['Khoa A']['completion_rate'], 50.0)
        self.assertEqual(units['Khoa A']['bar'], 100.0)                         # đơn vị nhiều giờ nhất = 100%
        self.assertEqual(data['units'][0]['name'], 'Khoa A')                    # xếp theo giờ giảm dần
        self.assertEqual(len(data['people']), 3)
        self.assertFalse(data['people_truncated'])

    def test_groups_and_states_for_admin(self):
        self._seed()
        self.make_record(parts=[(self.emp_a, 'main')], name='Nháp').action_submit()
        data = self._data(self.admin)
        self.assertAlmostEqual(sum(group['total_hours'] for group in data['groups']), 1100)
        states = {item['state']: item['count'] for item in data['states']}
        self.assertEqual(states, {'draft': 0, 'submitted': 1, 'returned': 0, 'approved': 2})

    def test_faculty_head_sees_only_own_units_by_department(self):
        self._seed()
        data = self._data(self.head_a)
        self.assertEqual(data['scope'], 'unit')
        self.assertEqual(data['totals']['people'], 2)
        self.assertAlmostEqual(data['totals']['total_hours'], 800)
        self.assertEqual({unit['name'] for unit in data['units']}, {'Bộ môn A1', 'Bộ môn A2'})
        self.assertEqual({person['name'] for person in data['people']}, {'NS A1', 'NS A2'})
        states = {item['state']: item['count'] for item in data['states']}
        self.assertEqual(states['approved'], 1)                                 # chỉ bản ghi do người khoa A kê khai
        other = self._data(self.head_b)
        self.assertEqual({person['name'] for person in other['people']}, {'NS B1'})
        self.assertAlmostEqual(other['totals']['total_hours'], 300)

    def test_subject_deputy_and_secretary_scope(self):
        self._seed()
        deputy = self._data(self.deputy_sa)
        self.assertEqual({person['name'] for person in deputy['people']}, {'NS A1'})
        self.assertAlmostEqual(deputy['totals']['total_hours'], 520)
        secretary = self._data(self.secretary_user)
        self.assertEqual({person['name'] for person in secretary['people']}, {'NS A1', 'NS A2'})

    def test_nobody_else_can_open_the_report(self):
        self._seed()
        for user in (self.u_a, self.u_b):                       # nhân sự thường không có quyền xem thống kê
            with self.assertRaises(AccessError):
                self._data(user)

    def test_report_is_a_public_method_surface_without_extra_arguments(self):
        with self.assertRaises(Exception):
            self.report.with_user(self.admin).get_report('1; DROP TABLE x')

    def test_unknown_year_is_refused(self):
        with self.assertRaises(AccessError):
            self.report.with_user(self.admin).get_report(999999)

    def test_year_without_rows_returns_zero_totals(self):
        data = self.report.with_user(self.admin).get_report(self.old_year.id)
        self.assertEqual(data['totals']['people'], 0)
        self.assertIsNone(data['totals']['completion_rate'])
        self.assertEqual(data['units'], [])

    # ---------------------------------------------------------------- tổng quan của chính nhân sự
    def test_overview_shows_only_my_own_summary(self):
        self._seed()
        mine = self.service.with_user(self.u_a).get_overview(self.year.id)['my_summary']
        self.assertAlmostEqual(mine['total_hours'], 520)
        self.assertAlmostEqual(mine['effective_quota'], 500)
        self.assertEqual(mine['result'], 'done')
        other = self.service.with_user(self.u_a2).get_overview(self.year.id)['my_summary']
        self.assertAlmostEqual(other['total_hours'], 280)
        self.assertEqual(other['result'], 'not_done')
        nobody = self.service.with_user(self.u_b).get_overview(self.old_year.id)
        self.assertIsNone(nobody['my_summary'])
        self.assertFalse(self.service.with_user(self.u_a).get_overview(self.year.id)['can_report'])
        self.assertTrue(self.service.with_user(self.head_a).get_overview(self.year.id)['can_report'])

    # ---------------------------------------------------------------- báo cáo in
    def test_printed_report_renders_for_admin_only(self):
        self._seed()
        html = self.env['ir.actions.report'].with_user(self.admin)._render_qweb_html(
            'edu_hr_research.report_research_year', self.year.ids)[0].decode()
        self.assertIn('TỔNG HỢP GIỜ NGHIÊN CỨU KHOA HỌC', html)
        self.assertIn('Khoa A', html)
        self.assertIn('NS A2', html)
        self.assertIn('Không hoàn thành', html)
        for user in (self.head_a, self.u_a):
            with self.assertRaises(AccessError):
                self.env['ir.actions.report'].with_user(user)._render_qweb_html(
                    'edu_hr_research.report_research_year', self.year.ids)


    # ---------------------------------------------------------------- Hiệu trưởng, Phó Hiệu trưởng (GĐ4)
    def test_rector_sees_school_summary_without_people(self):
        self._seed()
        data = self._data(self.rector)
        self.assertEqual(data['scope'], 'summary')
        self.assertEqual(data['totals']['people'], 3)
        self.assertAlmostEqual(data['totals']['total_hours'], 1100)
        self.assertEqual({unit['name'] for unit in data['units']}, {'Khoa A', 'Khoa B'})   # toàn trường, theo Khoa/Viện
        self.assertTrue(data['groups'])
        self.assertEqual(data['people'], [])                    # không có danh sách từng người
        self.assertFalse(data['people_truncated'])
        self.assertNotIn('Nguyễn', str(data))

    def test_vice_rector_same_view_and_cannot_open_details(self):
        self._seed()
        vice = self._make_user('f_vice_rector', [self.env.ref('base.group_user').id])
        self.grants.create({'user_id': vice.id, 'role': 'vice_rector'})
        self.assertEqual(self._data(vice)['scope'], 'summary')
        record = self.make_record(parts=[(self.emp_a, 'main')], name='Chi tiết không được xem')
        record.action_submit()
        for user in (self.rector, vice):
            overview = self.service.with_user(user).get_overview(self.year.id)
            self.assertFalse(overview['is_approver'])
            self.assertTrue(overview['can_report'])
            with self.assertRaises(AccessError):
                self.service.with_user(user).get_record(record.id)
            with self.assertRaises(AccessError):
                self.service.with_user(user).list_records(self.year.id, 'unit')
            with self.assertRaises(AccessError):
                self.service.with_user(user).list_records(self.year.id, 'pending')
            for method in ('approve_record', 'submit_record', 'delete_record'):
                with self.assertRaises(AccessError):
                    getattr(self.service.with_user(user), method)(record.id)
            with self.assertRaises(AccessError):
                self.env['edu.hr.research.summary'].with_user(user).search([])      # không đọc ORM trực tiếp

    def test_school_grant_not_yet_in_force_gives_no_report(self):
        self.grant_rector.write({'date_from': self.today + timedelta(days=1)})
        with self.assertRaises(AccessError):
            self._data(self.rector)

    # ---------------------------------------------------------------- đơn vị đã chụp khi khóa năm học (GĐ3, điểm 1)
    def _units_of(self, user):
        return {unit['name']: unit for unit in self._data(user)['units']}

    def test_open_year_follows_current_unit_locked_year_keeps_snapshot_and_unlock_follows_again(self):
        self.approved(parts=[(self.emp_a, 'main')])                              # A1 800 giờ, Khoa A
        self.row(self.emp_a).write({'quota': 600})
        self.assertEqual(self.row(self.emp_a).department_id, self.subject_a)
        # Năm chưa khóa: điều chuyển sang Khoa B thì thống kê đọc đơn vị mới.
        self.emp_a.write({'department_id': self.subject_b.id})
        self.assertEqual(self.row(self.emp_a).department_id, self.subject_b)
        self.assertEqual(set(self._units_of(self.admin)), {'Khoa B'})
        self.assertFalse(self.row(self.emp_a).unit_frozen)
        self.emp_a.write({'department_id': self.subject_a.id})                    # về lại Khoa A rồi khóa
        self.year.with_user(self.admin).action_lock()
        row = self.row(self.emp_a)
        self.assertTrue(row.unit_frozen)
        self.assertEqual(row.snapshot_department_id, self.subject_a)
        # Điều chuyển SAU khi khóa: thống kê vẫn ghi vào Khoa A.
        self.emp_a.write({'department_id': self.subject_b.id})
        row = self.row(self.emp_a)
        self.assertEqual(row.department_id, self.subject_a)
        self.assertEqual(row.faculty_id, self.faculty_a)
        self.assertEqual(self.emp_a.department_id, self.subject_b)               # hồ sơ thì đã đổi
        self.assertEqual(set(self._units_of(self.admin)), {'Khoa A'})
        self.assertAlmostEqual(self._units_of(self.admin)['Khoa A']['total_hours'], 800)
        self.assertEqual(self._data(self.head_a)['totals']['people'], 1)         # khoa cũ vẫn thấy
        self.assertEqual(self._data(self.head_b)['totals']['people'], 0)         # khoa mới chưa thấy (năm đã khóa)
        self.assertEqual({unit['name'] for unit in self._data(self.rector)['units']}, {'Khoa A'})
        html = self.env['ir.actions.report'].with_user(self.admin)._render_qweb_html(
            'edu_hr_research.report_research_year', self.year.ids)[0].decode()
        self.assertIn('Khoa A', html)
        self.assertNotIn('Khoa B', html)
        # Mở khóa: bỏ ảnh chụp, đọc lại đơn vị chính hiện tại.
        self.year.with_user(self.admin)._do_unlock('Cần sửa sau điều chuyển')
        row = self.row(self.emp_a)
        self.assertFalse(row.unit_frozen)
        self.assertFalse(row.snapshot_department_id)
        self.assertEqual(row.department_id, self.subject_b)
        self.assertEqual(set(self._units_of(self.admin)), {'Khoa B'})
        self.assertEqual(self._data(self.head_b)['totals']['people'], 1)
        self.assertEqual(self._data(self.head_a)['totals']['people'], 0)

    def test_snapshot_covers_every_row_and_other_years_are_untouched(self):
        self.approved()                                                          # A1, A2
        self.Sum.create({'employee_id': self.emp_b.id, 'year_id': self.year.id})
        other = self.Sum.create({'employee_id': self.emp_b.id, 'year_id': self.old_year.id})
        self.year.with_user(self.admin).action_lock()
        rows = self.Sum.search([('year_id', '=', self.year.id)])
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(rows.mapped('unit_frozen')))
        self.assertEqual({r.employee_id.name: r.snapshot_department_id.name for r in rows},
                         {'NS A1': 'Bộ môn A1', 'NS A2': 'Bộ môn A2', 'NS B1': 'Bộ môn B1'})
        self.assertFalse(other.unit_frozen)                                      # năm học khác không bị chụp

    def test_snapshot_fields_cannot_be_written_by_users(self):
        self.approved(parts=[(self.emp_a, 'main')])
        self.year.with_user(self.admin).action_lock()
        row = self.row(self.emp_a)
        for user in (self.u_a, self.head_a, self.rector):
            with self.assertRaises(AccessError):
                row.with_user(user).write({'snapshot_department_id': self.subject_b.id, 'unit_frozen': True})
