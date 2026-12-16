"""Cột số của màn hình MỚI không bị cộng vô nghĩa khi nhóm.

Lỗi nhìn thấy khi nhóm "Tỷ lệ bậc nghề nghiệp" theo VTVL: cột Năm và cột Tỷ lệ bị cộng dồn ("36.513", "600,0").
"""
from odoo.tests import TransactionCase, tagged

# Cột số KHÔNG được cộng khi nhóm (năm, thứ tự bậc, tỷ lệ phần trăm, số dòng trong file, số thứ tự dòng): cộng chúng vô nghĩa.
NO_SUM = [
    ('edu.hr.grade.quota', 'year'),
    ('edu.hr.grade.quota', 'rate'),
    ('edu.hr.vtvl.headcount', 'year'),
    ('edu.hr.vtvl.headcount', 'headcount'),
    ('edu.hr.grade', 'level'),
    ('edu.hr.quota.import.line', 'row_no'),
]


@tagged('post_install', '-at_install', 'edu_hr')
class TestNoMeaninglessSum(TransactionCase):

    def test_numeric_columns_that_cannot_be_added_have_no_aggregator(self):
        for model, name in NO_SUM:
            info = self.env[model].fields_get([name])[name]
            self.assertFalse(info.get('aggregator'),
                             '%s.%s bị cộng khi nhóm (aggregator=%r): cột này cộng lại không có nghĩa.' % (
                                 model, name, info.get('aggregator')))

    def test_grouping_quota_by_vtvl_does_not_sum_year_or_rate(self):
        """Đúng thao tác của màn hình: nhóm theo VTVL, đòi các cột Năm và Tỷ lệ như trình duyệt đòi (theo `fields_get`)."""
        Quota = self.env['edu.hr.grade.quota']
        specs = ['%s:%s' % (name, info['aggregator'])
                 for name, info in Quota.fields_get(['year', 'rate', 'grade_id']).items() if info.get('aggregator')]
        self.assertFalse([spec for spec in specs if spec.split(':')[0] in ('year', 'rate')], specs)

    def test_grouping_headcount_by_vtvl_or_by_year_shows_no_total(self):
        """Nhóm theo VTVL thì cộng biên chế của nhiều năm, nhóm theo Năm thì cộng biên chế MINH HỌA của nhiều VTVL: bỏ tổng cả hai."""
        Head = self.env['edu.hr.vtvl.headcount']
        specs = ['%s:%s' % (name, info['aggregator']) for name, info in Head.fields_get(['year', 'headcount']).items()
                 if info.get('aggregator')]
        self.assertEqual(specs, [])
