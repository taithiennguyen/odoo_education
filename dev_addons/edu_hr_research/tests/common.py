from datetime import date

from odoo.addons.edu_hr.tests.common import EduHrCase


class ResearchCase(EduHrCase):
    """Dùng lại người dùng, đồng hồ đóng băng (10/12/2026) của bộ test edu_hr."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.Year = cls.env['edu.hr.academic.year']
        cls.Group = cls.env['edu.hr.research.group']
        cls.Activity = cls.env['edu.hr.research.activity']

    @classmethod
    def _year(cls, start_year, **vals):
        """Năm học thử xa trong tương lai (không đụng dữ liệu khác)."""
        values = {
            'name': '%s-%s' % (start_year, start_year + 1),
            'date_start': date(start_year, 8, 22),
            'date_end': date(start_year + 1, 7, 15),
        }
        values.update(vals)
        return cls.Year.create(values)
