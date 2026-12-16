"""Báo cáo "Kiểm tra tỷ lệ bậc nghề nghiệp": khi trạng thái là "Chưa có biên chế" thì Biên chế, Chỉ tiêu, Còn lại để TRỐNG (không hiện 0).

Chỉ là cách hiện số: trạng thái cảnh báo giữ nguyên và `_edu_lines` vẫn trả đúng như cũ.
"""
from odoo.tests import TransactionCase, tagged

from ..models.grade_quota import STATUSES
from .test_report_blank_rate import hidden_for, report_line_field


@tagged('post_install', '-at_install', 'edu_hr')
class TestNoHeadcountRowHasNoNumbers(TransactionCase):

    def test_headcount_cap_and_remaining_are_blank_only_without_headcount(self):
        for name in ('headcount', 'cap', 'remaining'):
            node = report_line_field(self.env, name)
            for status, label in STATUSES:
                self.assertEqual(hidden_for(node, status), status == 'no_headcount',
                                 'Ô %s ở dòng "%s" (%s) phải %s.' % (
                                     name, label, status, 'để trống' if status == 'no_headcount' else 'hiện số'))

    def test_the_warning_status_is_still_shown(self):
        node = report_line_field(self.env, 'status')
        for status, _label in STATUSES:
            self.assertFalse(hidden_for(node, status), 'Trạng thái "%s" phải luôn hiện.' % status)

    def test_the_report_still_computes_the_same_numbers(self):
        """Dòng "Chưa có biên chế" vẫn mang số 0 trong dữ liệu (chỉ ô hiển thị để trống) và vẫn có trạng thái cảnh báo."""
        vtvl = self.env.ref('edu_hr.vtvl_cm76')
        self.env['edu.hr.vtvl.headcount'].sudo().search([('vtvl_id', '=', vtvl.id), ('year', '=', 2027)]).unlink()
        rows = [line for line in self.env['edu.hr.grade.quota']._edu_lines(2027)
                if line['vtvl_id'] == vtvl.id and line['status'] == 'no_headcount']
        self.assertTrue(rows, 'VTVL chưa có biên chế năm 2027 phải sinh dòng "Chưa có biên chế".')
        for line in rows:
            self.assertEqual((line['headcount'], line['cap'], line['remaining']), (0, 0, 0))
