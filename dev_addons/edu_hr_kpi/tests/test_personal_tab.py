from odoo.tests import tagged

from .sheet_common import SheetCase


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestKpiPersonalTab(SheetCase):
    """Điểm mở rộng của edu_hr: tab KPIs hiện trên Trang cá nhân bên cạnh tab Nghiên cứu khoa học."""

    def page(self, user, mode=False):
        return self.env['edu.hr.personal.view'].with_user(user).get_personal_page(mode)

    def test_tab_is_offered_after_research_and_carries_no_data(self):
        data = self.page(self.u_a)
        keys = [tab['key'] for tab in sorted(data['extra_tabs'], key=lambda tab: tab['sequence'])]
        self.assertEqual(keys, ['research', 'kpi'])
        tab = next(tab for tab in data['extra_tabs'] if tab['key'] == 'kpi')
        self.assertEqual((tab['label'], tab['icon'], tab['data']), ('KPIs', 'fa fa-bullseye', {}))
        self.assertTrue(data['groups'])                       # dữ liệu cũ của Trang cá nhân không đổi

    def test_tab_is_offered_in_both_modes(self):
        user = self._make_user('k_dual', self.staff_group_ids)
        self.emp_both.user_id = user
        for mode in ('lecturer', 'staff'):
            data = self.page(user, mode)
            self.assertEqual([tab['key'] for tab in data['extra_tabs']].count('kpi'), 1, mode)

    def test_report_model_exists_and_has_no_table(self):
        self.assertIn('edu.hr.kpi.report', self.env)
        self.assertTrue(self.env['edu.hr.kpi.report']._abstract)
