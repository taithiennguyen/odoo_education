from odoo.exceptions import RedirectWarning
from odoo.tests import tagged

from .common import EduHrCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestViews(EduHrCase):
    """Các màn hình phải dựng được cho Phụ trách nhân sự (kiểm tra phía máy chủ)."""

    def _views_of_action(self, xmlid):
        action = self.env.ref(xmlid)
        Model = self.env[action.res_model].with_user(self.manager)
        views = [(v.view_id.id, v.view_mode) for v in action.view_ids]
        if not views:
            views = [(False, mode) for mode in action.view_mode.split(',')]
        if action.search_view_id:
            views.append((action.search_view_id.id, 'search'))
        return Model, Model.get_views(views)

    def test_all_actions_render_for_manager(self):
        for xmlid in (
            'edu_hr.action_employee_profiles', 'edu_hr.action_units',
            'edu_hr.action_import_units', 'edu_hr.action_import_staff',
            'edu_hr.action_status_log', 'edu_hr.action_audit_log',
            'edu_hr.action_unit_type', 'edu_hr.action_display_group', 'edu_hr.action_degree',
            'edu_hr.action_academic_rank', 'edu_hr.action_lecturer_type',
            'edu_hr.action_ethnicity', 'edu_hr.action_religion',
        ):
            _model, result = self._views_of_action(xmlid)
            self.assertTrue(result['views'], xmlid)

    def test_employee_form_has_profile_tab_for_manager_only(self):
        Emp = self.env['hr.employee'].with_user(self.manager)
        arch = Emp.get_views([(self.env.ref('hr.view_employee_form').id, 'form')])['views']['form']['arch']
        self.assertIn('edu_hr_profile', arch)
        self.assertIn('staff_code', arch)
        # Người dùng thường không dựng được form hồ sơ: Odoo chuyển hướng về danh bạ công khai
        with self.assertRaises(RedirectWarning):
            self.env['hr.employee'].with_user(self.plain).get_views(
                [(self.env.ref('hr.view_employee_form').id, 'form')])

    def test_template_download_and_files(self):
        for kind, path in (('unit', 'mau_don_vi.xlsx'), ('staff', 'mau_nhan_su.xlsx')):
            wiz = self.env['edu.hr.import.wizard'].with_user(self.manager).create({'import_type': kind})
            action = wiz.action_download_template()
            self.assertEqual(action['type'], 'ir.actions.act_url')
            self.assertTrue(action['url'].endswith(path))
            self.assertTrue(self.sample(path))

    def test_templates_are_importable(self):
        """File mẫu tải từ hệ thống phải xem trước được (không lỗi cấu trúc)."""
        wiz = self.run_import('unit', self.sample('mau_don_vi.xlsx'), confirm=False)
        self.assertEqual(set(wiz.line_ids.mapped('action')), {'create'})
        self.run_import('unit', self.sample('du_lieu_don_vi_mau.xlsx'))
        wiz = self.run_import('staff', self.sample('mau_nhan_su.xlsx'), confirm=False)
        self.assertEqual(len(wiz.line_ids), 2)
