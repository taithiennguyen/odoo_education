from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .sheet_common import SheetCase


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestScoring(SheetCase):
    """Tỷ lệ = min(kết quả / chỉ tiêu, 1); Đạt/Không đạt = 1/0; điểm dòng = trọng số × tỷ lệ; tổng ≤ 100."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.period.action_open()
        cls.sheet = cls.sheet_of(cls, cls.emp_a)
        cls.gd, cls.nckh, cls.kl = (cls.line(cls, cls.sheet, code) for code in ('GD', 'NCKH', 'KL'))

    def _fill(self, **values):
        """Ghi kết quả tự khai bằng ORM (Admin) khi phiếu còn đang thực hiện."""
        for code, value in values.items():
            self.line(self.sheet, code).write({'self_value': value})

    def test_ratio_is_value_over_target_capped_at_one(self):
        self._fill(GD=1)
        self.assertAlmostEqual(self.gd.self_ratio, 0.5)
        self.assertAlmostEqual(self.gd.self_points, 20.0)
        self._fill(GD=2)
        self.assertAlmostEqual(self.gd.self_points, 40.0)
        self._fill(GD=7)
        self.assertAlmostEqual(self.gd.self_ratio, 1.0)
        self.assertAlmostEqual(self.gd.self_points, 40.0, msg='Vượt chỉ tiêu vẫn chỉ được tối đa trọng số')

    def test_pass_fail_is_one_or_zero(self):
        self._fill(KL=1)
        self.assertAlmostEqual(self.kl.self_points, 20.0)
        self._fill(KL=0)
        self.assertAlmostEqual(self.kl.self_points, 0.0)
        with self.assertRaises(ValidationError):
            self._fill(KL=0.5)

    def test_percent_measure_and_value_ranges(self):
        staff_sheet = self.sheet_of(self.emp_c, 'staff')
        ht = self.line(staff_sheet, 'HT')
        ht.write({'self_value': 80})
        self.assertAlmostEqual(ht.self_points, 56.0)
        with self.assertRaises(ValidationError):
            ht.write({'self_value': 101})
        with self.assertRaises(ValidationError):
            ht.write({'self_value': -1})

    def test_sheet_score_sums_lines_and_never_exceeds_100(self):
        self._fill(GD=99, KL=1)
        self.approve_hours(self.emp_a)            # 800 giờ ≥ chỉ tiêu 600
        self.assertAlmostEqual(self.sheet.self_score, 100.0)
        self.assertLessEqual(self.sheet.self_score, 100.0)
        self._fill(GD=1, KL=0)
        self.assertAlmostEqual(self.sheet.self_score, 20.0 + 40.0)

    def test_score_is_zero_when_nothing_entered(self):
        self.assertEqual((self.sheet.self_score, self.sheet.unit_score, self.sheet.final_score, self.sheet.rating_name),
                         (0.0, 0.0, 0.0, ''))

    def test_rating_comes_from_the_band_that_contains_the_final_score(self):
        for score, expected in ((100, 'Xuất sắc'), (90, 'Xuất sắc'), (89.99, 'Tốt'), (80, 'Tốt'), (79.99, 'Đạt'),
                                (50, 'Đạt'), (49.99, 'Chưa đạt'), (0, 'Chưa đạt')):
            self.assertEqual(self.sheet._rating_for(score), expected, score)

    def test_no_bands_means_no_rating(self):
        self.assertEqual(self.sheet_of(self.emp_c, 'staff')._rating_for(80), '')

    # ---------------------------------------------------------------- nguồn giờ NCKH
    def test_research_line_pulls_approved_hours_of_the_period_year(self):
        self.assertEqual(self.nckh.research_value, 0)
        self.approve_hours(self.emp_a)
        self.assertAlmostEqual(self.nckh.research_value, 800.0)
        self.assertAlmostEqual(self.nckh.self_ratio, 1.0)        # 800/600 bị chặn ở 1
        self.assertAlmostEqual(self.nckh.self_points, 40.0)
        self.assertAlmostEqual(self.nckh.unit_points, 40.0)

    def test_only_approved_hcmute_records_of_that_year_count(self):
        draft = self.make_record(declarant=self.emp_a, parts=[(self.emp_a, 'main')])
        self.assertEqual(self.nckh.research_value, 0, 'Bản ghi nháp không tính')
        self.approve_hours(self.emp_a, year=self.old_year)
        self.assertEqual(self.nckh.research_value, 0, 'Năm học khác không tính')
        self.make_record(declarant=self.emp_a, parts=[(self.emp_a, 'main')], hcmute_affiliated=False)
        self.assertEqual(self.nckh.research_value, 0)
        draft.action_submit()
        draft.action_approve()
        self.assertAlmostEqual(self.nckh.research_value, 800.0)

    def test_research_hours_follow_a_reopened_record(self):
        record = self.approve_hours(self.emp_a)
        self.assertAlmostEqual(self.nckh.research_value, 800.0)
        record._do_reopen('Sửa lại thông tin công trình')
        self.assertEqual(self.nckh.research_value, 0)

    def test_research_value_matches_the_year_summary(self):
        self.approve_hours(self.emp_a)
        summary = self.env['edu.hr.research.summary'].sudo().search([
            ('employee_id', '=', self.emp_a.id), ('year_id', '=', self.year.id)])
        self.assertAlmostEqual(self.nckh.research_value, summary.total_hours)

    def test_research_line_cannot_be_typed_by_hand(self):
        with self.assertRaises(UserError):
            self.nckh.write({'self_value': 100})
        with self.assertRaises(UserError):
            self.nckh.write({'research_value': 100})

    def test_override_needs_a_reason_and_only_for_research_lines(self):
        with self.assertRaises(ValidationError):
            self.nckh.write({'override_value': 600})
        self.nckh.write({'override_value': 600, 'override_reason': 'Định mức 0 theo quyết định số 12'})
        self.assertTrue(self.nckh.overridden)
        self.assertAlmostEqual(self.nckh.self_points, 40.0)
        self.nckh.write({'override_value': 300})
        self.assertAlmostEqual(self.nckh.unit_points, 20.0)
        with self.assertRaises(ValidationError):
            self.gd.write({'override_value': 1, 'override_reason': 'Không được ghi đè tiêu chí nhập tay'})

    def test_override_replaces_the_pulled_hours_and_clearing_the_reason_restores_them(self):
        self.approve_hours(self.emp_a)
        self.nckh.write({'override_value': 0, 'override_reason': 'Miễn tiêu chí NCKH theo quyết định'})
        self.assertAlmostEqual(self.nckh.self_points, 0.0)
        self.nckh.write({'override_reason': False, 'override_value': 0})
        self.assertFalse(self.nckh.overridden)
        self.assertAlmostEqual(self.nckh.self_points, 40.0)

    def test_only_hr_admin_overrides(self):
        self.deny(self.nckh.with_user(self.head_a).write, {'override_value': 1, 'override_reason': 'Không có quyền'})
        self.deny(self.nckh.with_user(self.u_a).write, {'override_reason': 'Không có quyền'})

    def test_snapshot_fields_of_a_line_are_not_editable(self):
        for field, value in (('weight', 10.0), ('target', 1.0), ('name', 'Đổi tên'), ('source', 'manual')):
            with self.assertRaises(UserError):
                self.gd.write({field: value})
