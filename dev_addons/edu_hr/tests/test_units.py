from psycopg2 import IntegrityError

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
        # Chuyển bộ môn sang phòng: không còn khoa
        bm.parent_id = phong
        self.assertFalse(bm.faculty_id)
        # Chuyển lại dưới khoa
        bm.parent_id = khoa
        self.assertEqual(bm.faculty_id, khoa)
        # Đổi loại khoa -> không còn là khoa thì con cũng mất khoa
        khoa.unit_type_id = self._type('unit_type_phong')
        self.assertFalse(khoa.faculty_id)
        self.assertFalse(bm.faculty_id)

    def test_catalog_name_unique_case_insensitive(self):
        self.env['edu.hr.degree'].create({'name': 'Kỹ sư'})
        from odoo.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            self.env['edu.hr.degree'].create({'name': '  kỹ SƯ '})
