"""Giai đoạn A1b: ánh xạ loại đơn vị -> chức danh quản lý (mã QL) của Trưởng/Phó (Phụ lục I, bảng B của doc 21).

- Mỗi loại đơn vị có `head_position_id` / `deputy_position_id` (chức vụ đã gắn mã QL).
- Ngoại lệ ghi ở mức đơn vị: Văn phòng Đảng ủy (mã VP-DANGUY, loại Phòng) dùng QL38/QL48 thay vì QL33/QL43.
- `hr.department._edu_manager_positions()` trả (chức danh Trưởng, chức danh Phó): ghi đè mức đơn vị thắng loại đơn vị.
Chức danh lấy ở đây chỉ là NHÃN và mã QL hiển thị; không cấp quyền (quyền vẫn do vai/`scope.grant`).
"""
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged

from .common import EduHrCase

# Phụ lục B của doc 21: loại đơn vị (xml_id) -> (mã QL Trưởng, mã QL Phó).
EXPECTED = {
    'unit_type_bgh': ('QL10', 'QL20'),
    'unit_type_khoa': ('QL31', 'QL41'),
    'unit_type_vien': ('QL32', 'QL42'),
    'unit_type_phong': ('QL33', 'QL43'),
    'unit_type_ban': ('QL34', 'QL44'),
    'unit_type_tram_y_te': ('QL35', 'QL45'),
    'unit_type_trung_tam': ('QL36', 'QL46'),
    'unit_type_phan_hieu': ('QL37', 'QL47'),
    'unit_type_tap_chi': ('QL39', 'QL49'),
    'unit_type_bo_mon': ('QL50', 'QL60'),
}
NOT_MAPPED = ('unit_type_truong', 'unit_type_thu_vien')


@tagged('post_install', '-at_install', 'edu_hr')
class TestUnitManagerPositions(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.UnitType = cls.env['edu.hr.unit.type']
        cls.Dept = cls.env['hr.department']

    def unit_type(self, xmlid):
        return self.env.ref('edu_hr.%s' % xmlid)

    def position(self, code):
        return self.env['edu.hr.position'].search([('vtvl_id.code', '=', code)])

    def make_dept(self, name, type_xmlid, code=None, parent=None, **extra):
        vals = {'name': name, 'unit_type_id': self.unit_type(type_xmlid).id, 'unit_code': code,
                'parent_id': parent.id if parent else False, **extra}
        return self.Dept.with_user(self.manager).create(vals)

    @staticmethod
    def codes(positions):
        head, deputy = positions
        return (head.vtvl_id.code or None, deputy.vtvl_id.code or None)

    # ---- dữ liệu nền: mỗi loại ra đúng chức danh (Phụ lục B) ------------------------------------------
    def test_every_unit_type_maps_to_the_right_ql_codes(self):
        for xmlid, expected in EXPECTED.items():
            with self.subTest(unit_type=xmlid):
                unit_type = self.unit_type(xmlid)
                self.assertEqual((unit_type.head_position_id.vtvl_id.code, unit_type.deputy_position_id.vtvl_id.code),
                                 expected)

    def test_types_outside_appendix_b_have_no_mapping(self):
        for xmlid in NOT_MAPPED:
            with self.subTest(unit_type=xmlid):
                unit_type = self.unit_type(xmlid)
                self.assertFalse(unit_type.head_position_id)
                self.assertFalse(unit_type.deputy_position_id)

    def test_department_resolves_by_its_type(self):
        for xmlid, expected in EXPECTED.items():
            with self.subTest(unit_type=xmlid):
                if xmlid == 'unit_type_bo_mon':
                    khoa = self.make_dept('Khoa thử %s' % xmlid, 'unit_type_khoa', code='KT-%s' % xmlid.upper())
                    dept = self.make_dept('Đơn vị thử %s' % xmlid, xmlid, code='DV-%s' % xmlid.upper(), parent=khoa)
                else:
                    dept = self.make_dept('Đơn vị thử %s' % xmlid, xmlid, code='DV-%s' % xmlid.upper())
                self.assertEqual(self.codes(dept._edu_manager_positions()), expected)

    def test_department_without_mapping_returns_empty_pair(self):
        dept = self.make_dept('Thư viện thử', 'unit_type_thu_vien', code='TV-THU')
        head, deputy = dept._edu_manager_positions()
        self.assertFalse(head)
        self.assertFalse(deputy)
        no_type = self.Dept.with_user(self.manager).create({'name': 'Chưa có loại', 'unit_code': 'NO-TYPE'})
        self.assertEqual(self.codes(no_type._edu_manager_positions()), (None, None))

    # ---- ngoại lệ mức đơn vị -----------------------------------------------------------------------
    def test_vp_danguy_uses_ql38_ql48_although_type_is_phong(self):
        danguy = self.make_dept('Văn phòng Đảng ủy', 'unit_type_phong', code='VP-DANGUY')
        self.assertEqual(self.codes(danguy._edu_manager_positions()), ('QL38', 'QL48'))
        other = self.make_dept('Phòng khác', 'unit_type_phong', code='P-KHAC')
        self.assertEqual(self.codes(other._edu_manager_positions()), ('QL33', 'QL43'))

    def test_exception_is_applied_on_create_in_any_case_and_through_import(self):
        lower = self.make_dept('Văn phòng Đảng ủy', 'unit_type_phong', code=' vp-danguy ')
        self.assertEqual(lower.unit_code, 'VP-DANGUY')
        self.assertEqual(lower.head_position_id.vtvl_id.code, 'QL38')
        self.assertEqual(lower.deputy_position_id.vtvl_id.code, 'QL48')

    def test_exception_is_applied_when_code_is_set_later(self):
        dept = self.make_dept('Văn phòng Đảng ủy', 'unit_type_phong')
        self.assertEqual(self.codes(dept._edu_manager_positions()), ('QL33', 'QL43'))
        dept.with_user(self.manager).write({'unit_code': 'VP-DANGUY'})
        self.assertEqual(self.codes(dept._edu_manager_positions()), ('QL38', 'QL48'))

    def test_explicit_override_wins_over_type_and_clearing_falls_back(self):
        dept = self.make_dept('Phòng thử', 'unit_type_phong', code='P-THU')
        dept.with_user(self.manager).write({'head_position_id': self.position('QL36').id})
        self.assertEqual(self.codes(dept._edu_manager_positions()), ('QL36', 'QL43'))
        dept.with_user(self.manager).write({'head_position_id': False})
        self.assertEqual(self.codes(dept._edu_manager_positions()), ('QL33', 'QL43'))

    def test_changing_the_type_changes_the_resolved_positions(self):
        dept = self.make_dept('Đơn vị đổi loại', 'unit_type_phong', code='DV-DOI')
        dept.with_user(self.manager).write({'unit_type_id': self.unit_type('unit_type_trung_tam').id})
        self.assertEqual(self.codes(dept._edu_manager_positions()), ('QL36', 'QL46'))

    def test_shipped_sample_units_all_resolve_except_the_root_school(self):
        self.import_units()
        units = self.Dept.search([('unit_code', '!=', False)])
        self.assertTrue(units)
        unresolved = units.filtered(lambda unit: not all(unit._edu_manager_positions()))
        self.assertEqual(set(unresolved.mapped('unit_type_id.name')), {'Trường'})

    # ---- ràng buộc -----------------------------------------------------------------------------------
    def test_position_must_have_a_ql_code(self):
        secretary = self.env.ref('edu_hr.position_thu_ky_khoa')
        self.assertFalse(secretary.vtvl_id)
        with self.assertRaises(ValidationError):
            self.unit_type('unit_type_thu_vien').with_user(self.manager).write({'head_position_id': secretary.id})
        dept = self.make_dept('Phòng thử 2', 'unit_type_phong', code='P-THU2')
        with self.assertRaises(ValidationError):
            dept.with_user(self.manager).write({'deputy_position_id': secretary.id})

    def test_head_and_deputy_must_differ(self):
        with self.assertRaises(ValidationError):
            self.unit_type('unit_type_thu_vien').with_user(self.manager).write({
                'head_position_id': self.position('QL33').id, 'deputy_position_id': self.position('QL33').id})
        dept = self.make_dept('Phòng thử 3', 'unit_type_phong', code='P-THU3')
        with self.assertRaises(ValidationError):
            dept.with_user(self.manager).write({
                'head_position_id': self.position('QL36').id, 'deputy_position_id': self.position('QL36').id})

    # ---- thiết lập dữ liệu nền (cài mới và nâng cấp) ---------------------------------------------------
    def test_apply_defaults_is_idempotent_and_keeps_manual_changes(self):
        khoa = self.unit_type('unit_type_khoa')
        khoa.with_user(self.manager).write({'head_position_id': self.position('QL36').id})
        phong = self.unit_type('unit_type_phong')
        phong.sudo().write({'head_position_id': False, 'deputy_position_id': False})
        self.UnitType._edu_apply_manager_position_defaults()
        self.UnitType._edu_apply_manager_position_defaults()
        self.assertEqual(khoa.head_position_id.vtvl_id.code, 'QL36')      # sửa tay được giữ
        self.assertEqual((phong.head_position_id.vtvl_id.code, phong.deputy_position_id.vtvl_id.code),
                         ('QL33', 'QL43'))                                 # ô trống được điền lại

    def test_apply_defaults_fills_exception_on_existing_departments(self):
        danguy = self.make_dept('Văn phòng Đảng ủy', 'unit_type_phong', code='VP-DANGUY')
        danguy.sudo().write({'head_position_id': False, 'deputy_position_id': False})
        self.assertEqual(self.codes(danguy._edu_manager_positions()), ('QL33', 'QL43'))
        self.Dept._edu_apply_manager_position_defaults()
        self.assertEqual(self.codes(danguy._edu_manager_positions()), ('QL38', 'QL48'))

    def test_upgrade_script_fills_an_old_database(self):
        """Mô phỏng DB cũ (trước A1b): loại đơn vị trống, đơn vị Đảng ủy đã nhập; chạy đúng tệp migration."""
        import importlib.util
        from odoo.tools import file_path
        spec = importlib.util.spec_from_file_location(
            'edu_hr_mig_2_15_0', file_path('edu_hr/migrations/19.0.2.15.0/post-migrate.py'))
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        self.UnitType.with_context(active_test=False).search([]).sudo().write(
            {'head_position_id': False, 'deputy_position_id': False})
        danguy = self.make_dept('Văn phòng Đảng ủy', 'unit_type_phong', code='VP-DANGUY')
        danguy.sudo().write({'head_position_id': False, 'deputy_position_id': False})
        manual = self.make_dept('Phòng chỉnh tay', 'unit_type_phong', code='P-TAY',
                                head_position_id=self.position('QL36').id)
        migration.migrate(self.env.cr, '19.0.2.14.0')
        for xmlid, expected in EXPECTED.items():
            unit_type = self.unit_type(xmlid)
            self.assertEqual((unit_type.head_position_id.vtvl_id.code, unit_type.deputy_position_id.vtvl_id.code),
                             expected, xmlid)
        for xmlid in NOT_MAPPED:
            self.assertFalse(self.unit_type(xmlid).head_position_id)
        self.assertEqual(self.codes(danguy._edu_manager_positions()), ('QL38', 'QL48'))
        self.assertEqual(manual.head_position_id.vtvl_id.code, 'QL36')    # chỉnh tay được giữ
        migration.migrate(self.env.cr, '19.0.2.14.0')                     # chạy lặp không đổi gì
        self.assertEqual(self.codes(danguy._edu_manager_positions()), ('QL38', 'QL48'))

    # ---- quyền và giao diện --------------------------------------------------------------------------
    def test_only_hr_manager_may_change_the_type_mapping(self):
        with self.assertRaises(AccessError):
            self.unit_type('unit_type_khoa').with_user(self.plain).write({'head_position_id': False})

    def test_mapping_does_not_grant_any_scope_role(self):
        before = self.env['edu.hr.scope.grant'].with_context(active_test=False).search_count([])
        self.make_dept('Phòng không cấp quyền', 'unit_type_phong', code='P-KCQ')
        self.assertEqual(self.env['edu.hr.scope.grant'].with_context(active_test=False).search_count([]), before)

    def test_views_show_the_mapping_fields(self):
        for xmlid, fields in (('edu_hr.view_unit_type_list', ('head_position_id', 'deputy_position_id')),
                              ('edu_hr.view_department_form_edu_hr', ('head_position_id', 'deputy_position_id'))):
            arch = self.env.ref(xmlid).arch_db
            for name in fields:
                self.assertIn('name="%s"' % name, arch)
