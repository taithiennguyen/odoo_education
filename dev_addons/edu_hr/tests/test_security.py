from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import EduHrCase

SENSITIVE = ['civil_servant_no', 'tax_code', 'health_status', 'height', 'weight', 'blood_group',
             'staff_code', 'native_place', 'ethnicity_id', 'religion_id', 'work_status']


@tagged('post_install', '-at_install', 'edu_hr')
class TestSecurity(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.target = cls.env['hr.employee'].with_user(cls.manager).create({
            'name': 'Hồ sơ riêng',
            'staff_code': '0900',
            'work_email': '0900@t.vn',
            'is_lecturer': True,
            'tax_code': '123456789',
            'health_status': 'Tốt',
        })

    def test_manager_is_not_system_admin(self):
        self.assertFalse(self.manager.has_group('base.group_system'))
        self.assertFalse(self.manager.has_group('base.group_erp_manager'))
        self.assertTrue(self.manager.has_group('hr.group_hr_user'))
        self.assertFalse(self.manager.has_group('hr.group_hr_manager'))
        implied = self.env.ref('edu_hr.group_edu_hr_manager').all_implied_ids
        self.assertNotIn(self.env.ref('base.group_system'), implied)

    def test_plain_user_sees_public_directory_only(self):
        """Hành vi chuẩn Odoo 19: người dùng không có quyền hr.employee tìm được danh bạ công khai
        (qua hr.employee.public) nhưng mọi trường riêng đều bị từ chối. Kiểm riêng hai việc:
        (1) tìm kiếm trả danh sách; (2) đọc trực tiếp trường riêng của một hồ sơ bị chặn."""
        Emp = self.env['hr.employee'].with_user(self.plain)
        record = Emp.browse(self.target.id)
        # (1) Danh bạ công khai: tìm được, đọc được tên
        self.assertIn(self.target.id, Emp.search([]).ids)
        self.assertEqual(record.name, 'Hồ sơ riêng')
        # (2) Trường riêng: tất cả trường mới của edu_hr và vài trường nhạy cảm chuẩn của Odoo
        private = SENSITIVE + [
            'is_lecturer', 'is_staff', 'staff_role', 'faculty_id', 'position_title', 'position_id', 'degree_id',
            'academic_rank_id', 'lecturer_type_id', 'alias_name', 'contact_address',
            'work_status_date', 'work_status_reason',
            'birthday', 'private_phone', 'identification_id', 'bank_account_ids']
        for fname in private:
            with self.assertRaises(AccessError, msg='read ' + fname):
                record.read([fname])
        # Truy cập thuộc tính trên bản ghi mới (không dùng cache của lần đọc trước)
        for fname in ('staff_code', 'tax_code', 'health_status', 'work_status'):
            with self.assertRaises(AccessError, msg='attr ' + fname):
                Emp.browse(self.target.id)[fname]
        # Xuất dữ liệu trường riêng bị chặn
        self.assertDenied(lambda: record.export_data(['staff_code']), 'export')
        # Lọc/tìm theo trường riêng không dùng được để dò thông tin
        self.assertDenied(lambda: Emp.search([('staff_code', '=', '0900')]), 'search staff_code')
        self.assertDenied(lambda: Emp.search([('tax_code', '=', '123456789')]), 'search tax_code')
        # Ghi/tạo bị chặn
        with self.assertRaises(AccessError):
            record.write({'name': 'Hack'})
        with self.assertRaises(AccessError):
            Emp.create({'name': 'Hack'})

    def test_plain_user_cannot_read_versions_or_logs_or_catalogs(self):
        with self.assertRaises(AccessError):
            self.env['hr.version'].with_user(self.plain).search([])
        for model in ('edu.hr.audit.log', 'edu.hr.status.log', 'edu.hr.unit.type',
                      'edu.hr.degree', 'edu.hr.import.wizard', 'edu.hr.import.line'):
            with self.assertRaises(AccessError, msg=model):
                self.env[model].with_user(self.plain).search([])

    def test_public_model_does_not_expose_new_fields(self):
        fields_public = self.env['hr.employee.public']._fields
        for fname in SENSITIVE:
            self.assertNotIn(fname, fields_public, fname)
        # Người dùng thường vẫn dùng được danh bạ chuẩn (hr.employee.public)
        self.env['hr.employee.public'].with_user(self.plain).search([])

    def test_tax_code_hidden_from_form_but_data_kept(self):
        view = self.env['hr.employee'].with_user(self.manager).get_view(
            self.env.ref('hr.view_employee_form').id, 'form')
        self.assertNotIn('name="tax_code"', view['arch'])
        self.assertIn('name="position_id"', view['arch'])
        # Dữ liệu cũ không bị xóa
        self.assertEqual(self.target.sudo().tax_code, '123456789')

    def test_manager_can_work_on_profiles(self):
        Emp = self.env['hr.employee'].with_user(self.manager)
        found = Emp.search([('staff_code', '=', '0900')])
        self.assertEqual(found.tax_code, '123456789')
        found.write({'health_status': 'Khá'})
        self.assertEqual(found.health_status, 'Khá')

    def test_timeline_checks_record_and_group_before_reading(self):
        self.target.write({'user_id': self.plain.id})
        timeline = self.env['edu.hr.work.timeline'].with_user(self.plain)
        self.assertEqual(
            timeline.get_work_timeline(),
            self.target.with_user(self.manager).edu_hr_work_timeline(),
        )
        with self.assertRaises(AccessError):
            self.target.with_user(self.plain).edu_hr_work_timeline()

        other_company = self.env['res.company'].create({'name': 'Công ty ngoài phạm vi'})
        employee = self.env['hr.employee'].create({
            'name': 'Hồ sơ ngoài công ty', 'company_id': other_company.id,
        })
        with self.assertRaises(AccessError):
            employee.with_user(self.manager).edu_hr_work_timeline()

    def test_direct_reports_require_edu_hr_manager(self):
        hr_user = self._make_user('standard_hr', [self.env.ref('hr.group_hr_user').id])
        reports = self.env['ir.actions.report'].with_user(hr_user)
        for action in ('staff_list', 'resume'):
            with self.assertRaises(AccessError):
                reports._render_qweb_html(
                    'edu_hr.action_report_edu_hr_' + action, self.target.ids,
                )

    def test_linked_internal_user_without_edu_hr_role_cannot_read_private_profile(self):
        user = self._make_user('no_edu_hr_role', [self.env.ref('base.group_user').id])
        self.target.write({'user_id': user.id})
        for model, method in (
            ('edu.hr.personal.view', 'get_personal_page'),
            ('edu.hr.work.timeline', 'get_work_timeline'),
            ('edu.hr.report.service', 'get_resume_data'),
        ):
            with self.assertRaises(AccessError, msg=model):
                getattr(self.env[model].with_user(user), method)()

    def test_audit_and_status_logs_are_read_only_even_for_manager(self):
        log = self.env['edu.hr.audit.log'].with_user(self.manager).search(
            [('employee_id', '=', self.target.id)], limit=1)
        self.assertTrue(log)
        with self.assertRaises(AccessError):
            log.write({'new_value': 'sửa lén'})
        with self.assertRaises(AccessError):
            log.unlink()
        with self.assertRaises(AccessError):
            self.env['edu.hr.audit.log'].with_user(self.manager).create({
                'action': 'write', 'field_label': 'x'})
        with self.assertRaises(AccessError):
            self.env['edu.hr.status.log'].with_user(self.manager).create({
                'employee_id': self.target.id, 'status_to': 'active'})

    def test_manager_cannot_grant_system_or_create_users(self):
        other = self._make_user('other_target', [self.env.ref('base.group_user').id])
        system = self.env.ref('base.group_system')
        with self.assertRaises(AccessError):
            other.with_user(self.manager).write({'group_ids': [(4, system.id)]})
        with self.assertRaises(AccessError):
            self.manager.with_user(self.manager).write({'group_ids': [(4, system.id)]})
        with self.assertRaises(AccessError):
            self.env['res.users'].with_user(self.manager).create({
                'name': 'Tạo lén', 'login': 'tao_len@test.local'})
        self.assertFalse(other.has_group('base.group_system'))
        self.assertFalse(self.manager.has_group('base.group_system'))

    def test_only_manager_group_sees_menu(self):
        root = self.env.ref('edu_hr.menu_edu_hr_root')
        self.assertIn(self.env.ref('edu_hr.group_edu_hr_manager'), root.group_ids)
        visible = self.env['ir.ui.menu'].with_user(self.plain)._visible_menu_ids()
        self.assertNotIn(root.id, visible)
        visible_mgr = self.env['ir.ui.menu'].with_user(self.manager)._visible_menu_ids()
        self.assertIn(root.id, visible_mgr)

    def test_import_wizard_denied_for_plain_via_rpc_methods(self):
        wiz = self.env['edu.hr.import.wizard'].with_user(self.manager).create({'import_type': 'staff'})
        for method in ('action_preview', 'action_confirm', 'action_reset'):
            with self.assertRaises(AccessError, msg=method):
                getattr(wiz.with_user(self.plain), method)()
