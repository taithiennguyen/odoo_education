from datetime import timedelta

from psycopg2 import IntegrityError

from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import EduHrCase, FROZEN_TODAY


@tagged('post_install', '-at_install', 'edu_hr')
class TestEmployee(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')   # chuyển sang nghỉ việc/hưu chỉ dành cho Admin kiêm Phụ trách

    def _create(self, code, email=None, **extra):
        vals = {
            'name': 'NV %s' % code,
            'staff_code': code,
            'work_email': email or '%s@test.vn' % code,
            'is_lecturer': True,
        }
        vals.update(extra)
        return self.env['hr.employee'].with_user(self.manager).create(vals)

    def test_unmanaged_employee_is_not_affected(self):
        """Luồng chuẩn (Odoo/OpenEduCat) tạo hr.employee không có mã/loại vẫn chạy."""
        emp = self.env['hr.employee'].create({'name': 'Nhân viên cũ'})
        self.assertFalse(emp.staff_code)
        self.assertFalse(emp.staff_role)
        self.assertEqual(emp.work_status, 'active')
        self.assertFalse(self.env['edu.hr.audit.log'].search([('employee_id', '=', emp.id)]))

    def test_staff_role_compute_and_flags_constraint(self):
        emp = self._create('9001')
        self.assertEqual(emp.staff_role, 'lecturer')
        emp.is_staff = True
        self.assertEqual(emp.staff_role, 'both')
        emp.is_lecturer = False
        self.assertEqual(emp.staff_role, 'staff')
        with self.assertRaises(ValidationError):
            emp.is_staff = False
        with self.assertRaises(ValidationError):
            self.env['hr.employee'].create({'name': 'X', 'staff_code': '9002', 'work_email': 'x@t.vn'})

    def test_staff_code_unique(self):
        self._create('9001')
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self._create('9001', email='other@test.vn')

    def test_email_unique_case_insensitive(self):
        self._create('9001', email='a@test.vn')
        with self.assertRaises(ValidationError):
            self._create('9002', email='A@TEST.VN')
        emp = self._create('9003', email='  Mixed@Test.VN ')
        self.assertEqual(emp.work_email, 'mixed@test.vn')

    def test_email_format(self):
        with self.assertRaises(ValidationError):
            self._create('9001', email='khong-hop-le')

    def test_resigned_requires_date_and_reason(self):
        with self.assertRaises(ValidationError):
            self._create('9001', work_status='resigned')
        with self.assertRaises(ValidationError):
            self._create('9002', work_status='resigned', work_status_date=FROZEN_TODAY)
        with self.assertRaises(ValidationError):
            self._create('9003', work_status='retired', work_status_reason='Đủ tuổi')

    def test_future_status_date_rejected(self):
        future = FROZEN_TODAY + timedelta(days=5)
        with self.assertRaises(ValidationError):
            self._create('9001', work_status='resigned', work_status_date=future,
                         work_status_reason='Thôi việc')

    def test_resign_archives_and_logs(self):
        emp = self._create('9001')
        emp.with_user(self.admin).write({
            'work_status': 'resigned',
            'work_status_date': FROZEN_TODAY - timedelta(days=1),
            'work_status_reason': 'Thôi việc',
        })
        self.assertFalse(emp.active)
        self.assertEqual(emp.departure_date, FROZEN_TODAY - timedelta(days=1))
        self.assertEqual(emp.departure_reason_id, self.env.ref('hr.departure_resigned'))
        # Hồ sơ vẫn tra cứu được khi bỏ lọc lưu trữ
        found = self.env['hr.employee'].with_user(self.manager).with_context(active_test=False).search(
            [('staff_code', '=', '9001')])
        self.assertEqual(found, emp)
        log = self.env['edu.hr.status.log'].search([('employee_id', '=', emp.id)])
        self.assertEqual(len(log), 1)
        self.assertEqual((log.status_from, log.status_to), ('active', 'resigned'))
        self.assertEqual(log.effective_date, FROZEN_TODAY - timedelta(days=1))
        self.assertTrue(log.create_date)
        self.assertEqual(log.user_id, self.admin)

    def test_retire_uses_retired_reason(self):
        emp = self._create('9001')
        emp.with_user(self.admin).write({
            'work_status': 'retired',
            'work_status_date': FROZEN_TODAY,
            'work_status_reason': 'Đủ tuổi nghỉ hưu',
        })
        self.assertFalse(emp.active)
        self.assertEqual(emp.departure_reason_id, self.env.ref('hr.departure_retired'))

    def test_return_to_active_unarchives(self):
        emp = self._create('9001')
        emp.with_user(self.admin).write({
            'work_status': 'resigned',
            'work_status_date': FROZEN_TODAY,
            'work_status_reason': 'Thôi việc',
        })
        self.assertFalse(emp.active)
        emp.with_user(self.admin).write({'work_status': 'active'})
        self.assertTrue(emp.active)
        self.assertEqual(emp.work_status, 'active')
        self.assertEqual(len(self.env['edu.hr.status.log'].search([('employee_id', '=', emp.id)])), 2)

    def test_on_leave_does_not_archive(self):
        emp = self._create('9001')
        emp.write({'work_status': 'on_leave'})
        self.assertTrue(emp.active)
        self.assertEqual(emp.work_status, 'on_leave')

    def test_audit_log_records_old_new_user(self):
        emp = self._create('9001')
        created = self.env['edu.hr.audit.log'].search([('employee_id', '=', emp.id)])
        self.assertEqual(created.mapped('action'), ['create'])
        emp.with_user(self.manager).write({'alias_name': 'An', 'native_place': 'Huế'})
        emp.with_user(self.manager).write({'alias_name': 'Bình'})
        logs = self.env['edu.hr.audit.log'].search(
            [('employee_id', '=', emp.id), ('field_name', '=', 'alias_name')], order='id')
        self.assertEqual([(l.old_value, l.new_value) for l in logs], [('', 'An'), ('An', 'Bình')])
        for log in logs:
            self.assertEqual(log.user_id, self.manager)
            self.assertTrue(log.create_date)
        native = self.env['edu.hr.audit.log'].search(
            [('employee_id', '=', emp.id), ('field_name', '=', 'native_place')])
        self.assertEqual(native.new_value, 'Huế')

    def test_audit_no_log_when_value_unchanged(self):
        emp = self._create('9001', alias_name='An')
        before = self.env['edu.hr.audit.log'].search_count([('employee_id', '=', emp.id)])
        emp.write({'alias_name': 'An'})
        self.assertEqual(self.env['edu.hr.audit.log'].search_count([('employee_id', '=', emp.id)]), before)

    def test_next_staff_code(self):
        """Mã kế tiếp = số lớn nhất hiện có + 1 (không phụ thuộc DB trống hay có dữ liệu)."""
        baseline = int(self.env['hr.employee']._edu_next_staff_code())
        self._create('0809')
        self.assertEqual(self.env['hr.employee']._edu_next_staff_code(), '%04d' % max(
            baseline, 810))
        self._create('ABC')
        self.assertEqual(self.env['hr.employee']._edu_next_staff_code(), '%04d' % max(
            baseline, 810))

    # ------------------------------------------------------------------
    # Đợt B: CCCD duy nhất giữa các hồ sơ, email kiểm bằng một truy vấn, che CCCD/MST trong nhật ký
    # ------------------------------------------------------------------
    def test_identification_unique_between_employees(self):
        self._create('9201', identification_id='079123456789')
        with self.assertRaises(ValidationError):
            self._create('9202', identification_id='079123456789')
        # So khớp sau khi bỏ khoảng trắng đầu/cuối, không phân biệt hoa/thường
        with self.assertRaises(ValidationError):
            self._create('9203', identification_id=' 079123456789 ')
        other = self._create('9204', identification_id='079000000001')
        with self.assertRaises(ValidationError):
            other.write({'identification_id': '079123456789'})

    def test_identification_blank_is_allowed_many_times(self):
        self._create('9211')
        self._create('9212', identification_id=False)
        self._create('9213', identification_id='   ')

    def test_identification_counts_archived_employees(self):
        old = self._create('9221', identification_id='079555555555')
        # Từ Đợt C, lưu trữ hồ sơ có mã (xóa mềm) chỉ do Admin hoặc Trưởng/phó trong đơn vị thực hiện.
        old.with_user(self.env.ref('base.user_admin')).action_archive()
        self.assertFalse(old.active)
        with self.assertRaises(ValidationError):
            self._create('9222', identification_id='079555555555')

    def test_identification_same_employee_new_version_is_allowed(self):
        emp = self._create('9231', identification_id='079777777777')
        emp.create_version({'date_version': FROZEN_TODAY + timedelta(days=3)})
        emp.write({'alias_name': 'Vẫn ghi được'})

    def test_identification_not_enforced_for_unmanaged_employee(self):
        """Hồ sơ không do edu_hr quản lý (không có mã nhân sự) không bị ràng buộc mới."""
        self._create('9241', identification_id='079888888888')
        self.env['hr.employee'].create({'name': 'Luồng chuẩn', 'identification_id': '079888888888'})

    def test_email_check_does_not_treat_underscore_as_wildcard(self):
        self._create('9251', email='a_b@test.vn')
        self._create('9252', email='axb@test.vn')       # không được coi là trùng a_b@test.vn
        with self.assertRaises(ValidationError):
            self._create('9253', email='A_B@test.vn')

    def test_audit_masks_identification_and_tax_code(self):
        emp = self._create('9261', identification_id='079111111111', tax_code='0123456789')
        emp.write({'identification_id': '079222222222', 'tax_code': '0987654321'})
        logs = self.env['edu.hr.audit.log'].search([
            ('employee_id', '=', emp.id), ('field_name', 'in', ['identification_id', 'tax_code'])])
        self.assertEqual(set(logs.mapped('field_name')), {'identification_id', 'tax_code'})
        for log in logs:
            for value in (log.old_value, log.new_value):
                self.assertNotRegex(value or '', r'\d{5,}', 'Nhật ký không được chứa nguyên số CCCD/MST')
        cccd = logs.filtered(lambda l: l.field_name == 'identification_id')
        self.assertTrue(cccd.new_value.endswith('222'))
