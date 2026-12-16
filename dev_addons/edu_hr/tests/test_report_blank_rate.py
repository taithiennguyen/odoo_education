"""Báo cáo "Kiểm tra tỷ lệ bậc nghề nghiệp": dòng "Chưa gán bậc" không có tỷ lệ nên ô Tỷ lệ để TRỐNG (không hiện "0,0").

Chỉ là cách hiện số: `_edu_lines` vẫn tính và trả đúng như cũ (các test số liệu ở test_grade_quota không đổi).
"""
from lxml import etree

from odoo.tests import TransactionCase, tagged

from ..models.grade_quota import STATUSES


def report_line_field(env, name):
    arch = etree.fromstring(env['edu.hr.grade.report'].get_view(view_type='form')['arch'])
    nodes = arch.xpath('//field[@name="line_ids"]//list/field[@name="%s"]' % name)
    assert len(nodes) == 1, 'Cột %s phải có đúng một lần trong danh sách chi tiết' % name
    return nodes[0]


def hidden_for(node, status):
    """Ô có bị ẩn (để trống) ở dòng có trạng thái `status` không (biểu thức `invisible` của cột, tính như trình duyệt)."""
    expr = node.get('invisible')
    if expr in (None, '0', 'False', 'false'):
        return False
    if expr in ('1', 'True', 'true'):
        return True
    return bool(eval(expr, {}, {'status': status}))  # noqa: S307 - biểu thức do chính module này khai báo


@tagged('post_install', '-at_install', 'edu_hr')
class TestUngradedRowHasNoRate(TransactionCase):

    def test_rate_cell_is_blank_only_for_the_ungraded_row(self):
        node = report_line_field(self.env, 'rate')
        for status, label in STATUSES:
            self.assertEqual(hidden_for(node, status), status == 'ungraded',
                             'Ô Tỷ lệ ở dòng "%s" (%s) phải %s.' % (label, status, 'để trống' if status == 'ungraded' else 'hiện số'))
