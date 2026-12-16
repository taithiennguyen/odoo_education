"""Dữ liệu nền (noupdate) của chức vụ và loại đơn vị, và quyền tự cấp theo chức vụ nền (11/12/2026).

Danh sách 13 chức vụ và 3 loại đơn vị bổ sung lấy từ `odoo_education` cũ (chỉ đọc); từ 12/12/2026 căn chỉnh theo Phụ lục I: đổi tên 6 chức vụ, thêm 10 chức vụ (23) và 2 loại đơn vị (12); Đợt 2.21 thêm chức vụ "Chuyên viên" (24). Cài mới KHÔNG chạy migration, nên
danh mục chức vụ chỉ có khi dữ liệu nền nằm trong `data/edu_hr_data.xml`; thiếu nó thì quyết định "Lên chức vụ" không tự cấp quyền.
"""
from freezegun import freeze_time

from odoo.tests import tagged

from .common import EduHrCase
from .test_scope_auto_transfer import NOW, ScopeAutoCase

POSITIONS = {
    'position_giam_doc_trung_tam': ('Giám đốc Trung tâm', 'truong_don_vi'),
    'position_hieu_truong': ('Hiệu trưởng', 'ban_giam_hieu'),
    'position_pho_bo_mon': ('Phó Trưởng bộ môn', 'pho_don_vi'),
    'position_pho_giam_doc_trung_tam': ('Phó Giám đốc Trung tâm', 'pho_don_vi'),
    'position_pho_hieu_truong': ('Phó Hiệu trưởng', 'ban_giam_hieu'),
    'position_pho_khoa': ('Phó Trưởng khoa', 'pho_don_vi'),
    'position_pho_phong': ('Phó Trưởng phòng', 'pho_don_vi'),
    'position_truong_bo_mon': ('Trưởng bộ môn', 'truong_don_vi'),
    'position_truong_khoa': ('Trưởng khoa', 'truong_don_vi'),
    'position_truong_phong': ('Trưởng phòng', 'truong_don_vi'),
    'position_vien_pho': ('Phó Viện trưởng', 'pho_don_vi'),
    'position_vien_truong': ('Viện trưởng', 'truong_don_vi'),
    'position_thu_ky_khoa': ('Thư ký khoa', 'thu_ky'),
    # Căn chỉnh Phụ lục I (12/12/2026): 10 chức vụ bổ sung
    'position_truong_ban': ('Trưởng ban', 'truong_don_vi'),
    'position_pho_truong_ban': ('Phó Trưởng ban', 'pho_don_vi'),
    'position_truong_tram_y_te': ('Trưởng trạm Y tế', 'truong_don_vi'),
    'position_pho_truong_tram_y_te': ('Phó Trưởng trạm Y tế', 'pho_don_vi'),
    'position_giam_doc_phan_hieu': ('Giám đốc Phân hiệu', 'truong_don_vi'),
    'position_pho_giam_doc_phan_hieu': ('Phó Giám đốc Phân hiệu', 'pho_don_vi'),
    'position_chanh_van_phong_dang_uy': ('Chánh văn phòng Đảng ủy', 'truong_don_vi'),
    'position_pho_chanh_van_phong_dang_uy': ('Phó Chánh văn phòng Đảng ủy', 'pho_don_vi'),
    'position_tong_bien_tap': ('Tổng biên tập Tạp chí khoa học', 'truong_don_vi'),
    'position_pho_tong_bien_tap': ('Phó Tổng biên tập Tạp chí khoa học', 'pho_don_vi'),
    # Đợt 2.21 (T6): chức vụ không quản lý, chỉ dùng cho kiêm nhiệm chuyên viên
    'position_chuyen_vien': ('Chuyên viên', 'khac'),
}
MANAGEMENT_POSITIONS = {xmlid: value for xmlid, value in POSITIONS.items() if value[1] != 'khac'}
UNIT_TYPES = {
    'unit_type_truong': ('Trường', False), 'unit_type_khoa': ('Khoa', True), 'unit_type_vien': ('Viện', True),
    'unit_type_bo_mon': ('Bộ môn', False), 'unit_type_phong': ('Phòng', False), 'unit_type_ban': ('Ban', False),
    'unit_type_trung_tam': ('Trung tâm', False), 'unit_type_thu_vien': ('Thư viện', False),
    'unit_type_tram_y_te': ('Trạm Y tế', False), 'unit_type_bgh': ('BGH', False),
    'unit_type_phan_hieu': ('Phân hiệu', False), 'unit_type_tap_chi': ('Tạp chí', False),
}


@tagged('post_install', '-at_install', 'edu_hr')
class TestBaseCatalogData(EduHrCase):

    def test_twenty_four_positions_with_hints_come_from_module_data(self):
        for xmlid, (name, hint) in POSITIONS.items():
            with self.subTest(xmlid=xmlid):
                position = self.env.ref('edu_hr.' + xmlid)
                self.assertEqual((position.name, position.permission_hint, position.active), (name, hint, True))
        data = self.env['ir.model.data'].search([('module', '=', 'edu_hr'), ('model', '=', 'edu.hr.position')])
        self.assertEqual(set(data.mapped('name')), set(POSITIONS))

    def test_twelve_unit_types_and_only_khoa_vien_are_faculty_level(self):
        for xmlid, (name, faculty) in UNIT_TYPES.items():
            with self.subTest(xmlid=xmlid):
                unit_type = self.env.ref('edu_hr.' + xmlid)
                self.assertEqual((unit_type.name, bool(unit_type.is_faculty)), (name, faculty))
        data = self.env['ir.model.data'].search([('module', '=', 'edu_hr'), ('model', '=', 'edu.hr.unit.type')])
        self.assertEqual(set(data.mapped('name')), set(UNIT_TYPES))

    def test_base_data_is_noupdate_so_manual_edits_survive_upgrades(self):
        data = self.env['ir.model.data'].search([
            ('module', '=', 'edu_hr'), ('model', 'in', ('edu.hr.position', 'edu.hr.unit.type'))])
        self.assertEqual(len(data), len(POSITIONS) + len(UNIT_TYPES))
        self.assertTrue(all(data.mapped('noupdate')))

    def test_profile_can_be_saved_without_a_position(self):
        """Chức vụ không bắt buộc: tạo và sửa hồ sơ khi để trống, rồi gỡ chức vụ đã chọn."""
        employee = self.env['hr.employee'].create({'name': 'Không chức vụ', 'staff_code': 'NP-001', 'is_lecturer': True})
        self.assertFalse(employee.position_id)
        employee.write({'position_id': self.env.ref('edu_hr.position_truong_khoa').id})
        self.assertEqual(employee.position_title, 'Trưởng khoa')
        employee.write({'position_id': False})
        self.assertFalse(employee.position_id)
        self.assertFalse(employee.position_title)

    def test_catalog_lookup_finds_the_base_position_case_insensitively(self):
        Position = self.env['edu.hr.position']
        self.assertEqual(Position._edu_find(' trưởng  KHOA '), self.env.ref('edu_hr.position_truong_khoa'))
        self.assertEqual(Position._edu_find('hiệu trưởng'), self.env.ref('edu_hr.position_hieu_truong'))


@tagged('post_install', '-at_install', 'edu_hr')
class TestBasePositionsGrantRoles(ScopeAutoCase):
    """Quyết định "Lên chức vụ" đến từng chức vụ nền cấp đúng vai, đúng đơn vị (dữ liệu nền, không tự tạo chức vụ; mọi chức vụ nền đều có vai)."""

    @freeze_time(NOW)
    def test_each_base_position_grants_the_documented_role_or_nothing(self):
        Dept = self.env['hr.department']

        def new_unit(name, kind):
            return Dept.create({'name': name, 'company_id': self.env.company.id,
                                'unit_type_id': self.env.ref('edu_hr.unit_type_' + kind).id})

        unit_for = {
            'ban': new_unit('Ban nền', 'ban'), 'tram_y_te': new_unit('Trạm Y tế nền', 'tram_y_te'),
            'phan_hieu': new_unit('Phân hiệu nền', 'phan_hieu'), 'tap_chi': new_unit('Tạp chí nền', 'tap_chi'),
            'khoa': self.faculty, 'bo_mon': self.subject, 'trung_tam': self.center,
            'phong': Dept.create({'name': 'Phòng nền', 'company_id': self.env.company.id,
                                  'unit_type_id': self.env.ref('edu_hr.unit_type_phong').id}),
            # B1: Chánh Văn phòng Đảng ủy (QL38/QL48) chỉ hợp lệ ở đơn vị ngoại lệ VP-DANGUY (A1b), không ở Phòng thường
            'phong_dang': Dept.create({'name': 'Văn phòng Đảng ủy nền', 'unit_code': 'VP-DANGUY',
                                       'company_id': self.env.company.id,
                                       'unit_type_id': self.env.ref('edu_hr.unit_type_phong').id}),
            'vien': Dept.create({'name': 'Viện nền', 'company_id': self.env.company.id,
                                 'unit_type_id': self.env.ref('edu_hr.unit_type_vien').id}),
        }
        cases = {
            'position_giam_doc_trung_tam': ('trung_tam', 'head_center'),
            'position_pho_giam_doc_trung_tam': ('trung_tam', 'deputy_center'),
            'position_truong_bo_mon': ('bo_mon', 'head_subject'),
            'position_pho_bo_mon': ('bo_mon', 'deputy_subject'),
            'position_truong_khoa': ('khoa', 'head_faculty'),
            'position_pho_khoa': ('khoa', 'deputy_faculty'),
            'position_thu_ky_khoa': ('khoa', 'secretary_faculty'),
            'position_truong_phong': ('phong', 'head_office'),
            'position_pho_phong': ('phong', 'deputy_office'),
            'position_vien_truong': ('vien', 'head_institute'),
            'position_vien_pho': ('vien', 'deputy_institute'),
            'position_hieu_truong': (None, 'rector'),
            'position_pho_hieu_truong': (None, 'vice_rector'),
            'position_truong_ban': ('ban', 'head_board'),
            'position_pho_truong_ban': ('ban', 'deputy_board'),
            'position_truong_tram_y_te': ('tram_y_te', 'head_clinic'),
            'position_pho_truong_tram_y_te': ('tram_y_te', 'deputy_clinic'),
            'position_giam_doc_phan_hieu': ('phan_hieu', 'head_campus'),
            'position_pho_giam_doc_phan_hieu': ('phan_hieu', 'deputy_campus'),
            'position_chanh_van_phong_dang_uy': ('phong_dang', 'head_office'),      # Văn phòng Đảng ủy dùng loại Phòng
            'position_pho_chanh_van_phong_dang_uy': ('phong_dang', 'deputy_office'),
            'position_tong_bien_tap': ('tap_chi', 'head_journal'),
            'position_pho_tong_bien_tap': ('tap_chi', 'deputy_journal'),
        }
        self.assertEqual(set(cases), set(MANAGEMENT_POSITIONS))             # "Chuyên viên" (gợi ý khác) không có vai: xem test_position_chuyen_vien
        for xmlid, (unit_key, role) in cases.items():
            with self.subTest(position=xmlid):
                employee = self._person()
                rec = self._promote(employee, self.env.ref('edu_hr.' + xmlid), unit_for.get(unit_key))
                self.assertEqual(rec.state, 'applied')
                grants = self._grants(employee)
                self.assertEqual((len(grants), grants.role), (1, role))
                if unit_key:
                    self.assertEqual(grants.department_id, unit_for[unit_key])
                else:
                    self.assertEqual((grants.scope, grants.department_id.id), ('school', False))
