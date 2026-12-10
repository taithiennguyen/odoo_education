from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import ResearchCase

MODELS = ('edu.hr.academic.year', 'edu.hr.research.group', 'edu.hr.research.activity')


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestResearchSecurity(ResearchCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.scoped = cls._make_user('research_scoped', [env.ref('edu_hr.group_edu_hr_scoped_user').id])
        cls.internal = cls._make_user('research_internal', [env.ref('base.group_user').id])
        cls.year = cls._year(2090)
        cls.group = cls.Group.create({'name': 'Nhóm kiểm tra quyền'})
        cls.activity = cls.Activity.create({'group_id': cls.group.id, 'name': 'Loại kiểm tra', 'standard_hours': 10})

    def test_acl_rows_exist_only_for_the_manager_group(self):
        for model in MODELS:
            rows = self.env['ir.model.access'].sudo().search([('model_id.model', '=', model)])
            self.assertEqual(rows.mapped('group_id'), self.env.ref('edu_hr.group_edu_hr_manager'), model)
            self.assertEqual(set(rows.mapped(lambda row: (row.perm_read, row.perm_write, row.perm_create, row.perm_unlink))),
                             {(True, True, True, True)})

    def test_lecturers_staff_scoped_and_plain_users_have_no_direct_access(self):
        for user in (self.plain, self.scoped, self.internal):
            for model in MODELS:
                records = self.env[model].with_user(user)
                with self.assertRaises(AccessError, msg='%s %s' % (user.login, model)):
                    records.search([])
                with self.assertRaises(AccessError):
                    records.search_count([])
                with self.assertRaises(AccessError):
                    records.create({'name': 'x'})
            with self.assertRaises(AccessError):
                self.year.with_user(user).read(['name'])
            with self.assertRaises(AccessError):
                self.activity.with_user(user).write({'name': 'sửa'})
            with self.assertRaises(UserError):        # AccessError cũng là UserError; người dùng thường chưa có quyền xuất dữ liệu
                self.activity.with_user(user).export_data(['name'])
            with self.assertRaises(AccessError):
                self.env['edu.hr.research.activity'].with_user(user)._read_group([], ['group_id'], ['__count'])

    def test_manager_group_has_full_catalog_access(self):
        year = self.Year.with_user(self.manager).create({
            'name': '2091-2092', 'date_start': '2091-08-22', 'date_end': '2092-07-15'})
        year.write({'date_end': '2092-07-14'})
        group = self.Group.with_user(self.manager).create({'name': 'Nhóm do Phụ trách tạo'})
        activity = self.Activity.with_user(self.manager).create({'group_id': group.id, 'name': 'Loại mới'})
        activity.unlink()
        group.unlink()
        year.unlink()

    def test_manager_without_admin_cannot_lock_a_year(self):
        with self.assertRaises(AccessError):
            self.year.with_user(self.manager).action_lock()
        self.assertEqual(self.year.state, 'open')

    def test_company_rule_hides_other_company_catalogs(self):
        other = self.env['res.company'].create({'name': 'Công ty khác (thử NCKH)'})
        foreign_year = self._year(2095, company_id=other.id)
        shared_year = self._year(2096, company_id=False)
        foreign_group = self.Group.create({'name': 'Nhóm công ty khác', 'company_id': other.id})
        foreign_activity = self.Activity.create({'group_id': foreign_group.id, 'name': 'Loại khác', 'company_id': other.id})
        visible = self.Year.with_user(self.manager).search([])
        self.assertIn(self.year, visible)
        self.assertIn(shared_year, visible)
        self.assertNotIn(foreign_year, visible)
        self.assertNotIn(foreign_group, self.Group.with_user(self.manager).search([]))
        self.assertNotIn(foreign_activity, self.Activity.with_user(self.manager).search([]))
        with self.assertRaises(AccessError):
            foreign_year.with_user(self.manager).read(['name'])
