"""Quyền trực tiếp trên bộ tiêu chí KPI: chỉ nhóm Phụ trách có ACL; công ty khác không thấy."""
from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import KpiCase

MODELS = ('edu.hr.kpi.template', 'edu.hr.kpi.criterion', 'edu.hr.kpi.rating')


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestSecurity(KpiCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.scoped = cls._make_user('kpi_scoped', [env.ref('edu_hr.group_edu_hr_scoped_user').id])
        cls.internal = cls._make_user('kpi_internal', [env.ref('base.group_user').id])
        cls.lecturer = cls._make_user('kpi_lecturer', [env.ref('edu_hr.group_edu_hr_lecturer').id])
        cls.template = cls.make_template('Bộ kiểm tra quyền', weights=(100,))

    def test_acl_rows_exist_only_for_the_manager_group(self):
        for model in MODELS:
            rows = self.env['ir.model.access'].sudo().search([('model_id.model', '=', model)])
            self.assertEqual(rows.mapped('group_id'), self.env.ref('edu_hr.group_edu_hr_manager'), model)

    def test_other_users_have_no_direct_access(self):
        for user in (self.plain, self.scoped, self.internal, self.lecturer):
            for model in MODELS:
                with self.assertRaises(AccessError, msg='%s %s' % (user.login, model)):
                    self.env[model].with_user(user).search([])
            with self.assertRaises(AccessError):
                self.template.with_user(user).read(['name'])
            with self.assertRaises(AccessError):
                self.env['edu.hr.kpi.template'].with_user(user).create({'name': 'Lén', 'staff_group': 'staff'})
            with self.assertRaises(AccessError):
                self.template.with_user(user).write({'note': 'lén'})
            with self.assertRaises(AccessError):
                self.template.criterion_ids.with_user(user).read(['weight'])

    def test_manager_group_can_edit_drafts_but_not_publish(self):
        self.template.with_user(self.manager).write({'note': 'Phụ trách sửa nháp'})
        self.assertEqual(self.template.note, 'Phụ trách sửa nháp')
        with self.assertRaises(AccessError):
            self.template.with_user(self.manager).action_publish()

    def test_export_is_refused_for_other_users(self):
        for user in (self.lecturer, self.internal):
            with self.assertRaises(Exception):
                self.template.with_user(user).export_data(['name'])

    def test_record_rule_hides_other_company_templates(self):
        other = self.env['res.company'].create({'name': 'Công ty khác KPI'})
        hidden = self.Template.create({'name': 'Bộ công ty khác', 'staff_group': 'staff', 'company_id': other.id})
        self.assertNotIn(hidden, self.Template.with_user(self.manager).search([]))
        with self.assertRaises(AccessError):
            hidden.with_user(self.manager).read(['name'])
