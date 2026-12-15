"""A3 – Cột "Mã VTVL" và "Bậc" trong Excel nhập nhân sự: kiểm chặt, xem trước cũ -> mới, ô trống giữ dữ liệu cũ, [XOA] xóa."""
from odoo.tests import tagged

from .common import EduHrCase, STAFF_HEADERS


@tagged('post_install', '-at_install', 'edu_hr')
class TestImportVtvl(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.run_import(cls, 'unit', cls.sample('du_lieu_don_vi_mau.xlsx'))
        cls.grades = {level: cls.env.ref('edu_hr.grade_%d' % level) for level in range(1, 6)}
        cls.counter = 0

    def staff(self, code, vtvl=None, grade=None, job=None, rank=None, confirm=True, name=None):
        """Một dòng nhân sự: đủ cột nền + Chức danh, Học hàm, Mã VTVL, Bậc (None = ô trống)."""
        headers = STAFF_HEADERS + ['Chức danh', 'Học hàm', 'Mã VTVL', 'Bậc']
        row = [code, name or 'Người VTVL %s' % code, '%s@t.vn' % code, 'K_KT', 'K_KT', '', 1, 0, job, rank, vtvl, grade]
        return self.run_import('staff', self.xlsx(headers, [row]), confirm=confirm)

    def line(self, wiz):
        return wiz.line_ids[0]

    def new(self, **kwargs):
        type(self).counter += 1
        code = 'VT%03d' % self.counter
        wiz = self.staff(code, **kwargs)
        return code, wiz

    def test_a_valid_code_and_grade_are_saved(self):
        code, wiz = self.new(vtvl='cm76', grade=4)                               # chữ thường, bậc là ô số
        self.assertEqual(self.line(wiz).action, 'create')
        employee = self.employee(code)
        self.assertEqual((employee.vtvl_id.code, employee.grade_id), ('CM76', self.grades[4]))
        code, _ = self.new(vtvl=' HT 46 ', grade='Bậc 2')                        # có khoảng trắng, "Bậc 2"
        self.assertEqual((self.employee(code).vtvl_id.code, self.employee(code).grade_id), ('HT46', self.grades[2]))

    def test_strict_checks_report_errors_and_save_nothing(self):
        for kwargs, fragment in (
                ({'vtvl': 'CM99', 'grade': 3}, 'không có trong danh mục'),
                ({'vtvl': 'QL31'}, 'VTVL quản lý'),
                ({'vtvl': 'CM76', 'grade': 2}, 'không thuộc các bậc hợp lệ'),        # CM76: 3, 4, 5
                ({'vtvl': 'CM76', 'grade': 'abc'}, 'không hợp lệ'),
                ({'vtvl': 'CM76', 'grade': 6}, 'không thuộc các bậc hợp lệ'),
                ({'vtvl': 'HT55', 'grade': 3}, 'giữ bậc'),
                ({'grade': 3}, 'chưa có VTVL'),
                ({'vtvl': '[XOA]', 'grade': 3}, 'Xóa Mã VTVL')):
            with self.subTest(kwargs=kwargs):
                code, wiz = self.new(confirm=False, **kwargs)
                self.assertEqual(self.line(wiz).action, 'error', self.line(wiz).message)
                self.assertIn(fragment, self.line(wiz).message)
                self.assertFalse(self.employee(code))

    def test_a_single_grade_vtvl_and_cm76_get_their_grade_with_a_preview_note(self):
        code, wiz = self.new(vtvl='HT58', confirm=False)                         # HT58 chỉ có bậc 3
        self.assertIn('tự xác định', self.line(wiz).message)
        wiz.action_confirm()
        self.assertEqual(self.employee(code).grade_id, self.grades[3])
        code, wiz = self.new(vtvl='CM76', job='Giảng viên chính', confirm=False)
        self.assertIn('tự gán theo', self.line(wiz).message)
        wiz.action_confirm()
        self.assertEqual(self.employee(code).grade_id, self.grades[4])
        code, wiz = self.new(vtvl='CM76', rank='Phó Giáo sư', job='Giảng viên')
        self.assertEqual(self.employee(code).grade_id, self.grades[5])

    def test_a_multi_grade_vtvl_without_basis_is_saved_without_a_grade_and_warned(self):
        code, wiz = self.new(vtvl='HT46', confirm=False)
        self.assertIn('không tự đoán', self.line(wiz).message)
        wiz.action_confirm()
        self.assertEqual((self.employee(code).vtvl_id.code, self.employee(code).grade_id.id), ('HT46', False))

    def test_a_second_import_shows_old_to_new_empty_cells_keep_and_xoa_clears(self):
        code, _ = self.new(vtvl='HT46', grade=2)
        again = self.staff(code, vtvl='HT46', grade=3, confirm=False)
        line = self.line(again)
        self.assertEqual(line.action, 'update')
        self.assertIn('Bậc 2', line.diff)
        self.assertIn('Bậc 3', line.diff)
        again.action_confirm()
        self.assertEqual(self.employee(code).grade_id, self.grades[3])
        keep = self.staff(code)                                                  # ô trống: giữ nguyên
        self.assertEqual(self.line(keep).action, 'nochange')
        self.assertEqual((self.employee(code).vtvl_id.code, self.employee(code).grade_id), ('HT46', self.grades[3]))
        again = self.staff(code, grade='[XOA]')
        self.assertFalse(self.employee(code).grade_id)
        self.assertEqual(self.employee(code).vtvl_id.code, 'HT46')
        self.staff(code, vtvl='[XOA]')
        self.assertFalse(self.employee(code).vtvl_id)
        self.assertFalse(self.employee(code).grade_id)

    def test_changing_the_vtvl_drops_a_grade_that_no_longer_fits(self):
        code, _ = self.new(vtvl='CM76', grade=5)
        wiz = self.staff(code, vtvl='HT58', confirm=False)
        self.assertIn('không thuộc VTVL mới', self.line(wiz).message)
        wiz.action_confirm()
        employee = self.employee(code)
        self.assertEqual((employee.vtvl_id.code, employee.grade_id), ('HT58', self.grades[3]))

    def test_importing_again_never_duplicates_and_a_plain_user_cannot_import(self):
        code, _ = self.new(vtvl='CM76', grade=3)
        before = self.env['hr.employee'].with_context(active_test=False).search_count([('staff_code', '=', code)])
        self.staff(code, vtvl='CM76', grade=3)
        self.assertEqual(self.env['hr.employee'].with_context(active_test=False).search_count(
            [('staff_code', '=', code)]), before)
        self.assertDenied(lambda: self.run_import('staff', self.xlsx(STAFF_HEADERS + ['Mã VTVL'], []), user=self.plain))
