"""Báo cáo KPI (GĐ6a): phạm vi theo vai, số liệu chỉ tính trên phiếu đã đánh giá, Hiệu trưởng chỉ thấy tổng hợp."""
import json

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .sheet_common import SheetCase

REFUSED = (AccessError, UserError)


class ReportCase(SheetCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.period.action_open()
        cls.report = cls.env['edu.hr.kpi.report']

    def get_report(self, user, period=None):
        return self.report.with_user(user).get_report((period or self.period).id)

    def evaluate(self, user, employee, **by_code):
        sheet = self.sheet_of(employee)
        detail = self.call_kpi(user, 'get_sheet', sheet.id)
        return self.call_kpi(user, 'evaluate_sheet', sheet.id, self.values(detail, **by_code), 'Nhận xét')

    def fill(self):
        """A1 và A2 (khoa A) và B1 (khoa B) đã gửi; A1 được đánh giá 60 điểm, B1 100 điểm trừ giờ NCKH."""
        self.submit_flow(self.u_a, self.emp_a, GD=2, KL=1)
        self.submit_flow(self.u_a2, self.emp_a2, GD=1, KL=1)
        self.submit_flow(self.u_b, self.emp_b, GD=2, KL=1)
        self.evaluate(self.head_a, self.emp_a, GD=2, KL=1)
        self.evaluate(self.head_b, self.emp_b, GD=2, KL=1)


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestKpiReportScope(ReportCase):

    def test_admin_sees_the_whole_school_with_people(self):
        self.fill()
        data = self.get_report(self.admin)
        self.assertEqual(data['scope'], 'school')
        totals = data['totals']
        sheets = self.Sheet.with_user(self.admin).search_count([('period_id', '=', self.period.id)])
        self.assertEqual(totals['sheets'], sheets)
        self.assertEqual(totals['evaluated'], 2)
        self.assertEqual(totals['waiting'], 1)
        self.assertEqual(len(data['people']), sheets)
        self.assertEqual(sum(item['count'] for item in data['states']), sheets)
        self.assertEqual({item['staff_group'] for item in data['groups']}, {'lecturer', 'staff'})

    def test_unit_head_is_limited_to_the_faculty_and_hides_holders(self):
        self.fill()
        data = self.get_report(self.head_a)
        self.assertEqual(data['scope'], 'unit')
        names = {person['name'] for person in data['people']}
        self.assertLessEqual({'NS A1', 'NS A2', 'NS Khoa A'}, names)
        # Không có khoa B, không có Trưởng khoa A (chính mình) và Phó bộ môn A1 (giữ vai quyền).
        self.assertFalse(names & {'NS B1', 'NS C', 'Trưởng khoa A', 'Phó bộ môn A1'})
        in_faculty = self.Sheet.with_user(self.admin).search_count([
            ('period_id', '=', self.period.id), ('department_id', 'child_of', self.faculty_a.id)])
        self.assertEqual(data['totals']['sheets'], in_faculty)
        self.assertEqual(data['totals']['evaluated'], 1)              # chỉ phiếu của NS A1; phiếu NS B1 thuộc khoa B
        self.assertFalse([unit for unit in data['units'] if 'Khoa B' in unit['name']])

    def test_subject_deputy_is_limited_to_the_subject(self):
        self.fill()
        data = self.get_report(self.deputy_sa)
        self.assertEqual(data['scope'], 'unit')
        names = {person['name'] for person in data['people']}
        self.assertIn('NS A1', names)
        self.assertFalse(names & {'NS A2', 'NS B1', 'NS Khoa A', 'Phó bộ môn A1', 'Trưởng khoa A'})

    def test_note_counts_the_sheets_the_admin_evaluates(self):
        """Tổng giữ đủ; số phiếu ẩn khỏi danh sách (người giữ vai quyền và chính mình) được báo riêng."""
        self.fill()
        head = self.get_report(self.head_a)
        self.assertEqual(head['admin_only_count'], 2)               # Trưởng khoa A (chính mình) + Phó bộ môn A1 (giữ vai)
        self.assertEqual(len(head['people']) + head['admin_only_count'], head['totals']['sheets'])
        deputy = self.get_report(self.deputy_sa)
        self.assertEqual(deputy['admin_only_count'], 1)             # chỉ phiếu của chính Phó bộ môn
        self.assertEqual(len(deputy['people']) + deputy['admin_only_count'], deputy['totals']['sheets'])
        self.assertEqual(self.get_report(self.admin)['admin_only_count'], 0)
        self.assertEqual(self.get_report(self.rector)['admin_only_count'], 0)    # tổng hợp: không có danh sách để ghi chú

    def test_rector_gets_aggregates_but_never_individuals(self):
        self.fill()
        data = self.get_report(self.rector)
        self.assertEqual(data['scope'], 'summary')
        self.assertEqual(data['people'], [])
        self.assertFalse(data['people_truncated'])
        blob = json.dumps(data, ensure_ascii=False)
        for name in ('NS A1', 'NS A2', 'NS B1', 'Trưởng khoa A', 'Phó bộ môn A1'):
            self.assertNotIn(name, blob)
        admin = self.get_report(self.admin)
        self.assertEqual(data['totals'], admin['totals'])         # cùng số liệu tổng hợp với Admin
        self.assertTrue(data['units'])

    def test_ordinary_staff_and_outsiders_are_refused(self):
        self.deny(self.get_report, self.u_a, exc=REFUSED)
        self.deny(self.get_report, self.u_b, exc=REFUSED)

    def test_overview_tells_who_can_report(self):
        for user, expected in ((self.admin, True), (self.head_a, True), (self.rector, True), (self.u_a, False)):
            with self.subTest(user=user.login):
                self.assertIs(self.call_kpi(user, 'get_overview', self.period.id)['can_report'], expected)


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestKpiReportFigures(ReportCase):

    def test_scores_only_count_evaluated_sheets(self):
        self.fill()
        data = self.get_report(self.admin)
        self.assertAlmostEqual(data['totals']['average_score'], 60.0)    # 40 + 20; không tính phiếu chưa đánh giá
        self.assertEqual(sum(item['count'] for item in data['ratings']), 2)
        self.assertEqual([item['name'] for item in data['ratings']], ['Đạt'])
        self.assertAlmostEqual(data['totals']['completion_rate'], round(100.0 * 2 / data['totals']['sheets'], 1))

    def test_unevaluated_scores_are_not_exposed_per_person(self):
        self.fill()
        people = {person['name']: person for person in self.get_report(self.admin)['people']}
        self.assertIsNone(people['NS A2']['final_score'])
        self.assertEqual(people['NS A2']['rating'], '')
        self.assertAlmostEqual(people['NS A1']['final_score'], 60.0)
        self.assertEqual(people['NS A1']['rating'], 'Đạt')

    def test_empty_period_returns_zeroes(self):
        data = self.get_report(self.admin)
        self.assertEqual(data['totals']['evaluated'], 0)
        self.assertIsNone(data['totals']['average_score'])
        self.assertEqual(data['ratings'], [])

    def test_report_does_not_write(self):
        self.fill()
        before = self.Sheet.with_user(self.admin).search([('period_id', '=', self.period.id)]).mapped('write_date')
        self.get_report(self.admin)
        self.get_report(self.rector)
        after = self.Sheet.with_user(self.admin).search([('period_id', '=', self.period.id)]).mapped('write_date')
        self.assertEqual(before, after)
