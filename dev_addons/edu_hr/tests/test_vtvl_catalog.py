"""Giai đoạn A1: danh mục Vị trí việc làm (VTVL), Bậc nghề nghiệp và mã VTVL quản lý của chức vụ.

Dữ liệu chuẩn là `tools/vtvl_reference.csv`, đã đối chiếu từng dòng với Phụ lục I và file Link bằng `tools/vtvl_data.py check`.
Test này so CƠ SỞ DỮ LIỆU với CSV (tên, chức danh, bậc, link, quy tắc), nên đọc sai khi nạp dữ liệu nền sẽ bị bắt.
"""
import csv
import io

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tools import file_open

from .common import EduHrCase

QL_POSITION_XMLIDS = {
    'QL10': 'position_hieu_truong', 'QL20': 'position_pho_hieu_truong', 'QL31': 'position_truong_khoa',
    'QL32': 'position_vien_truong', 'QL33': 'position_truong_phong', 'QL34': 'position_truong_ban',
    'QL35': 'position_truong_tram_y_te', 'QL36': 'position_giam_doc_trung_tam', 'QL37': 'position_giam_doc_phan_hieu',
    'QL38': 'position_chanh_van_phong_dang_uy', 'QL39': 'position_tong_bien_tap', 'QL41': 'position_pho_khoa',
    'QL42': 'position_vien_pho', 'QL43': 'position_pho_phong', 'QL44': 'position_pho_truong_ban',
    'QL45': 'position_pho_truong_tram_y_te', 'QL46': 'position_pho_giam_doc_trung_tam',
    'QL47': 'position_pho_giam_doc_phan_hieu', 'QL48': 'position_pho_chanh_van_phong_dang_uy',
    'QL49': 'position_pho_tong_bien_tap', 'QL50': 'position_truong_bo_mon', 'QL60': 'position_pho_bo_mon',
}


def reference_rows():
    with file_open('edu_hr/tools/vtvl_reference.csv', 'rb') as handle:
        return list(csv.DictReader(io.StringIO(handle.read().decode('utf-8-sig'))))


@tagged('post_install', '-at_install', 'edu_hr')
class TestVtvlCatalog(EduHrCase):
    """Danh mục VTVL và Bậc nghề nghiệp (Phụ lục I dự thảo)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Vtvl = cls.env['edu.hr.vtvl']
        cls.Grade = cls.env['edu.hr.grade']

    def vtvl(self, code):
        return self.Vtvl.search([('code', '=', code)])

    # ---- dữ liệu nền -------------------------------------------------------------------------------
    def test_five_grades_exist_with_levels(self):
        grades = self.Grade.search([], order='level')
        self.assertEqual(grades.mapped('level'), [1, 2, 3, 4, 5])
        self.assertEqual(grades.mapped('name'), ['Bậc %d' % n for n in range(1, 6)])

    def test_56_vtvl_match_the_reference_csv_row_by_row(self):
        rows = reference_rows()
        self.assertEqual(len(rows), 56)
        records = self.Vtvl.with_context(active_test=False).search([])
        self.assertEqual(len(records), 56)
        self.assertEqual({g: len(records.filtered(lambda r: r.vtvl_group == g)) for g in ('QL', 'CM', 'HT')},
                         {'QL': 22, 'CM': 8, 'HT': 26})
        for row in rows:
            with self.subTest(code=row['code']):
                rec = self.vtvl(row['code'])
                self.assertEqual(len(rec), 1)
                self.assertEqual(
                    (rec.vtvl_group, rec.name, rec.title, rec.grade_mode, rec.special_rule or ''),
                    (row['group'], row['name'], row['title'], row['grade_mode'], row['special_rule']))
                self.assertEqual(','.join(str(n) for n in sorted(rec.grade_ids.mapped('level'))), row['grades'])

    def test_documented_grade_examples(self):
        levels = lambda code: sorted(self.vtvl(code).grade_ids.mapped('level'))   # noqa: E731
        self.assertEqual(levels('CM76'), [3, 4, 5])
        self.assertEqual(levels('HT46'), [2, 3, 4])
        self.assertEqual(levels('HT61'), [1, 2, 3])
        self.assertEqual(levels('HT58'), [3])
        self.assertEqual(levels('HT37'), [2, 3])
        self.assertEqual((levels('HT55'), self.vtvl('HT55').grade_mode), ([], 'inherit'))
        for code in ('QL10', 'QL31', 'QL60'):
            self.assertEqual((levels(code), self.vtvl(code).grade_mode), ([], 'none'))

    def test_ql31_to_ql39_share_one_generic_name_but_have_distinct_titles(self):
        names = {self.vtvl('QL%d' % n).name for n in range(31, 40)}
        titles = {self.vtvl('QL%d' % n).title for n in range(31, 40)}
        self.assertEqual((len(names), len(titles)), (1, 9))
        self.assertEqual(self.vtvl('QL31').title, 'Trưởng khoa')
        self.assertEqual(self.vtvl('QL38').title, 'Chánh văn phòng Đảng ủy')

    def test_data_is_noupdate_and_not_hand_editable_by_upgrade(self):
        data = self.env['ir.model.data'].search([('module', '=', 'edu_hr'), ('name', '=like', 'vtvl_%')])
        self.assertEqual(len(data), 56)
        self.assertTrue(all(data.mapped('noupdate')))

    def test_display_name_shows_code_and_title(self):
        self.assertEqual(self.vtvl('QL31').display_name, 'QL31 – Trưởng khoa')
        self.assertEqual(self.vtvl('CM76').display_name, 'CM76 – Giảng viên đại học')

    # ---- 22 chức vụ <-> 22 mã quản lý -----------------------------------------------------------------
    def test_22_positions_are_linked_to_their_ql_code_and_secretary_is_not(self):
        for code, xmlid in QL_POSITION_XMLIDS.items():
            with self.subTest(code=code):
                position = self.env.ref('edu_hr.%s' % xmlid)
                self.assertEqual(position.vtvl_id.code, code)
                self.assertEqual(position.vtvl_id.title.casefold(), position.name.casefold())
                self.assertEqual(self.vtvl(code).position_ids, position)
        self.assertFalse(self.env.ref('edu_hr.position_thu_ky_khoa').vtvl_id)
        self.assertEqual(self.env['edu.hr.position'].search_count([('vtvl_id', '!=', False)]), 22)

    def test_position_can_only_link_to_a_management_vtvl(self):
        position = self.env['edu.hr.position'].create({'name': 'Phụ trách chương trình A1'})
        with self.assertRaises(ValidationError):
            position.vtvl_id = self.vtvl('CM76')

    def test_one_ql_code_belongs_to_one_position_only(self):
        other = self.env['edu.hr.position'].create({'name': 'Trưởng khoa thứ hai A1'})
        with self.assertRaises(ValidationError):
            other.vtvl_id = self.vtvl('QL31')

    # ---- ràng buộc của VTVL ----------------------------------------------------------------------------
    def _make(self, **extra):
        vals = {'code': 'CM900', 'vtvl_group': 'CM', 'name': 'Thử', 'title': 'Thử',
                'grade_mode': 'own', 'grade_ids': [(6, 0, self.Grade.search([('level', '=', 3)]).ids)]}
        vals.update(extra)
        return self.Vtvl.with_user(self.manager).create(vals)

    def test_code_is_normalized_and_unique_ignoring_case(self):
        rec = self._make(code=' cm900 ')
        self.assertEqual(rec.code, 'CM900')
        with self.assertRaises(ValidationError):
            self._make(code='cm900')
        with self.assertRaises(ValidationError):
            self._make(code='cm76')          # đã có trong dữ liệu nền

    def test_code_format_and_group_must_agree(self):
        with self.assertRaises(ValidationError):
            self._make(code='XX1')
        with self.assertRaises(ValidationError):
            self._make(code='CM12A')
        with self.assertRaises(ValidationError):
            self._make(code='HT901', vtvl_group='CM')      # mã HT nhưng nhóm CM

    def test_management_vtvl_has_no_own_grade(self):
        with self.assertRaises(ValidationError):
            self._make(code='QL91', vtvl_group='QL', grade_mode='own')
        with self.assertRaises(ValidationError):
            self._make(code='QL92', vtvl_group='QL', grade_mode='none',
                       grade_ids=[(6, 0, self.Grade.search([('level', '=', 3)]).ids)])

    def test_non_management_vtvl_cannot_be_grade_none_but_may_inherit(self):
        with self.assertRaises(ValidationError):
            self._make(code='CM901', grade_mode='none', grade_ids=[(5, 0, 0)])    # CM phải có bậc riêng hoặc giữ bậc
        inherit = self._make(code='HT902', vtvl_group='HT', grade_mode='inherit', grade_ids=[(5, 0, 0)])
        self.assertFalse(inherit.grade_ids)

    def test_own_grade_mode_needs_at_least_one_grade(self):
        with self.assertRaises(ValidationError):
            self._make(code='CM903', grade_ids=[(5, 0, 0)])

    def test_inherit_mode_cannot_carry_grades(self):
        with self.assertRaises(ValidationError):
            self._make(code='HT904', vtvl_group='HT', grade_mode='inherit')

    def test_no_job_description_link_is_stored(self):
        """Quyết định của chủ dự án (15/12/2026): hệ thống không lưu và không hiển thị link bản mô tả công việc."""
        self.assertNotIn('description_url', self.Vtvl._fields)
        for name, field in self.Vtvl._fields.items():
            self.assertFalse('url' in name.lower() or 'link' in name.lower(), 'Trường %s trông như link' % name)
            self.assertNotEqual(getattr(field, 'widget', None), 'url')
        self.assertNotIn('description_url', reference_rows()[0])
        for xmlid in ('edu_hr.view_vtvl_list', 'edu_hr.view_vtvl_form', 'edu_hr.view_vtvl_search'):
            arch = self.env.ref(xmlid).arch_db or ''
            self.assertNotIn('description_url', arch)
            self.assertNotIn('widget="url"', arch)

    def test_grade_level_is_unique_and_positive(self):
        with self.assertRaises(ValidationError):
            self.Grade.with_user(self.manager).create({'name': 'Bậc ba lần hai', 'level': 3})
        with self.assertRaises(ValidationError):
            self.Grade.with_user(self.manager).create({'name': 'Bậc không', 'level': 0})

    # ---- phân quyền ------------------------------------------------------------------------------------
    def test_only_manager_reads_and_writes_the_catalog(self):
        self.assertTrue(self.Vtvl.with_user(self.manager).search([]))
        self.assertTrue(self.Grade.with_user(self.manager).search([]))
        rec = self._make(code='CM908')
        rec.with_user(self.manager).write({'title': 'Thử 2'})
        rec.with_user(self.manager).unlink()
        for model in (self.Vtvl, self.Grade):
            with self.assertRaises(AccessError):
                model.with_user(self.plain).search([])
        with self.assertRaises(AccessError):
            self.Vtvl.with_user(self.plain).create({
                'code': 'CM909', 'vtvl_group': 'CM', 'name': 'x', 'title': 'x', 'grade_mode': 'inherit'})
        with self.assertRaises(AccessError):
            self.Vtvl.with_user(self.plain).browse(self.vtvl('CM76').id).write({'title': 'Sửa'})

    # ---- giao diện ---------------------------------------------------------------------------------------
    def test_menus_actions_and_views_exist(self):
        for xmlid in ('menu_edu_hr_cat_vtvl', 'menu_edu_hr_cat_grade', 'action_vtvl', 'action_grade'):
            self.assertTrue(self.env.ref('edu_hr.%s' % xmlid, raise_if_not_found=False), xmlid)
        for view_type in ('list', 'form', 'search'):
            arch = self.Vtvl.with_user(self.manager).get_view(view_type=view_type)['arch']
            self.assertIn('code', arch)
        position_list = self.env['edu.hr.position'].with_user(self.manager).get_view(view_type='list')['arch']
        self.assertIn('vtvl_id', position_list)
