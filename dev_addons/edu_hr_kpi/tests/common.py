from odoo import Command

from odoo.addons.edu_hr.tests.common import EduHrCase


class KpiCase(EduHrCase):
    """Dùng lại người dùng và đồng hồ đóng băng (10/12/2026) của bộ test edu_hr. Dữ liệu chỉ là dữ liệu giả của test."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.Template = cls.env['edu.hr.kpi.template']

    @classmethod
    def make_template(cls, name='Bộ thử Giảng viên', group='lecturer', weights=(40, 30, 30), **extra):
        """Bộ tiêu chí nháp với các tiêu chí trọng số `weights` (tổng 100 thì ban hành được)."""
        return cls.Template.create(dict({
            'name': name, 'staff_group': group,
            'criterion_ids': [Command.create({
                'code': 'T%d' % (index + 1), 'name': 'Tiêu chí thử %d' % (index + 1), 'weight': weight,
                'measure': 'count', 'target': 2.0}) for index, weight in enumerate(weights)],
        }, **extra))
