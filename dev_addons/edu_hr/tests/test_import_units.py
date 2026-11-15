from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import EduHrCase

UNIT_HEADERS = ['STT', 'Mã đơn vị', 'Tên đơn vị', 'Loại đơn vị', 'Mã đơn vị cha', 'Nhóm hiển thị']


@tagged('post_install', '-at_install', 'edu_hr')
class TestImportUnits(EduHrCase):

    def _units(self, rows, confirm=True):
        data = self.xlsx(UNIT_HEADERS, [[i + 1, *row] for i, row in enumerate(rows)])
        return self.run_import('unit', data, confirm=confirm)

    def test_shipped_sample_creates_tree(self):
        wiz = self.import_units()
        lines = wiz.line_ids
        self.assertEqual(len(lines), 37)
        self.assertEqual(set(lines.mapped('action')), {'create'})
        self.assertEqual(set(lines.mapped('result')), {'done'})
        root = self.department('TRUONG')  # file ghi 'truong', cha ghi 'TRUONG'
        self.assertTrue(root)
        self.assertFalse(root.parent_id)
        khoa = self.department('K_KT')
        self.assertEqual(khoa.parent_id, root)
        self.assertEqual(khoa.faculty_id, khoa)
        bm = self.department('BM_KTTC')
        self.assertEqual(bm.parent_id, khoa)
        self.assertEqual(bm.faculty_id, khoa)
        self.assertEqual(self.department('V_SPKT').unit_type_id.name, 'Viện')
        self.assertEqual(self.department('V_SPKT').faculty_id, self.department('V_SPKT'))
        self.assertFalse(self.department('P_DT').faculty_id)
        self.assertEqual(self.department('P_DT').display_group_id.name, 'Chức năng')
        # 13 khoa + 1 viện tính theo loại
        faculties = self.env['hr.department'].search([('unit_type_id.is_faculty', '=', True)])
        self.assertEqual(len(faculties), 14)

    def test_reimport_is_idempotent(self):
        self.import_units()
        count = self.env['hr.department'].search_count([])
        wiz = self.import_units()
        self.assertEqual(set(wiz.line_ids.mapped('action')), {'nochange'})
        self.assertEqual(self.env['hr.department'].search_count([]), count)

    def test_update_shows_old_new_and_blank_keeps(self):
        self._units([['K1', 'Khoa Một', 'Khoa', '', 'Đào tạo']])
        wiz = self._units([['K1', 'Khoa Một (đổi tên)', '', '', '']], confirm=False)
        line = wiz.line_ids
        self.assertEqual(line.action, 'update')
        self.assertIn('Khoa Một', line.diff)
        self.assertIn('Khoa Một (đổi tên)', line.diff)
        self.assertNotIn('Loại đơn vị', line.diff)  # ô trống = giữ nguyên
        wiz.action_confirm()
        dept = self.department('K1')
        self.assertEqual(dept.name, 'Khoa Một (đổi tên)')
        self.assertEqual(dept.unit_type_id.name, 'Khoa')
        self.assertEqual(dept.display_group_id.name, 'Đào tạo')

    def test_errors(self):
        wiz = self._units([
            ['A', 'Đơn vị A', 'Khoa', 'KHONGCO', ''],      # cha không tồn tại
            ['B', 'Đơn vị B', 'Khoa', '', ''],
            ['B', 'Đơn vị B2', 'Khoa', '', ''],            # trùng mã trong file
            ['C', 'Đơn vị C', 'Khoa', 'C', ''],            # tự làm cha
            ['D', 'Đơn vị D', 'Khoa', 'E', ''],            # vòng D->E->D
            ['E', 'Đơn vị E', 'Khoa', 'D', ''],
            ['F', 'Đơn vị F', '', '', ''],                 # thiếu loại
            ['', 'Không mã', 'Khoa', '', ''],              # thiếu mã
            ['G', 'Hợp lệ', 'Khoa', '', ''],
        ], confirm=True)
        lines = self.lines(wiz)
        actions = {no: line.action for no, line in lines.items()}
        # dòng Excel = chỉ số + 2 (dòng 1 là tiêu đề)
        self.assertEqual(actions[2], 'error')
        self.assertEqual(actions[3], 'error')
        self.assertEqual(actions[4], 'error')
        self.assertEqual(actions[5], 'error')
        self.assertEqual(actions[6], 'error')
        self.assertEqual(actions[7], 'error')
        self.assertEqual(actions[8], 'error')
        self.assertEqual(actions[9], 'error')
        self.assertEqual(actions[10], 'create')
        self.assertTrue(self.department('G'))
        for code in ('A', 'B', 'C', 'D', 'E', 'F'):
            self.assertFalse(self.department(code), code)

    def test_new_catalog_values_are_created_with_warning(self):
        wiz = self._units([['K9', 'Khoa Chín', 'Loại Mới Lạ', '', 'Nhóm Mới']], confirm=False)
        self.assertIn('Sẽ tạo mới danh mục', wiz.line_ids.message)
        wiz.action_confirm()
        dept = self.department('K9')
        self.assertEqual(dept.unit_type_id.name, 'Loại Mới Lạ')
        self.assertFalse(dept.unit_type_id.is_faculty)
        self.assertEqual(dept.display_group_id.name, 'Nhóm Mới')

    def test_parent_defined_after_child_in_file(self):
        self._units([
            ['BM1', 'Bộ môn 1', 'Bộ môn', 'K1', ''],
            ['K1', 'Khoa 1', 'Khoa', 'ROOT', ''],
            ['ROOT', 'Gốc', 'Trường', '', ''],
        ])
        self.assertEqual(self.department('BM1').faculty_id, self.department('K1'))
        self.assertEqual(self.department('K1').parent_id, self.department('ROOT'))

    def test_only_manager_can_import(self):
        wiz = self.env['edu.hr.import.wizard'].with_user(self.manager).create({
            'import_type': 'unit', 'file': False})
        with self.assertRaises(AccessError):
            wiz.with_user(self.plain).action_preview()
        with self.assertRaises(AccessError):
            self.env['edu.hr.import.wizard'].with_user(self.plain).create({'import_type': 'unit'})
