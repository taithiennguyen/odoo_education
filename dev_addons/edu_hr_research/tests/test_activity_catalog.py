from collections import Counter
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import ResearchCase

REGIME2 = {
    ('Bài báo khoa học', 'Tạp chí Q1 Scimago'), ('Bài báo khoa học', 'Tạp chí Q2 Scimago'),
    ('Bài báo khoa học', 'Tạp chí Q3 Scimago'), ('Bài báo khoa học', 'Tạp chí Q4 Scimago'),
    ('Bài báo khoa học', 'Tạp chí SCIE chưa xếp hạng Q'), ('Bài báo khoa học', 'Tạp chí Scopus chưa xếp hạng Q'),
} | {
    (group, name)
    for group in ('Đề tài cấp Nhà nước', 'Đề tài Quỹ Nafosted và tương đương', 'Đề tài cấp Bộ, Sở và tương đương')
    for name in ('Đề tài được ký hợp đồng', 'Đề tài được nghiệm thu đạt')
}


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestInitialData(ResearchCase):
    """Dữ liệu khởi tạo từ file quy định (tài liệu 18, E7): 16 nhóm, 103 loại, không dữ liệu cá nhân."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.groups = cls.Group.with_context(active_test=False).search([])
        cls.activities = cls.Activity.with_context(active_test=False).search([])

    def test_counts(self):
        self.assertEqual(len(self.groups), 16)
        self.assertEqual(len(self.activities), 103)
        per_group = Counter(rec.group_id.name for rec in self.activities)     # mapped() sẽ gộp trùng nên không dùng
        self.assertEqual(per_group['Hoạt động hỗ trợ NCKH'], 23)
        self.assertEqual(per_group['Bài báo khoa học'], 21)

    def test_group_order_follows_the_source_file(self):
        ordered = self.Group.search([])
        self.assertEqual(ordered[0].name, 'Bài báo khoa học')
        self.assertEqual(ordered[-1].name, 'Hoạt động khác do BGH phê duyệt')
        self.assertEqual(ordered.mapped('sequence'), [10 * index for index in range(1, 17)])

    def test_split_methods_and_units(self):
        self.assertEqual(
            Counter(self.activities.mapped('split_method')),
            {'main_shared': 46, 'each_full': 54, 'manual': 3})
        self.assertEqual(
            Counter(self.activities.mapped('unit')), {'work': 75, 'time': 23, 'credit': 4, 'project': 1})

    def test_main_shared_rows_carry_ratio_and_both_labels(self):
        shared = self.activities.filtered(lambda rec: rec.split_method == 'main_shared')
        self.assertEqual(set(shared.mapped('main_ratio')), {0.3})
        self.assertEqual(Counter(shared.mapped('main_label')), {'TGC': 31, 'CN': 9, 'CB': 6})
        self.assertEqual(Counter(shared.mapped('member_label')), {'DTG': 21, 'TV': 25})
        other = self.activities - shared
        self.assertFalse(other.filtered('main_label'))
        self.assertFalse(other.filtered('member_label'))
        self.assertFalse(other.filtered('main_ratio'))

    def test_manual_rows_have_no_standard_hours(self):
        manual = self.activities.filtered(lambda rec: rec.split_method == 'manual')
        self.assertEqual(
            sorted(manual.mapped('name')),
            sorted(['Viết SAR CTĐT', 'Biên soạn bài giảng dùng chung phục vụ đào tạo từ xa',
                    'Cuộc thi Kiến tạo UTE']))
        self.assertFalse(manual.filtered('standard_hours'))
        self.assertTrue(all(manual.mapped('is_configured')))
        self.assertEqual(set(manual.mapped('group_id.name')), {'Hoạt động khác do BGH phê duyệt'})

    def test_every_other_row_has_standard_hours_and_is_configured(self):
        others = self.activities.filtered(lambda rec: rec.split_method != 'manual')
        self.assertEqual(len(others), 100)
        self.assertTrue(all(rec.standard_hours > 0 for rec in others))
        self.assertTrue(all(others.mapped('is_configured')))

    def test_is_configured_can_be_searched_both_ways(self):
        everything = self.activities.ids
        self.assertCountEqual(self.Activity.with_context(active_test=False).search([('is_configured', '=', True)]).ids, everything)
        self.assertFalse(self.Activity.with_context(active_test=False).search([('is_configured', '=', False)]))
        self.assertCountEqual(
            self.Activity.with_context(active_test=False).search([('is_configured', '!=', False)]).ids, everything)

    def test_known_rows(self):
        def activity(group, name):
            found = self.activities.filtered(lambda rec: rec.group_id.name == group and rec.name == name)
            self.assertEqual(len(found), 1, (group, name))
            return found
        q1 = activity('Bài báo khoa học', 'Tạp chí Q1 Scimago')
        self.assertEqual((q1.standard_hours, q1.unit, q1.split_method, q1.main_label, q1.member_label),
                         (2500, 'work', 'main_shared', 'TGC', 'DTG'))
        book = activity('Biên soạn sách, giáo trình', 'Soạn mới giáo trình')
        self.assertEqual((book.standard_hours, book.unit, book.main_label, book.member_label),
                         (250, 'credit', 'CB', 'TV'))
        intl = activity('Dự án quốc tế', 'Thực hiện')
        self.assertEqual((intl.standard_hours, intl.unit, intl.split_method), (2200, 'project', 'each_full'))
        tbt = self.activities.filtered(lambda rec: rec.name == 'TBT tạp chí QT khác')
        self.assertEqual(len(tbt), 2)
        self.assertEqual(set(tbt.mapped('group_id.name')), {'Hoạt động hỗ trợ NCKH'})

    def test_regime2_flags_are_exactly_the_twelve_rows(self):
        flagged = self.activities.filtered('counts_for_regime2')
        self.assertEqual({(rec.group_id.name, rec.name) for rec in flagged}, REGIME2)
        self.assertEqual(len(flagged), 12)
        self.assertTrue(all(rec.split_method == 'main_shared' for rec in flagged))

    def test_no_academic_year_is_created_by_the_data(self):
        """Năm học do Admin tạo sau khi cài; dữ liệu khởi tạo không gắn năm học giả."""
        self.assertFalse(self.activities.filtered('year_from_id'))
        self.assertFalse(self.activities.filtered('year_to_id'))
        self.assertFalse(self.Year.search([]))

    def test_data_is_noupdate_and_has_no_personal_data(self):
        data = self.env['ir.model.data'].search([
            ('module', '=', 'edu_hr_research'), ('model', 'in', ('edu.hr.research.group', 'edu.hr.research.activity'))])
        self.assertEqual(len(data), 119)
        self.assertTrue(all(data.mapped('noupdate')))
        self.assertFalse(self.env['hr.employee'].search([('name', 'ilike', 'nckh')]))

    def test_source_notes_are_kept_for_the_admin(self):
        q1 = self.activities.filtered(lambda rec: rec.name == 'Tạp chí Q1 Scimago')
        self.assertIn('Cột Excel: X:Y', q1.note)
        tbt = self.activities.filtered(lambda rec: rec.name == 'TBT tạp chí QT khác')
        self.assertEqual(len(tbt), 2)
        self.assertTrue(any('cần xác nhận' in (rec.note or '') for rec in tbt))


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestCatalogRules(ResearchCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.group = cls.Group.create({'name': 'Nhóm thử nghiệm riêng'})

    def _activity(self, **vals):
        values = {'group_id': self.group.id, 'name': 'Loại thử', 'standard_hours': 100.0}
        values.update(vals)
        return self.Activity.create(values)

    def test_group_name_is_unique_ignoring_case_and_spaces(self):
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Group.create({'name': '  nhóm   THỬ nghiệm riêng '})

    def test_activity_names_may_repeat_inside_a_group(self):
        """File nguồn có hai dòng cùng tên trong một nhóm nên tên loại không bắt buộc duy nhất."""
        self._activity(name='Trùng tên')
        self._activity(name='Trùng tên')
        self.assertEqual(self.Activity.search_count([('group_id', '=', self.group.id), ('name', '=', 'Trùng tên')]), 2)

    def test_main_shared_needs_a_main_label(self):
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._activity(split_method='main_shared', main_ratio=0.3)
        ok = self._activity(split_method='main_shared', main_ratio=0.3, main_label='TGC', member_label='DTG')
        self.assertTrue(ok.is_configured)

    def test_ratio_and_hours_ranges(self):
        for vals in ({'main_ratio': 1.01}, {'main_ratio': -0.1}, {'standard_hours': -1.0}):
            with self.assertRaises(Exception), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
                self._activity(split_method='each_full', **vals)
        for ratio in (0.0, 1.0):
            self.assertTrue(self._activity(split_method='main_shared', main_label='CN', main_ratio=ratio))

    def test_missing_hours_is_reported_as_not_configured_never_zero(self):
        rec = self._activity(standard_hours=0.0)
        self.assertFalse(rec.is_configured)
        self.assertEqual(self.Activity.search([('is_configured', '=', False), ('id', '=', rec.id)]), rec)
        rec.standard_hours = 50
        self.assertTrue(rec.is_configured)
        rec.split_method = 'manual'
        rec.standard_hours = 0
        self.assertTrue(rec.is_configured)

    def test_validity_years_must_be_in_order(self):
        early, late = self._year(2080), self._year(2081)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._activity(year_from_id=late.id, year_to_id=early.id)
        ok = self._activity(year_from_id=early.id, year_to_id=late.id)
        self.assertEqual((ok.year_from_id, ok.year_to_id), (early, late))
        self.assertTrue(self._activity(year_from_id=late.id))

    def test_referenced_group_and_year_cannot_be_deleted(self):
        year = self._year(2082)
        self._activity(year_from_id=year.id)
        with self.assertRaises(Exception), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
            year.unlink()
        with self.assertRaises(Exception), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
            self.group.unlink()

    def test_company_default_and_group_activity_count(self):
        self._activity()
        self._activity(name='Loại thứ hai')
        self.group.invalidate_recordset()
        self.assertEqual(self.group.activity_count, 2)
        self.assertEqual(self.group.company_id, self.env.company)
