from odoo.tests import tagged

from .common import KpiCase


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestInstall(KpiCase):

    def test_module_installed_after_research_and_models_exist(self):
        module = self.env['ir.module.module'].search([('name', '=', 'edu_hr_kpi')])
        self.assertEqual(module.state, 'installed')
        self.assertEqual(module.dependencies_id.mapped('name'), ['edu_hr_research'])
        for name in ('edu.hr.kpi.template', 'edu.hr.kpi.criterion', 'edu.hr.kpi.rating', 'edu.hr.kpi.period',
                     'edu.hr.kpi.sheet', 'edu.hr.kpi.sheet.line', 'edu.hr.kpi.line.research', 'edu.hr.kpi.service'):
            self.assertIn(name, self.env)

    def test_no_field_was_added_to_employee_or_new_group_created(self):
        self.assertFalse([name for name in self.env['hr.employee']._fields if 'kpi' in name])
        xml_groups = self.env['ir.model.data'].search([('module', '=', 'edu_hr_kpi'), ('model', '=', 'res.groups')])
        self.assertFalse(xml_groups)

    def test_no_attachment_and_no_sample_templates(self):
        for name in ('edu.hr.kpi.template', 'edu.hr.kpi.criterion', 'edu.hr.kpi.rating', 'edu.hr.kpi.period',
                     'edu.hr.kpi.sheet', 'edu.hr.kpi.sheet.line'):
            self.assertNotIn('edu.hr.attachment.mixin', self.env[name]._inherit or [])
            self.assertNotIn('attachment_ids', self.env[name]._fields)
        self.assertFalse(self.Template.search([]))            # không có bộ tiêu chí minh họa (Q6)
