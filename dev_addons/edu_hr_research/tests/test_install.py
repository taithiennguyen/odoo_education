from odoo.tests import tagged

from .common import ResearchCase


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestInstall(ResearchCase):

    def test_module_installed_after_edu_hr_and_models_exist(self):
        module = self.env['ir.module.module'].search([('name', '=', 'edu_hr_research')])
        self.assertEqual(module.state, 'installed')
        self.assertEqual(module.dependencies_id.mapped('name'), ['edu_hr'])
        for name in ('edu.hr.academic.year', 'edu.hr.research.group', 'edu.hr.research.activity',
                     'edu.hr.research.record', 'edu.hr.research.participant', 'edu.hr.research.service',
                     'edu.hr.research.summary', 'edu.hr.research.report', 'edu.hr.academic.year.log'):
            self.assertIn(name, self.env)

    def test_no_field_was_added_to_employee_or_new_group_created(self):
        employee_fields = self.env['hr.employee']._fields
        self.assertFalse([name for name in employee_fields if 'research' in name or 'nckh' in name])
        groups = self.env['res.groups'].search([('privilege_id.name', 'ilike', 'NCKH')])
        self.assertFalse(groups)
        xml_groups = self.env['ir.model.data'].search([
            ('module', '=', 'edu_hr_research'), ('model', '=', 'res.groups')])
        self.assertFalse(xml_groups)

    def test_no_attachment_support(self):
        """NCKH không có tệp đính kèm: không model nào dùng edu.hr.attachment.mixin."""
        for name in ('edu.hr.academic.year', 'edu.hr.research.group', 'edu.hr.research.activity',
                     'edu.hr.research.record', 'edu.hr.research.participant', 'edu.hr.research.summary',
                     'edu.hr.academic.year.log'):
            self.assertNotIn('edu.hr.attachment.mixin', self.env[name]._inherit or [])
            self.assertNotIn('attachment_ids', self.env[name]._fields)
