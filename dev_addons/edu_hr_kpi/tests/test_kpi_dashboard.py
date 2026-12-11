"""Dashboard KPI (GĐ6b): tiến độ theo đơn vị, tỷ lệ đạt giờ NCKH, phân bố xếp loại, số phiếu quá hạn; Admin không có hồ sơ."""
import json
from datetime import date

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools.safe_eval import safe_eval

from .test_kpi_report import ReportCase

REFUSED = (AccessError, UserError)


class DashboardCase(ReportCase):

    def dash(self, user, period=None):
        return self.report.with_user(user).get_dashboard((period or self.period).id)

    def unit_row(self, rows, name):
        return next(row for row in rows if row['name'] == name)


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestDashboardFigures(DashboardCase):

    def test_progress_by_faculty_counts_each_stage(self):
        self.fill()
        data = self.dash(self.admin)
        self.assertEqual(data['scope'], 'school')
        faculty_a = self.unit_row(data['progress'], 'Khoa A')
        self.assertEqual(faculty_a['done'], 1)                    # NS A1 đã được đánh giá
        self.assertGreaterEqual(faculty_a["submitted"], 1)       # NS A2 đã gửi, chưa được đánh giá
        total = sum(row['sheets'] for row in data['progress'])
        self.assertEqual(total, data['totals']['sheets'])
        for row in data['progress']:
            self.assertEqual(row['sheets'], row['in_progress'] + row['submitted'] + row['returned'] + row['done'])
            self.assertLessEqual(sum(row['bars'].values()), 100.01)

    def test_progress_counts_returned_sheets(self):
        self.fill()
        sheet = self.sheet_of(self.emp_a2)
        self.call_kpi(self.head_a, 'return_sheet', sheet.id, 'Thiếu minh chứng')
        row = self.unit_row(self.dash(self.admin)['progress'], 'Khoa A')
        self.assertEqual(row['returned'], 1)

    def test_research_rate_counts_lines_reaching_the_target(self):
        data = self.dash(self.admin)
        lecturers = self.Sheet.with_user(self.admin).search([
            ('period_id', '=', self.period.id), ('staff_group', '=', 'lecturer')])
        self.assertEqual(data['research']['eligible'], len(lecturers))
        self.assertEqual(data['research']['achieved'], 0)
        self.assertEqual(data['research']['rate'], 0.0)
        self.approve_hours(self.emp_a)                           # 800 giờ ≥ chỉ tiêu 600
        data = self.dash(self.admin)
        self.assertEqual(data['research']['achieved'], 1)
        self.assertAlmostEqual(data['research']['rate'], round(100.0 / len(lecturers), 1))
        faculty_a = self.unit_row(data['research']['units'], 'Khoa A')
        self.assertEqual(faculty_a['achieved'], 1)
        # Admin ghi đè kèm lý do cũng tính (giờ dùng để chấm điểm là giờ ghi đè).
        line = self.line(self.sheet_of(self.emp_a2), 'NCKH')
        line.with_user(self.admin).write({'override_value': 650.0, 'override_reason': 'Điều chỉnh theo quyết định'})
        self.assertEqual(self.dash(self.admin)['research']['achieved'], 2)

    def test_research_rate_is_per_scope(self):
        self.approve_hours(self.emp_a)
        self.approve_hours(self.emp_b)
        head = self.dash(self.head_a)
        self.assertEqual(head['research']['achieved'], 1)        # chỉ NS A1; NS B1 thuộc khoa B
        self.assertEqual(self.dash(self.admin)['research']['achieved'], 2)
        self.assertEqual(self.dash(self.rector)['research']['achieved'], 2)

    def test_staff_group_without_research_line_is_not_counted(self):
        data = self.dash(self.admin)
        staff_sheets = self.Sheet.with_user(self.admin).search([
            ('period_id', '=', self.period.id), ('staff_group', '=', 'staff')])
        self.assertTrue(staff_sheets)
        lecturers = self.Sheet.with_user(self.admin).search_count([
            ('period_id', '=', self.period.id), ('staff_group', '=', 'lecturer')])
        self.assertEqual(data['research']['eligible'], lecturers)

    def test_overdue_counts_follow_the_deadlines(self):
        self.fill()
        self.period.write({'self_deadline': date(2026, 1, 1), 'unit_deadline': date(2026, 1, 2)})
        data = self.dash(self.admin)
        sheets = self.Sheet.with_user(self.admin).search([('period_id', '=', self.period.id)])
        self.assertEqual(data['overdue']['self'], len(sheets.filtered('self_overdue')))
        self.assertEqual(data['overdue']['unit'], len(sheets.filtered('unit_overdue')))
        self.assertGreater(data['overdue']['self'], 0)
        self.assertGreater(data['overdue']['unit'], 0)       # có phiếu đã gửi mà quá hạn đơn vị

    def test_ratings_distribution_matches_the_report(self):
        self.fill()
        self.assertEqual(self.dash(self.admin)['ratings'], self.get_report(self.admin)['ratings'])

    def test_empty_period_returns_zeroes(self):
        period = self.Period.create({'year_id': self._year(2040).id, 'name': 'Kỳ KPI rỗng'})
        data = self.report.with_user(self.admin).get_dashboard(period.id)
        self.assertEqual((data['totals']['sheets'], data['research']['eligible'], data['progress']), (0, 0, []))
        self.assertIsNone(data['research']['rate'])


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestDashboardScope(DashboardCase):

    def test_unit_head_sees_only_the_unit(self):
        self.fill()
        data = self.dash(self.head_a)
        self.assertEqual(data['scope'], 'unit')
        self.assertFalse([row for row in data['progress'] if 'Khoa B' in row['name']])
        in_faculty = self.Sheet.with_user(self.admin).search_count([
            ('period_id', '=', self.period.id), ('department_id', 'child_of', self.faculty_a.id)])
        self.assertEqual(data['totals']['sheets'], in_faculty)

    def test_rector_gets_aggregates_without_any_name(self):
        self.fill()
        data = self.dash(self.rector)
        self.assertEqual(data['scope'], 'summary')
        blob = json.dumps(data, ensure_ascii=False)
        for name in ('NS A1', 'NS A2', 'NS B1', 'Trưởng khoa A', 'Phó bộ môn A1', 'NS Cả hai'):
            self.assertNotIn(name, blob)
        self.assertEqual(data['totals'], self.dash(self.admin)['totals'])
        self.assertNotIn('people', data)

    def test_ordinary_staff_is_refused(self):
        self.deny(self.dash, self.u_a, exc=REFUSED)
        self.deny(self.dash, self.u_b, exc=REFUSED)

    def test_dashboard_does_not_write(self):
        self.fill()
        sheets = self.Sheet.with_user(self.admin).search([('period_id', '=', self.period.id)])
        before = sheets.mapped('write_date')
        for user in (self.admin, self.head_a, self.rector):
            self.dash(user)
        self.assertEqual(sheets.mapped('write_date'), before)


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestAdminWithoutProfile(DashboardCase):
    """Admin kiêm Phụ trách không có hồ sơ nhân sự vẫn xem được số liệu (RPC và pivot/graph backend)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.root_admin = env['res.users'].with_context(no_reset_password=True, tracking_disable=True).create({
            'name': 'Admin không hồ sơ', 'login': 'k_admin_np', 'email': 'k_admin_np@test.local',
            'group_ids': [Command.set([env.ref('base.group_user').id, env.ref('base.group_system').id,
                                       env.ref('edu_hr.group_edu_hr_manager').id])]})
        assert not env['hr.employee'].search([('user_id', '=', cls.root_admin.id)])

    def test_rpc_and_orm_work_without_an_employee_record(self):
        user = self.root_admin
        self.assertTrue(user._edu_is_hr_admin())
        overview = self.call_kpi(user, 'get_overview', self.period.id)
        self.assertEqual((overview['my_sheets'], overview['can_report'], overview['can_evaluate']), ([], True, True))
        self.assertTrue(self.call_kpi(user, 'list_unit_sheets', self.period.id, 'in_progress')['rows'])
        self.assertTrue(self.get_report(user)['people'])
        self.assertTrue(self.dash(user)['progress'])
        groups = self.Sheet.with_user(user).read_group([('period_id', '=', self.period.id)], ['state'], ['state'])
        self.assertTrue(groups)

    def test_pivot_and_graph_views_load_for_that_admin(self):
        sheet_model = self.Sheet.with_user(self.root_admin)
        views = sheet_model.get_views([(False, 'pivot'), (False, 'graph'), (False, 'list')])['views']
        self.assertTrue(views['pivot']['arch'] and views['graph']['arch'])
        data = sheet_model.formatted_read_group(
            [('period_id', '=', self.period.id)], ['department_id', 'state'], ['final_score:avg', '__count'])
        self.assertTrue(data)
        self.assertEqual(sum(row['__count'] for row in data), self.Sheet.with_user(self.admin).search_count(
            [('period_id', '=', self.period.id)]))
        action = self.env.ref('edu_hr_kpi.action_kpi_sheet_stats')
        self.assertEqual(action.view_mode, 'pivot,graph,list,form')
        self.assertEqual(self.env.ref('edu_hr_kpi.action_kpi_sheet').view_mode, 'list,form')
        self.assertEqual(safe_eval(action.context).get('search_default_evaluated'), 1)

    def test_pivot_averages_final_score_over_evaluated_sheets_only(self):
        """Bộ lọc mặc định "Đã đánh giá" + trung bình: phiếu chưa đánh giá (điểm cuối 0) không kéo số liệu về 0."""
        self.fill()
        sheet_model = self.Sheet.with_user(self.root_admin)
        arch = sheet_model.get_views([(False, 'pivot'), (False, 'search')])['views']
        self.assertIn('name="final_score"', arch['pivot']['arch'])
        self.assertIn("name=\"evaluated\"", arch['search']['arch'])
        domain = [('period_id', '=', self.period.id)]
        evaluated_domain = domain + [('state', 'in', ('evaluated', 'locked'))]
        evaluated = sheet_model.search(evaluated_domain)
        everyone = sheet_model.search(domain)
        self.assertTrue(evaluated and len(evaluated) < len(everyone), 'cần cả phiếu đã và chưa đánh giá')
        self.assertFalse(everyone.filtered(lambda s: s.state in ('in_progress', 'submitted')).filtered('final_score'))
        data = sheet_model.formatted_read_group(evaluated_domain, [], ['final_score:avg', '__count'])
        expected = sum(evaluated.mapped('final_score')) / len(evaluated)
        self.assertAlmostEqual(data[0]['final_score:avg'], expected, places=2)
        # Không lọc thì trung bình thấp hơn: đúng là phiếu chưa đánh giá kéo về 0.
        unfiltered = sheet_model.formatted_read_group(domain, [], ['final_score:avg'])
        self.assertLess(unfiltered[0]['final_score:avg'], data[0]['final_score:avg'])
        # Cột `final_score` khai báo `aggregator='avg'`: mặc định của pivot là trung bình, không phải tổng.
        self.assertEqual(sheet_model._fields['final_score'].aggregator, 'avg')

    def test_ordinary_user_still_cannot_read_the_sheets_in_backend(self):
        self.deny(lambda: self.Sheet.with_user(self.u_a).read_group([], ['state'], ['state']), exc=REFUSED)
