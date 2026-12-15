"""A4 – Tỷ lệ bậc nghề nghiệp theo VTVL (Phụ lục II, dự thảo), biên chế MINH HỌA và báo cáo kiểm tra.

Quyết định của chủ dự án: tỷ lệ là dữ liệu có nhãn phiên bản; trần theo tổ hợp bậc (khoản 4) là quy tắc – kiểm lại ở đây trên dữ liệu
đã nạp, độc lập với công cụ nạp; biên chế là số minh họa; làm tròn xuống là mặc định CHƯA XÁC NHẬN và đổi được bằng tham số;
vượt chỉ tiêu chỉ báo đỏ, không chặn (trừ khi bật `edu_hr.quota_block`); mỗi người một lần; chỉ tiêu thiếu không chuyển sang bậc khác.
"""
from collections import defaultdict

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged

from ..models.grade_quota import round_cap
from .common import FROZEN_TODAY
from .test_vtvl_profile import VtvlCase

# Trần khoản 4 Mục I, viết lại tay từ quy định (không import từ công cụ nạp để test độc lập): {tổ hợp bậc: {bậc: (min, max)}}
CEILINGS = {
    (3, 4, 5): {5: (None, 30), 4: (None, 40), 3: (30, None)},
    (3, 4): {4: (None, 40), 3: (60, None)},
    (2, 3, 4): {4: (None, 40)},
    (2, 3): {3: (None, 50), 2: (50, None)},
    (1, 2, 3): {3: (None, 50)},
}


class QuotaCase(VtvlCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ht49, cls.ht50, cls.ht61 = (cls.env.ref('edu_hr.vtvl_' + k) for k in ('ht49', 'ht50', 'ht61'))
        cls.Quota = cls.env['edu.hr.grade.quota']
        cls.Head = cls.env['edu.hr.vtvl.headcount']
        cls.Report = cls.env['edu.hr.grade.report']
        cls.admin = cls.env.ref('base.user_admin')

    def line(self, vtvl, level, year=2027):
        grade = self.g[level] if level else self.env['edu.hr.grade']
        found = [vals for vals in self.Quota._edu_lines(year) if vals['vtvl_id'] == vtvl.id and vals['grade_id'] == (grade.id or False)]
        self.assertEqual(len(found), 1, 'Phải có đúng một dòng cho %s bậc %s năm %s' % (vtvl.code, level, year))
        return found[0]

    def put(self, count, vtvl=None, level=4, **extra):
        """Đặt `count` nhân sự vào (VTVL, bậc)."""
        vtvl = vtvl or self.ht50
        return [self.person(vtvl_id=vtvl.id, grade_id=self.g[level].id, **extra) for _ in range(count)]

    def set_param(self, key, value):
        self.env['ir.config_parameter'].sudo().set_param(key, value)


@tagged('post_install', '-at_install', 'edu_hr')
class TestQuotaData(QuotaCase):
    """Dữ liệu nền nạp từ Phụ lục II đúng quy tắc."""

    def test_the_reference_data_is_loaded_complete(self):
        quotas = self.Quota.search([])
        self.assertEqual(len(quotas.vtvl_id), 25)                                 # 8 chuyên môn + 17 hỗ trợ có bảng
        self.assertEqual(len(quotas), 328)
        self.assertEqual(set(quotas.mapped('year')), set(range(2026, 2032)))
        self.assertEqual(set(quotas.mapped('version')), {'Phụ lục II v9 (dự thảo)'})
        self.assertEqual(set(self.Quota.search([('year', '=', 2026)]).mapped('kind')), {'actual'})
        self.assertEqual(set(self.Quota.search([('year', '>', 2026)]).mapped('kind')), {'plan'})
        for quota in quotas:
            self.assertIn(quota.grade_id, quota.vtvl_id.grade_ids)

    def test_every_table_sums_to_100_percent_and_plan_rates_are_multiples_of_5(self):
        sums = defaultdict(float)
        for quota in self.Quota.search([]):
            sums[(quota.vtvl_id, quota.year)] += quota.rate
            if quota.kind == 'plan':
                self.assertEqual(quota.rate % 5, 0, '%s %s bậc %s' % (quota.vtvl_id.code, quota.year, quota.grade_id.level))
        # 25 VTVL × 6 năm, trừ 4 VTVL chưa có viên chức tháng 11/2026 (cột 2026 là "-" trong Phụ lục II)
        missing = {(v.code, y) for v in self.Quota.search([]).vtvl_id for y in range(2026, 2032)} - {(v.code, y) for v, y in sums}
        self.assertEqual(missing, {('CM64', 2026), ('HT47', 2026), ('HT48', 2026), ('HT62', 2026)})
        self.assertEqual(len(sums), 25 * 6 - 4)
        for (vtvl, year), total in sums.items():
            tolerance = 0.2 if year == 2026 else 0.001                               # 2026: thực trạng, sai số làm tròn
            self.assertAlmostEqual(total, 100.0, delta=tolerance, msg='%s năm %s' % (vtvl.code, year))

    def test_the_rate_ceilings_of_clause_4_hold_on_the_loaded_data(self):
        checked = 0
        for vtvl in self.Quota.search([]).vtvl_id:
            combo = tuple(sorted(vtvl.grade_ids.mapped('level')))
            for year in range(2027, 2032):                                           # 2026 là thực trạng, không phải tỷ lệ áp dụng
                rates = {q.grade_id.level: q.rate for q in self.Quota.search([('vtvl_id', '=', vtvl.id), ('year', '=', year)])}
                for level, (low, high) in CEILINGS.get(combo, {}).items():
                    checked += 1
                    if high is not None:
                        self.assertLessEqual(rates.get(level, 0), high, '%s %s bậc %s' % (vtvl.code, year, level))
                    if low is not None:
                        self.assertGreaterEqual(rates.get(level, 0), low, '%s %s bậc %s' % (vtvl.code, year, level))
        self.assertGreater(checked, 100)                                             # có thật sự kiểm, không rỗng

    def test_vtvl_without_a_table_are_not_in_the_quota(self):
        with_table = self.Quota.search([]).vtvl_id
        for vtvl in self.env['edu.hr.vtvl'].search([]):
            if vtvl.vtvl_group == 'QL' or len(vtvl.grade_ids) < 2:
                self.assertNotIn(vtvl, with_table, vtvl.code)                       # QL, một bậc, "không áp dụng": không cơ cấu

    def test_the_2026_column_matches_the_headcounts_it_implies(self):
        """Cột 2026 là thực trạng 11/2026: tỷ lệ × số người phải ra số nguyên (suy từ PL II, chưa có số chính thức)."""
        expected = {('HT49', 35): {4: 1, 3: 33, 2: 1}, ('HT50', 7): {4: 0, 3: 6, 2: 1}, ('HT61', 11): {3: 4, 2: 1, 1: 6}}
        for (code, total), grades in expected.items():
            rates = {q.grade_id.level: q.rate for q in self.Quota.search([('vtvl_id.code', '=', code), ('year', '=', 2026)])}
            self.assertEqual({lv: round(rates[lv] * total / 100.0) for lv in rates}, grades, code)
            self.assertEqual(sum(grades.values()), total)

    def test_the_headcounts_are_labelled_illustrative_and_not_taken_from_real_people(self):
        heads = self.Head.search([])
        self.assertEqual(len(heads), 125)
        self.assertEqual(set(heads.mapped('illustrative')), {True})
        for head in heads:
            self.assertEqual(head.source_label, 'MINH HỌA, KHÔNG PHẢI BIÊN CHẾ ĐƯỢC DUYỆT')
        self.person(vtvl_id=self.ht50.id, grade_id=self.g[4].id)
        self.assertEqual(self.Head.search([('vtvl_id', '=', self.ht50.id), ('year', '=', 2027)]).headcount, 7)   # thêm người không đổi biên chế

    def test_the_default_parameters_are_round_down_and_do_not_block(self):
        self.assertEqual(self.Quota._edu_rounding(), 'down')
        self.assertFalse(self.Quota._edu_block_enabled())

    def test_the_model_rejects_bad_rows(self):
        base = {'vtvl_id': self.ht50.id, 'grade_id': self.g[3].id, 'year': 2027, 'rate': 50.0, 'version': 'thử'}
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Quota.create(dict(base, grade_id=self.g[5].id))                     # bậc 5 không thuộc HT50
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Quota.create(dict(base, year=2032))
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Quota.create(dict(base, kind='actual'))                             # 2027 không phải thực trạng
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.Quota.create(dict(base, year=2026))                                 # 2026 phải là thực trạng
        with self.assertRaises(Exception), self.env.cr.savepoint():
            self.Quota.create(dict(base, rate=120.0))
        with self.assertRaises(Exception), self.env.cr.savepoint():
            self.Quota.create(dict(base, version='Phụ lục II v9 (dự thảo)'))         # trùng khóa
        self.Quota.create(base)                                                       # hợp lệ: phiên bản khác thì cùng tồn tại


@tagged('post_install', '-at_install', 'edu_hr')
class TestQuotaRounding(QuotaCase):

    def test_round_cap_modes(self):
        self.assertEqual([round_cap(2.8, m) for m in ('down', 'nearest', 'up')], [2, 3, 3])
        self.assertEqual([round_cap(3.5, m) for m in ('down', 'nearest', 'up')], [3, 4, 4])
        self.assertEqual([round_cap(3.0, m) for m in ('down', 'nearest', 'up')], [3, 3, 3])
        self.assertEqual([round_cap(0.4, m) for m in ('down', 'nearest', 'up')], [0, 0, 1])

    def test_the_cap_follows_the_parameter(self):
        """HT50 năm 2027: biên chế minh họa 7, bậc 4 là 40% ⇒ 2,8."""
        self.assertEqual(self.line(self.ht50, 4)['cap'], 2)                           # mặc định: xuống
        self.set_param('edu_hr.quota_rounding', 'nearest')
        self.assertEqual(self.line(self.ht50, 4)['cap'], 3)
        self.set_param('edu_hr.quota_rounding', 'up')
        self.assertEqual(self.line(self.ht50, 4)['cap'], 3)
        self.set_param('edu_hr.quota_rounding', 'không-hợp-lệ')
        self.assertEqual(self.line(self.ht50, 4)['cap'], 2)                           # giá trị lạ ⇒ về mặc định, không lỗi

    def test_the_cap_is_rate_times_headcount_not_a_hard_coded_number(self):
        self.Head.search([('vtvl_id', '=', self.ht50.id), ('year', '=', 2027)]).headcount = 20
        self.assertEqual(self.line(self.ht50, 4)['cap'], 8)                           # 40% × 20
        quota = self.Quota.search([('vtvl_id', '=', self.ht50.id), ('year', '=', 2027), ('grade_id', '=', self.g[4].id)])
        quota.rate = 25.0
        self.assertEqual(self.line(self.ht50, 4)['cap'], 5)                           # 25% × 20: đọc từ dữ liệu

    def test_a_newer_version_replaces_the_old_one_and_the_old_one_is_kept(self):
        old = self.Quota.search([('vtvl_id', '=', self.ht50.id), ('year', '=', 2027), ('grade_id', '=', self.g[4].id)])
        old.active = False                                                            # lưu trữ, không xóa
        self.Quota.create({'vtvl_id': self.ht50.id, 'grade_id': self.g[4].id, 'year': 2027, 'rate': 50.0,
                           'version': 'Phụ lục II v10', 'kind': 'plan'})
        line = self.line(self.ht50, 4)
        self.assertEqual((line['cap'], line['rate'], line['note'].split(' · ')[-1]), (3, 50.0, 'Phụ lục II v10'))
        self.assertTrue(self.Quota.with_context(active_test=False).search([('id', '=', old.id)]))   # lịch sử còn


@tagged('post_install', '-at_install', 'edu_hr')
class TestQuotaCheck(QuotaCase):

    def test_over_quota_is_flagged_red_but_not_blocked(self):
        self.put(3)                                                                   # chỉ tiêu bậc 4 của HT50 là 2
        line = self.line(self.ht50, 4)
        self.assertEqual((line['actual'], line['cap'], line['remaining'], line['status']), (3, 2, -1, 'over'))
        self.assertIn('vượt chỉ tiêu', self.Quota._edu_over_quota(self.ht50, self.g[4]))

    def test_within_quota_is_ok_and_the_remaining_is_counted(self):
        self.put(2)
        line = self.line(self.ht50, 4)
        self.assertEqual((line['actual'], line['remaining'], line['status']), (2, 0, 'ok'))
        self.assertFalse(self.Quota._edu_over_quota(self.ht50, self.g[4]))

    def test_a_shortage_in_one_grade_is_not_moved_to_another(self):
        self.put(3)                                                                   # vượt bậc 4
        grade3 = self.line(self.ht50, 3)                                              # 45% × 7 = 3,15 ⇒ 3, còn trống nguyên
        self.assertEqual((grade3['actual'], grade3['cap'], grade3['remaining'], grade3['status']), (0, 3, 3, 'ok'))
        self.assertEqual(self.line(self.ht50, 4)['status'], 'over')                   # không "mượn" chỉ tiêu bậc 3

    def test_year_2026_is_the_actual_state_and_is_never_checked(self):
        self.put(5)
        for vals in self.Quota._edu_lines(2026):
            self.assertEqual(vals['status'], 'actual')
            self.assertEqual((vals['cap'], vals['remaining']), (0, 0))
        self.assertEqual(self.line(self.ht50, 4, 2026)['actual'], 5)                  # vẫn hiện số người, không so với trần
        self.assertEqual(self.Quota._edu_default_year(), 2027)                        # mặc định không rơi vào 2026

    def test_a_vtvl_without_headcount_shows_no_headcount_not_a_made_up_cap(self):
        self.Head.search([('vtvl_id', '=', self.ht50.id), ('year', '=', 2027)]).unlink()
        self.put(1)
        line = self.line(self.ht50, 4)
        self.assertEqual((line['status'], line['cap'], line['actual']), ('no_headcount', 0, 1))   # không lấy số người làm biên chế
        self.assertFalse(self.Quota._edu_over_quota(self.ht50, self.g[4]))

    def test_a_person_with_a_vtvl_but_no_grade_is_reported_ungraded_and_counted_in_no_grade(self):
        self.person(vtvl_id=self.ht50.id)                                             # HT50 nhiều bậc: không tự đoán bậc
        ungraded = self.line(self.ht50, None)
        self.assertEqual((ungraded['status'], ungraded['actual']), ('ungraded', 1))
        for level in (2, 3, 4):
            self.assertEqual(self.line(self.ht50, level)['actual'], 0)

    def test_each_person_is_counted_once_even_with_a_management_position(self):
        self.person(vtvl_id=self.ht50.id, grade_id=self.g[4].id, position_id=self.env.ref('edu_hr.position_truong_phong').id)
        self.assertEqual(self.line(self.ht50, 4)['actual'], 1)
        total = sum(vals['actual'] for vals in self.Quota._edu_lines(2027) if vals['vtvl_id'] == self.ht50.id)
        self.assertEqual(total, 1)
        self.assertFalse([vals for vals in self.Quota._edu_lines(2027)
                          if vals['vtvl_id'] == self.env.ref('edu_hr.vtvl_ql33').id])  # VTVL quản lý không có cơ cấu

    def test_only_working_people_are_counted(self):
        leave, gone = self.put(2)
        leave.write({'work_status': 'on_leave', 'work_status_date': FROZEN_TODAY, 'work_status_reason': 'Nghỉ'})
        self.assertEqual(self.line(self.ht50, 4)['actual'], 2)                         # tạm nghỉ vẫn tính
        gone.with_user(self.admin).write({'work_status': 'resigned', 'work_status_date': FROZEN_TODAY,
                                          'work_status_reason': 'Thôi việc'})
        self.assertEqual(self.line(self.ht50, 4)['actual'], 1)                         # đã nghỉ việc: không tính

    def test_people_without_a_staff_code_are_not_counted(self):
        self.env['hr.employee'].create({'name': 'Hồ sơ không mã', 'department_id': self.unit.id, 'vtvl_id': self.ht50.id,
                                        'grade_id': self.g[4].id})
        self.assertEqual(self.line(self.ht50, 4)['actual'], 0)


@tagged('post_install', '-at_install', 'edu_hr')
class TestQuotaBlockOption(QuotaCase):

    def test_with_the_option_on_a_grade_over_the_quota_is_refused(self):
        self.set_param('edu_hr.quota_block', '1')
        self.put(2)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.put(1)
        self.assertEqual(self.line(self.ht50, 4)['actual'], 2)

    def test_with_the_option_on_changing_to_a_full_grade_is_refused_and_to_a_free_grade_is_allowed(self):
        self.set_param('edu_hr.quota_block', '1')
        self.put(2)
        mover = self.person(vtvl_id=self.ht50.id, grade_id=self.g[3].id)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            mover.write({'grade_id': self.g[4].id})
        mover.write({'grade_id': self.g[2].id})                                       # bậc 2: 15% × 7 = 1 còn trống
        self.assertEqual(mover.grade_id, self.g[2])

    def test_with_the_option_off_nothing_is_refused(self):
        self.set_param('edu_hr.quota_block', '0')
        self.put(4)
        self.assertEqual(self.line(self.ht50, 4)['status'], 'over')

    def test_an_unrelated_edit_does_not_trip_the_block(self):
        people = self.put(2)
        self.set_param('edu_hr.quota_block', '1')
        people[0].write({'work_phone': '0900000000'})                                 # không đổi VTVL/bậc ⇒ không kiểm


@tagged('post_install', '-at_install', 'edu_hr')
class TestQuotaReport(QuotaCase):

    def test_the_report_lists_the_lines_and_counts_the_over_ones(self):
        self.put(3)
        report = self.Report.with_user(self.manager).create({'year': '2027'})
        self.assertGreater(len(report.line_ids), 50)
        over = report.line_ids.filtered(lambda l: l.status == 'over')
        self.assertEqual((len(over), over.vtvl_id.code, over.grade_id.level, over.actual, over.cap), (1, 'HT50', 4, 3, 2))
        self.assertEqual(report.over_count, 1)
        self.assertIn('MINH HỌA', report.notice)
        self.assertIn('xuống', report.notice)

    def test_the_report_defaults_to_a_plan_year_and_regenerates_for_another(self):
        self.put(2)
        report = self.Report.with_user(self.manager).create({})
        self.assertEqual(report.year, '2027')
        report.year = '2026'
        report.action_generate()
        self.assertEqual(set(report.line_ids.mapped('status')) - {'ungraded'}, {'actual'})
        self.assertEqual(report.over_count, 0)

    def test_only_the_hr_manager_sees_quotas_headcounts_and_the_report(self):
        for model in ('edu.hr.grade.quota', 'edu.hr.vtvl.headcount', 'edu.hr.grade.report'):
            with self.assertRaises(AccessError), self.env.cr.savepoint():
                self.env[model].with_user(self.plain).search([])
            self.assertIsNotNone(self.env[model].with_user(self.manager).search([]))
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.Report.with_user(self.plain).create({'year': '2027'})
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.Quota.with_user(self.plain).create({'vtvl_id': self.ht50.id, 'grade_id': self.g[3].id, 'year': 2027, 'rate': 5.0})
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.Head.with_user(self.plain).search([]).write({'headcount': 1})

    def test_the_menus_are_visible_to_the_hr_manager_only(self):
        for xml_id in ('menu_edu_hr_grade_report', 'menu_edu_hr_cat_grade_quota', 'menu_edu_hr_cat_vtvl_headcount'):
            menu = self.env.ref('edu_hr.' + xml_id)
            self.assertIn(menu.id, self.env['ir.ui.menu'].with_user(self.manager)._visible_menu_ids(), xml_id)
            self.assertNotIn(menu.id, self.env['ir.ui.menu'].with_user(self.plain)._visible_menu_ids(), xml_id)
