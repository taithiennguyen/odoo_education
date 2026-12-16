"""A2 – Hồ sơ có Vị trí việc làm (VTVL) và bậc nghề nghiệp (trường trên hr.version).

Ràng buộc bậc ∈ bậc của VTVL, VTVL quản lý (QL) bị chặn, tự gán bậc CM76 theo chức danh nghề nghiệp, nhật ký, và bảo mật đọc chéo:
nhân sự thường không đọc được VTVL/bậc của người khác (qua ORM, export, hr.employee.public, tìm kiếm).
"""
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged

from .common import EduHrCase


class VtvlCase(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        ref = env.ref
        cls.cm76, cls.ht46, cls.ht58, cls.ht55 = (ref('edu_hr.vtvl_' + k) for k in ('cm76', 'ht46', 'ht58', 'ht55'))
        cls.ql31 = ref('edu_hr.vtvl_ql31')
        cls.g = {level: ref('edu_hr.grade_%d' % level) for level in range(1, 6)}
        cls.unit = env['hr.department'].create({
            'name': 'Khoa VTVL A2', 'company_id': env.company.id, 'unit_type_id': ref('edu_hr.unit_type_khoa').id})
        cls.counter = 0

    @classmethod
    def person(cls, job=None, rank=None, **extra):
        cls.counter += 1
        vals = {'name': 'Nhân sự VTVL %d' % cls.counter, 'staff_code': 'VT-%03d' % cls.counter, 'is_lecturer': True,
                'department_id': cls.unit.id, **extra}
        if job:
            vals['job_id'] = cls.env['hr.job'].search([('name', '=', job)], limit=1).id or cls.env['hr.job'].create(
                {'name': job}).id
        if rank:
            vals['academic_rank_id'] = cls.env['edu.hr.academic.rank'].search([('name', '=', rank)], limit=1).id or \
                cls.env['edu.hr.academic.rank'].create({'name': rank}).id
        return cls.env['hr.employee'].create(vals)

    def logs(self, employee, field='vtvl_id'):
        return self.env['edu.hr.audit.log'].sudo().search([
            ('employee_id', '=', employee.id), ('field_name', 'in', [field, 'version.' + field])])


@tagged('post_install', '-at_install', 'edu_hr')
class TestVtvlGradeRules(VtvlCase):

    def test_a_grade_must_belong_to_the_vtvl(self):
        employee = self.person()
        employee.write({'vtvl_id': self.cm76.id, 'grade_id': self.g[4].id})
        self.assertEqual((employee.vtvl_id, employee.grade_id), (self.cm76, self.g[4]))
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            employee.write({'grade_id': self.g[2].id})                       # CM76 chỉ có bậc 3, 4, 5
        employee.write({'vtvl_id': self.ht46.id, 'grade_id': self.g[2].id})  # HT46: 2, 3, 4
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            employee.write({'grade_id': self.g[5].id})

    def test_a_grade_needs_a_vtvl_and_an_ql_vtvl_is_refused(self):
        employee = self.person()
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            employee.write({'grade_id': self.g[3].id})
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            employee.write({'vtvl_id': self.ql31.id})
        self.assertFalse(employee.vtvl_id)

    def test_a_vtvl_that_keeps_the_current_grade_takes_no_own_grade(self):
        employee = self.person()
        employee.write({'vtvl_id': self.ht55.id})
        self.assertFalse(employee.grade_id)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            employee.write({'grade_id': self.g[3].id})

    def test_a_single_grade_vtvl_fixes_the_grade_a_multi_grade_one_does_not(self):
        single, multi = self.person(), self.person()
        single.write({'vtvl_id': self.ht58.id})
        self.assertEqual(single.grade_id, self.g[3])                         # HT58 chỉ có bậc 3
        multi.write({'vtvl_id': self.ht46.id})
        self.assertFalse(multi.grade_id)                                     # nhiều bậc: không tự đoán
        self.assertIn('2, 3, 4', multi.grade_hint)

    def test_changing_the_vtvl_with_a_stale_grade_is_refused_not_silently_kept(self):
        employee = self.person()
        employee.write({'vtvl_id': self.cm76.id, 'grade_id': self.g[5].id})
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            employee.write({'vtvl_id': self.ht58.id})                        # bậc 5 không thuộc HT58

    def test_changes_are_logged_with_before_and_after_and_history_is_not_overwritten(self):
        employee = self.person()
        employee.write({'vtvl_id': self.ht46.id, 'grade_id': self.g[2].id})
        employee.write({'grade_id': self.g[3].id})
        grades = self.logs(employee, 'grade_id').sorted('id')
        self.assertEqual([(log.old_value, log.new_value) for log in grades][-1][0] != '', True)
        self.assertEqual(len(grades), 2)
        self.assertEqual(grades[-1].new_value, self.g[3].display_name)
        self.assertEqual(grades[-1].old_value, self.g[2].display_name)
        self.assertEqual(len(self.logs(employee)), 1)


@tagged('post_install', '-at_install', 'edu_hr')
class TestCm76AutoGrade(VtvlCase):

    def assign(self, **person):
        employee = self.person(**person)
        employee.write({'vtvl_id': self.cm76.id})
        return employee

    def test_cm76_takes_the_grade_from_the_professional_title(self):
        self.assertEqual(self.assign(job='Giảng viên').grade_id, self.g[3])
        self.assertEqual(self.assign(job='Giảng viên chính').grade_id, self.g[4])
        self.assertEqual(self.assign(job='Giảng viên cao cấp').grade_id, self.g[5])
        self.assertEqual(self.assign(job='Giảng viên', rank='Phó Giáo sư').grade_id, self.g[5])

    def test_no_clear_basis_means_no_grade_and_an_existing_grade_is_never_overwritten(self):
        self.assertFalse(self.assign().grade_id)
        self.assertFalse(self.assign(job='Chuyên viên').grade_id)
        explicit = self.person(job='Giảng viên')
        explicit.write({'vtvl_id': self.cm76.id, 'grade_id': self.g[5].id})
        self.assertEqual(explicit.grade_id, self.g[5])                       # chọn tay thì giữ
        explicit.write({'vtvl_id': self.cm76.id})                            # ghi lại VTVL, không có bậc trong lệnh ghi
        self.assertEqual(explicit.grade_id, self.g[5])                       # vẫn giữ bậc đã chọn, không bị gán đè
        self.assertIn('gợi ý', explicit.grade_hint.lower())                   # nhưng cảnh báo lệch

    def test_other_vtvls_never_auto_pick_by_title(self):
        employee = self.person(job='Giảng viên chính')
        employee.write({'vtvl_id': self.ht46.id})
        self.assertFalse(employee.grade_id)

    def test_the_auto_grade_is_logged_as_such(self):
        employee = self.assign(job='Giảng viên chính')
        log = self.logs(employee, 'grade_id')
        self.assertEqual(len(log), 1)
        self.assertEqual(log.new_value, self.g[4].display_name)

    def test_a_new_version_keeps_the_vtvl_and_grade(self):
        employee = self.assign(job='Giảng viên chính')
        employee.create_version({'department_id': self.unit.id, 'date_version': '2027-01-02'})
        employee.invalidate_recordset()
        self.assertEqual((employee.vtvl_id, employee.grade_id), (self.cm76, self.g[4]))


@tagged('post_install', '-at_install', 'edu_hr')
class TestVtvlCrossRead(VtvlCase):
    """Nhân sự thường không đọc, tìm, xuất được VTVL/bậc của người khác; Phụ trách thì được."""

    def test_a_plain_user_cannot_read_search_or_export_vtvl_and_grade(self):
        target = self.person(job='Giảng viên chính')
        target.write({'vtvl_id': self.cm76.id})
        Emp = self.env['hr.employee'].with_user(self.plain)
        record = Emp.browse(target.id)
        self.assertEqual(record.name, target.name)                           # tên vẫn đọc được (danh bạ công khai)
        for fname in ('vtvl_id', 'grade_id', 'vtvl_group', 'vtvl_grade_ids', 'grade_hint', 'position_vtvl_code'):
            with self.subTest(read=fname), self.assertRaises(AccessError):
                record.read([fname])
            with self.subTest(attr=fname), self.assertRaises(AccessError):
                Emp.browse(target.id)[fname]
        for fname in ('vtvl_id', 'grade_id', 'vtvl_group', 'vtvl_grade_ids', 'grade_hint'):
            self.assertEqual(self.env['hr.version']._fields[fname].groups, 'hr.group_hr_user', fname)   # lớp phòng thủ thứ hai
        self.assertDenied(lambda: record.export_data(['vtvl_id']), 'export')
        self.assertDenied(lambda: Emp.search([('vtvl_id', '=', self.cm76.id)]), 'search vtvl')
        self.assertDenied(lambda: Emp.search([('grade_id', '=', self.g[4].id)]), 'search grade')
        self.assertDenied(lambda: Emp.search([('vtvl_group', '=', 'CM')]), 'search group')
        public = self.env['hr.employee.public']
        for fname in ('vtvl_id', 'grade_id', 'vtvl_group', 'position_vtvl_code'):
            self.assertNotIn(fname, public._fields)
        self.env['hr.employee.public'].with_user(self.plain).search([])      # danh bạ công khai vẫn dùng được

    def test_the_owner_cannot_write_their_own_vtvl_or_grade(self):
        owner = self.person()
        owner.write({'user_id': self.plain.id})
        for vals in ({'vtvl_id': self.cm76.id}, {'grade_id': self.g[4].id}):
            with self.subTest(vals=vals), self.assertRaises(AccessError):
                owner.with_user(self.plain).write(vals)

    def test_a_plain_user_cannot_reach_the_version_or_catalog_models(self):
        with self.assertRaises(AccessError):
            self.env['hr.version'].with_user(self.plain).search([('vtvl_id', '!=', False)])
        with self.assertRaises(AccessError):
            self.env['edu.hr.vtvl'].with_user(self.plain).search([])

    def test_the_hr_manager_reads_and_writes_them(self):
        employee = self.person(job='Giảng viên')
        manager_view = employee.with_user(self.manager)
        manager_view.write({'vtvl_id': self.cm76.id})
        self.assertEqual((manager_view.vtvl_id, manager_view.grade_id, manager_view.vtvl_group), (self.cm76, self.g[3], 'CM'))
        found = self.env['hr.employee'].with_user(self.manager).search([('vtvl_id.code', '=', 'CM76')])
        self.assertIn(employee, found)


@tagged('post_install', '-at_install', 'edu_hr')
class TestVtvlPersonalPageAndLists(VtvlCase):

    def page(self, user):
        return self.env['edu.hr.personal.view'].with_user(user).get_personal_page()

    def rows(self, page, title='Vị trí việc làm và bậc nghề nghiệp'):
        return {row['label']: row['value'] for group in page['groups'] if group['title'] == title for row in group['rows']}

    def test_the_personal_page_shows_only_the_own_vtvl_grade_and_manager_post(self):
        me = self.person(job='Giảng viên chính', user_id=self.plain.id)
        other = self.person(job='Giảng viên cao cấp')
        me.write({'vtvl_id': self.cm76.id})
        other.write({'vtvl_id': self.cm76.id})
        head = self.env['edu.hr.role.assignment'].sudo().create({
            'employee_id': me.id, 'role': 'head_faculty', 'department_id': self.unit.id,
            'decision_no': 'QĐ-A2-TRANG', 'date_from': self.env['edu.hr.scope.grant']._scope_today()})
        page = self.page(self.plain)
        rows = self.rows(page)
        self.assertEqual((rows['Mã VTVL'], rows['Bậc hiện tại'], rows['Nhóm VTVL']), ('CM76', 'Bậc 4', 'Chuyên môn, nghiệp vụ'))
        self.assertEqual(rows['Chức vụ quản lý – Mã QL của chức vụ'], 'QL31')          # T7: nhãn mới
        self.assertNotIn('Chức vụ quản lý – Mã VTVL quản lý', rows)
        self.assertEqual(rows['Chức vụ quản lý – Số quyết định'], 'QĐ-A2-TRANG')
        self.assertIn(self.unit.name, rows['Chức vụ quản lý – Chức vụ'])
        self.assertEqual(head.state, 'effective')
        self.assertNotIn('Bậc 5', rows.values())                              # không lẫn dữ liệu của người khác

    def test_the_manager_code_field_is_labelled_as_the_position_ql_code(self):
        """T7: mã QL thuộc CHỨC VỤ (không phải VTVL của người), nên nhãn là "Mã QL của chức vụ"."""
        info = self.env['hr.employee'].fields_get(['position_vtvl_code'])['position_vtvl_code']
        self.assertEqual(info['string'], 'Mã QL của chức vụ')

    def test_a_person_without_vtvl_sees_dashes_and_the_block_is_read_only_data(self):
        self.person(user_id=self.plain.id)
        rows = self.rows(self.page(self.plain))
        self.assertEqual({rows['Mã VTVL'], rows['Bậc hiện tại'], rows['Chức vụ quản lý đang giữ']}, {'—'})
        page = self.page(self.plain)
        self.assertTrue(all(isinstance(group['rows'], list) for group in page['groups']))

    def test_the_admin_list_can_filter_group_and_search_by_vtvl(self):
        with_grade = self.person(job='Giảng viên')
        with_grade.write({'vtvl_id': self.cm76.id})
        without = self.person()
        no_grade = self.person()
        no_grade.write({'vtvl_id': self.ht46.id})
        Emp = self.env['hr.employee'].with_user(self.manager)
        mine = Emp.browse((with_grade | without | no_grade).ids)
        self.assertEqual(mine.filtered_domain([('vtvl_id', '=', False)]), without)
        self.assertEqual(Emp.search([('id', 'in', mine.ids), ('vtvl_group', '=', 'CM')]), with_grade)
        self.assertEqual(Emp.search([('id', 'in', mine.ids), ('vtvl_id', '!=', False), ('grade_id', '=', False)]), no_grade)
        self.assertEqual(Emp.search([('id', 'in', mine.ids), ('vtvl_id.code', 'ilike', 'cm7')]), with_grade)
        groups = Emp.read_group([('id', 'in', mine.ids)], ['id:count'], ['vtvl_id'])
        self.assertEqual({(g['vtvl_id'][1] if g['vtvl_id'] else False): g['vtvl_id_count'] for g in groups}.get(False), 1)
        for view_type, xml_id in (('list', 'edu_hr.view_employee_profile_list'), ('search', 'edu_hr.view_employee_profile_search'),
                                  ('form', 'hr.view_employee_form')):
            arch = Emp.get_view(view_id=self.env.ref(xml_id).id, view_type=view_type)['arch']
            self.assertIn('name="vtvl_id"', arch, view_type)
            self.assertIn('name="grade_id"', arch, view_type)

    def test_the_matrix_fills_the_vtvl_and_grade_columns(self):
        admin = self._make_user('a2_matrix_admin', [self.env.ref('edu_hr.group_edu_hr_manager').id, self.env.ref('base.group_system').id])
        employee = self.person(job='Giảng viên chính')
        employee.write({'vtvl_id': self.cm76.id})
        data = self.env['edu.hr.role.matrix'].with_user(admin).search_rows({'query': employee.staff_code}, limit=10)
        row = [r for r in data['rows'] if r['id'] == employee.id][0]
        self.assertEqual(row['vtvl_code'], 'CM76')
        self.assertEqual(row['grade'], self.g[4].name)
