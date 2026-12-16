"""Cột Năm (số nguyên) của màn hình tỷ lệ bậc và biên chế không được hiện dấu phân cách hàng nghìn ("2.027" thay vì "2027")."""
from lxml import etree

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'edu_hr')
class TestYearColumnHasNoThousandsSeparator(TransactionCase):

    def assertYearIsPlain(self, model, view_type='list'):
        arch = etree.fromstring(self.env[model].get_view(view_type=view_type)['arch'])
        nodes = arch.xpath('//field[@name="year"]')
        self.assertTrue(nodes, 'Màn hình %s phải có cột Năm.' % model)
        for node in nodes:
            self.assertIn('enable_formatting', node.get('options') or '',
                          'Cột Năm của %s sẽ hiện "2.027": thiếu options enable_formatting=false.' % model)
            self.assertIn('false', (node.get('options') or '').lower())

    def test_quota_list_year(self):
        self.assertYearIsPlain('edu.hr.grade.quota')

    def test_headcount_list_year(self):
        self.assertYearIsPlain('edu.hr.vtvl.headcount')
