from psycopg2 import IntegrityError

from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import EduHrCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestUnits(EduHrCase):

    def _type(self, xmlid):
        return self.env.ref('edu_hr.%s' % xmlid)

    def test_unit_code_normalized(self):
        dept = self.env['hr.department'].create({'name': 'A', 'unit_code': '  k_abc '})
        self.assertEqual(dept.unit_code, 'K_ABC')
        dept.write({'unit_code': 'x_y'})
        self.assertEqual(dept.unit_code, 'X_Y')
        dept.write({'unit_code': '   '})
        self.assertFalse(dept.unit_code)

    def test_unit_code_unique_case_insensitive(self):
        self.env['hr.department'].create({'name': 'A', 'unit_code': 'K_X'})
        with mute_logger('odoo.sql_db'), self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self.env['hr.department'].create({'name': 'B', 'unit_code': 'k_x'})

    def test_faculty_derivation(self):
        Dept = self.env['hr.department']
        root = Dept.create({'name': 'Trường', 'unit_code': 'T', 'unit_type_id': self._type('unit_type_truong').id})
        khoa = Dept.create({
            'name': 'Khoa', 'unit_code': 'K', 'parent_id': root.id,
            'unit_type_id': self._type('unit_type_khoa').id})
        bm = Dept.create({
            'name': 'BM', 'unit_code': 'B', 'parent_id': khoa.id,
            'unit_type_id': self._type('unit_type_bo_mon').id})
        phong = Dept.create({
            'name': 'Phòng', 'unit_code': 'P', 'parent_id': root.id,
            'unit_type_id': self._type('unit_type_phong').id})
        self.assertEqual(khoa.faculty_id, khoa)
        self.assertEqual(bm.faculty_id, khoa)
        self.assertFalse(phong.faculty_id)
        self.assertFalse(root.faculty_id)
        # Đổi loại khoa thành loại không phải khoa khi còn bộ môn con bị chặn (xem test ràng buộc cây)
        # Bộ môn chuyển sang khoa khác thì khoa suy ra đổi theo
        khoa2 = Dept.create({
            'name': 'Khoa 2', 'unit_code': 'K2', 'parent_id': root.id,
            'unit_type_id': self._type('unit_type_vien').id})
        bm.parent_id = khoa2
        self.assertEqual(bm.faculty_id, khoa2)
        bm.parent_id = khoa
        self.assertEqual(bm.faculty_id, khoa)

    # ------------------------------------------------------------------
    # Ràng buộc cây đơn vị (Đợt B): chỉ bộ môn bắt buộc có cha là khoa/viện
    # ------------------------------------------------------------------
    def _unit(self, name, xmlid, parent=None):
        return self.env['hr.department'].create({
            'name': name, 'unit_type_id': self._type(xmlid).id,
            'parent_id': parent.id if parent else False})

    def test_subject_requires_faculty_parent(self):
        khoa = self._unit('Khoa X', 'unit_type_khoa')
        vien = self._unit('Viện X', 'unit_type_vien')
        phong = self._unit('Phòng X', 'unit_type_phong')
        self._unit('BM dưới khoa', 'unit_type_bo_mon', khoa)
        self._unit('BM dưới viện', 'unit_type_bo_mon', vien)
        with self.assertRaises(ValidationError):
            self._unit('BM mồ côi', 'unit_type_bo_mon')
        with self.assertRaises(ValidationError):
            self._unit('BM dưới phòng', 'unit_type_bo_mon', phong)

    def test_subject_cannot_be_parent_of_subject(self):
        khoa = self._unit('Khoa Y', 'unit_type_khoa')
        bm = self._unit('BM Y', 'unit_type_bo_mon', khoa)
        with self.assertRaises(ValidationError):
            self._unit('BM con', 'unit_type_bo_mon', bm)

    def test_moving_subject_under_non_faculty_is_rejected(self):
        khoa = self._unit('Khoa Z', 'unit_type_khoa')
        phong = self._unit('Phòng Z', 'unit_type_phong')
        bm = self._unit('BM Z', 'unit_type_bo_mon', khoa)
        with self.assertRaises(ValidationError):
            bm.parent_id = phong
        with self.assertRaises(ValidationError):
            bm.parent_id = False

    def test_changing_faculty_type_with_subjects_is_rejected(self):
        khoa = self._unit('Khoa W', 'unit_type_khoa')
        self._unit('BM W', 'unit_type_bo_mon', khoa)
        with self.assertRaises(ValidationError):
            khoa.unit_type_id = self._type('unit_type_phong')

    def test_changing_to_subject_type_validates_parent(self):
        phong = self._unit('Phòng V', 'unit_type_phong')
        child = self._unit('Đơn vị con', 'unit_type_ban', phong)
        with self.assertRaises(ValidationError):
            child.unit_type_id = self._type('unit_type_bo_mon')

    def test_non_subject_units_keep_school_parent(self):
        """Khoa, phòng, trung tâm vẫn nằm dưới gốc "Trường" như dữ liệu thật và sơ đồ tổ chức."""
        root = self._unit('Trường', 'unit_type_truong')
        for xmlid in ('unit_type_khoa', 'unit_type_vien', 'unit_type_phong',
                      'unit_type_trung_tam', 'unit_type_ban'):
            self.assertEqual(self._unit('Đơn vị ' + xmlid, xmlid, root).parent_id, root)

    def test_catalog_name_unique_case_insensitive(self):
        self.env['edu.hr.degree'].create({'name': 'Kỹ sư'})
        from odoo.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            self.env['edu.hr.degree'].create({'name': '  kỹ SƯ '})
