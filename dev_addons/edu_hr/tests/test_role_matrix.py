"""B2 – Dashboard ma trận phân quyền: lưới CHỈ ĐỌC (dịch vụ máy chủ `edu.hr.role.matrix`).

Quyền: chỉ Admin kiêm Phụ trách đọc được (máy chủ kiểm lại, không tin máy khách). Tham số lạ (đơn vị/vai/trạng thái/trang)
bị từ chối. Lưới chỉ trả trường cần hiển thị, không lộ dữ liệu riêng tư.
"""
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import sd
from .test_role_assignment import D09, D10, D11, RoleCase


class MatrixCase(RoleCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Matrix = cls.env['edu.hr.role.matrix']
        cls.system_only = cls._make_user('b2_matrix_system_only', [cls.env.ref('base.group_system').id])

    def rows(self, filters=None, user=None, **kwargs):
        return self.Matrix.with_user(user or self.admin2).search_rows({} if filters is None else filters, **kwargs)

    def row_of(self, employee, filters=None):
        data = self.rows(dict(filters or {}, query=employee.staff_code), limit=100)
        found = [row for row in data['rows'] if row['id'] == employee.id]
        self.assertEqual(len(found), 1, data)
        return found[0]


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleMatrixAccess(MatrixCase):
    """Vai khác Admin kiêm Phụ trách không đọc được dù gọi thẳng RPC."""

    def test_only_the_hr_admin_reads_every_service_function(self):
        outsiders = (self.head_person.user_id, self.rector_person.user_id, self.manager, self.plain, self.system_only)
        for user in outsiders:
            with self.subTest(user=user.login):
                matrix = self.Matrix.with_user(user)
                self.denied(lambda: matrix.get_config())
                self.denied(lambda: matrix.get_positions())
                self.denied(lambda: matrix.search_rows({}))
                self.denied(lambda: matrix.search_rows({'query': 'a'}, page=1, limit=10))
        self.assertTrue(self.Matrix.with_user(self.admin2).get_config())
        self.assertTrue(self.Matrix.with_user(self.admin).search_rows({}))

    def test_a_forged_employee_or_unit_id_is_rejected_not_trusted(self):
        for bad in (10 ** 9, -5, 'x', 1.5, True):
            with self.subTest(unit=bad):
                self.denied(lambda: self.rows({'unit_id': bad}), UserError)
        other_company = self.env['res.company'].create({'name': 'Công ty khác B2'})
        stranger = self.env['hr.department'].with_company(other_company).create({
            'name': 'Đơn vị công ty khác', 'company_id': other_company.id})
        self.denied(lambda: self.rows({'unit_id': stranger.id}), UserError)
        self.denied(lambda: self.rows({'employee_id': 1}), UserError)          # khóa lọc không có trong danh sách cho phép

    def test_unknown_role_state_and_paging_values_are_rejected(self):
        self.denied(lambda: self.rows({'role': 'root'}), UserError)
        self.denied(lambda: self.rows({'state': 'hacked'}), UserError)
        self.denied(lambda: self.rows({'query': 5}), UserError)
        self.denied(lambda: self.rows([]), UserError)
        self.denied(lambda: self.rows({}, page='2'), UserError)
        self.denied(lambda: self.rows({}, page=0), UserError)
        self.denied(lambda: self.rows({}, limit=0), UserError)

    def test_the_row_keys_expose_no_private_data(self):
        row = self.row_of(self._person(self.faculty))
        self.assertEqual(set(row), {
            'id', 'name', 'staff_code', 'unit_id', 'unit', 'subject', 'vtvl_code', 'grade', 'is_lecturer', 'is_staff',
            'has_account', 'chips', 'concurrent'})


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleMatrixConfig(MatrixCase):

    def test_config_lists_the_nine_columns_in_order(self):
        config = self.Matrix.with_user(self.admin2).get_config()
        self.assertEqual([col['key'] for col in config['columns']], [
            'lecturer', 'staff', 'rector', 'vice_rector', 'head_unit', 'deputy_unit', 'head_subject', 'deputy_subject',
            'secretary_faculty'])
        self.assertEqual({col['kind'] for col in config['columns'][:2]}, {'flag'})
        self.assertEqual({col['kind'] for col in config['columns'][2:]}, {'role'})
        self.assertEqual({state['key'] for state in config['states']},
                         {'pending', 'waiting', 'suspended', 'effective', 'ended'})
        self.assertEqual(config['limit'], {'default': 50, 'max': 100})
        self.assertIn(self.faculty.id, {unit['id'] for unit in config['units']})

    def test_positions_catalog_has_the_22_management_titles_with_ql_codes(self):
        rows = self.Matrix.with_user(self.admin2).get_positions()
        coded = [row for row in rows if row['code']]
        self.assertEqual(len(coded), 22)
        self.assertEqual([row['code'] for row in coded], sorted(row['code'] for row in coded))
        by_code = {row['code']: row for row in coded}
        self.assertEqual(by_code['QL31']['name'], 'Trưởng khoa')
        self.assertIn('Khoa', by_code['QL31']['applies_to'])
        self.assertEqual(rows[-1]['name'], 'Thư ký khoa')                       # không tự đặt mã cho vai không có trong 56 mã
        self.assertEqual(rows[-1]['code'], '')

    def test_the_party_office_exception_is_listed_for_ql38_and_ql48(self):
        office = self.env['hr.department'].create({
            'name': 'Văn phòng Đảng ủy B2', 'unit_code': 'VP-DANGUY', 'company_id': self.env.company.id,
            'unit_type_id': self.env.ref('edu_hr.unit_type_phong').id})
        by_code = {row['code']: row for row in self.Matrix.with_user(self.admin2).get_positions() if row['code']}
        self.assertIn(office.name, by_code['QL38']['exceptions'])
        self.assertIn(office.name, by_code['QL48']['exceptions'])
        self.assertEqual(by_code['QL33']['exceptions'], [])


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleMatrixRows(MatrixCase):

    def test_head_of_faculty_shows_the_title_with_the_ql_code_and_the_column(self):
        employee = self._person(self.faculty)
        self.assign(employee)
        row = self.row_of(employee)
        chip, = row['chips']
        self.assertEqual((chip['title'], chip['code'], chip['column'], chip['kind']),
                         ('Trưởng khoa · QL31', 'QL31', 'head_unit', 'assignment'))
        self.assertEqual((chip['state'], chip['unit'], chip['unit_id'], chip['source']),
                         ('effective', self.faculty.name, self.faculty.id, 'matrix'))
        self.assertEqual((row['unit'], row['subject'], row['is_lecturer'], row['is_staff']),
                         (self.faculty.name, '', True, False))

    def test_a_subject_row_shows_the_faculty_as_unit_and_the_subject_separately(self):
        row = self.row_of(self._person(self.subject))
        self.assertEqual((row['unit'], row['subject']), (self.faculty.name, self.subject.name))

    def test_party_office_head_is_titled_ql38_and_a_plain_office_head_ql33(self):
        office = self.env['hr.department'].create({
            'name': 'Văn phòng Đảng ủy B2b', 'unit_code': 'VP-DANGUY', 'company_id': self.env.company.id,
            'unit_type_id': self.env.ref('edu_hr.unit_type_phong').id})
        plain = self.env['hr.department'].create({
            'name': 'Phòng thường B2', 'company_id': self.env.company.id,
            'unit_type_id': self.env.ref('edu_hr.unit_type_phong').id})
        a, b = self._person(office), self._person(plain)
        self.assign(a, 'head_office', office)
        self.assign(b, 'head_office', plain)
        self.assertEqual(self.row_of(a)['chips'][0]['title'], 'Chánh văn phòng Đảng ủy · QL38')
        self.assertEqual(self.row_of(b)['chips'][0]['title'], 'Trưởng phòng · QL33')

    def test_school_roles_have_no_unit(self):
        employee = self._person(self.faculty)
        self.assign(employee, 'rector')
        chip, = self.row_of(employee)['chips']
        self.assertEqual((chip['column'], chip['title'], chip['unit_id']), ('rector', 'Hiệu trưởng · QL10', False))

    def test_one_person_with_several_roles_has_several_chips(self):
        employee = self._person(self.faculty)
        self.assign(employee, 'deputy_faculty')
        self.assign(employee, 'head_center', self.center)
        columns = sorted(chip['column'] for chip in self.row_of(employee)['chips'])
        self.assertEqual(columns, ['deputy_unit', 'head_unit'])

    def test_a_person_without_account_shows_the_stored_role_as_waiting(self):
        employee = self._person(self.faculty, with_user=False)
        self.assign(employee)
        row = self.row_of(employee)
        self.assertFalse(row['has_account'])
        self.assertEqual(row['chips'][0]['state'], 'waiting')

    def test_a_hand_made_grant_shows_as_a_read_only_grant_chip_without_duplicates(self):
        employee = self._person(self.faculty)
        grant = self.Grant.create({'user_id': employee.user_id.id, 'role': 'deputy_faculty',
                                   'department_id': self.faculty.id, 'date_from': sd(2026, 1, 1)})
        row = self.row_of(employee)
        chip, = row['chips']
        self.assertEqual((chip['kind'], chip['id'], chip['title'], chip['source']),
                         ('grant', grant.id, 'Phó Trưởng khoa · QL41', 'grant'))
        self.assign(employee, 'deputy_faculty')                                  # vai trò nhận lại dòng cấp tay: một chip
        chip, = self.row_of(employee)['chips']
        self.assertEqual(chip['kind'], 'assignment')

    def test_concurrent_posts_are_shown_read_only(self):
        employee = self._person(self.faculty)
        self.env['edu.hr.concurrent.post'].sudo().create({
            'employee_id': employee.id, 'department_id': self.center.id, 'date_from': D10,
            'decision_no': 'QĐ-KN-B2', 'position_id': self.env.ref('edu_hr.position_chuyen_vien').id})   # P4b: kiêm nhiệm nhận chức vụ không quản lý
        row = self.row_of(employee)
        post, = row['concurrent']
        self.assertEqual((post['unit'], post['title']), (self.center.name, 'Chuyên viên'))
        self.assertEqual(row['chips'], [])                                       # kiêm nhiệm không phải vai quản lý

    def test_ended_roles_stay_visible_as_ended_only_while_active_records(self):
        employee = self._person(self.faculty)
        record = self.assign(employee, date_from=D09)
        record.with_user(self.admin2).action_end(D09, 'QĐ-HẾT-B2')
        chip, = self.row_of(employee)['chips']
        self.assertEqual(chip['state'], 'ended')
        self.assertEqual(chip['date_to'], str(D09))

    def test_archived_or_departed_employees_are_not_listed(self):
        employee = self._person(self.faculty)
        employee.sudo().write({'active': False})
        self.assertFalse(self.rows({'query': employee.staff_code})['rows'])

    def test_records_without_a_staff_code_are_not_listed(self):
        """Đợt 2.21 (T7): hồ sơ không có mã nhân sự (ví dụ hồ sơ kỹ thuật của tài khoản quản trị Odoo) không phải nhân sự của
        trường: không hiện trên lưới và không tính vào tổng, kể cả khi tìm theo tên."""
        before = self.rows({})['total']
        ghost = self.env['hr.employee'].create({'name': 'Hồ sơ không mã T7'})
        self.assertFalse(ghost.staff_code)
        self.assertFalse(self.rows({'query': 'Hồ sơ không mã T7'})['rows'])
        self.assertEqual(self.rows({})['total'], before)
        real = self._person(self.faculty)
        self.assertEqual(self.rows({})['total'], before + 1)
        self.assertEqual(self.row_of(real)['staff_code'], real.staff_code)

    def test_the_vtvl_and_grade_columns_show_the_record_values_or_stay_empty(self):
        """Cột Mã VTVL/Bậc lấy từ hồ sơ: có VTVL + bậc thì hiện cả hai; chỉ VTVL thì bậc rỗng; không có thì cả hai rỗng."""
        ref = self.env.ref
        full = self._person(self.faculty, vtvl_id=ref('edu_hr.vtvl_cm76').id, grade_id=ref('edu_hr.grade_4').id)
        only_code = self._person(self.faculty, vtvl_id=ref('edu_hr.vtvl_cm76').id)
        nothing = self._person(self.faculty)
        only_code.sudo().write({'grade_id': False})
        self.assertEqual({key: self.row_of(full)[key] for key in ('vtvl_code', 'grade')}, {'vtvl_code': 'CM76', 'grade': 'Bậc 4'})
        self.assertEqual(self.row_of(only_code)['vtvl_code'], 'CM76')
        self.assertFalse(self.row_of(only_code)['grade'])
        self.assertEqual({key: self.row_of(nothing)[key] for key in ('vtvl_code', 'grade')}, {'vtvl_code': '', 'grade': ''})


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleMatrixFilters(MatrixCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.p_head = cls._person(cls.faculty, name='An Trưởng Khoa Lọc')
        cls.p_deputy = cls._person(cls.faculty, name='Bình Phó Khoa Lọc')
        cls.p_sub = cls._person(cls.subject, name='Chi Bộ Môn Lọc', is_lecturer=False, is_staff=True)
        cls.p_other = cls._person(cls.faculty2, name='Dũng Khoa Hai Lọc')
        cls.p_nouser = cls._person(cls.faculty, with_user=False, name='Em Chưa Tài Khoản Lọc')
        cls.assign(cls.p_head)
        cls.assign(cls.p_deputy, 'deputy_faculty')
        cls.assign(cls.p_nouser, 'deputy_faculty')
        cls.mine = cls.p_head | cls.p_deputy | cls.p_sub | cls.p_other | cls.p_nouser

    def ids(self, filters, **kwargs):
        data = self.rows(dict(filters, query=filters.get('query', 'Lọc')), limit=100, **kwargs)
        return [row['id'] for row in data['rows']]

    def test_search_by_name_and_by_staff_code(self):
        self.assertEqual(set(self.ids({})), set(self.mine.ids))
        self.assertEqual(self.ids({'query': 'trưởng khoa lọc'}), [self.p_head.id])
        self.assertEqual(self.ids({'query': self.p_sub.staff_code}), [self.p_sub.id])

    def test_filter_by_unit_includes_the_subjects_below_it(self):
        self.assertEqual(set(self.ids({'unit_id': self.faculty.id})),
                         {self.p_head.id, self.p_deputy.id, self.p_sub.id, self.p_nouser.id})
        self.assertEqual(self.ids({'unit_id': self.subject.id}), [self.p_sub.id])
        self.assertEqual(self.ids({'unit_id': self.faculty2.id}), [self.p_other.id])

    def test_filter_by_role_column_or_exact_role(self):
        self.assertEqual(self.ids({'role': 'head_unit'}), [self.p_head.id])
        self.assertEqual(set(self.ids({'role': 'deputy_unit'})), {self.p_deputy.id, self.p_nouser.id})
        self.assertEqual(self.ids({'role': 'deputy_faculty'}).count(self.p_deputy.id), 1)
        self.assertEqual(self.ids({'role': 'head_subject'}), [])

    def test_filter_by_flag_columns(self):
        self.assertEqual(self.ids({'role': 'staff'}), [self.p_sub.id])
        self.assertNotIn(self.p_sub.id, self.ids({'role': 'lecturer'}))

    def test_filter_people_without_any_management_role(self):
        self.assertEqual(set(self.ids({'role': 'none'})), {self.p_sub.id, self.p_other.id})
        manual = self._person(self.faculty2, name='Giang Cấp Tay Lọc')
        self.Grant.create({'user_id': manual.user_id.id, 'role': 'head_faculty', 'department_id': self.faculty2.id,
                           'date_from': sd(2026, 1, 1)})
        self.assertNotIn(manual.id, self.ids({'role': 'none'}))                    # quyền cấp tay cũng là vai quản lý

    def test_filter_by_effective_state(self):
        self.assertEqual(set(self.ids({'state': 'effective'})), {self.p_head.id, self.p_deputy.id})
        self.assertEqual(self.ids({'state': 'waiting'}), [self.p_nouser.id])
        self.assertEqual(self.ids({'state': 'ended'}), [])
        self.assertEqual(self.ids({'state': 'effective', 'role': 'head_unit'}), [self.p_head.id])
        self.assertEqual(self.ids({'state': 'waiting', 'role': 'head_unit'}), [])

    def test_group_by_unit_orders_rows_by_unit_then_name(self):
        data = self.rows({'query': 'Lọc', 'group_by_unit': True}, limit=100)
        units = [row['unit_id'] for row in data['rows']]
        seen = []
        for unit_id in units:                                                     # mỗi đơn vị là MỘT khối liền nhau
            if not seen or seen[-1] != unit_id:
                seen.append(unit_id)
        self.assertEqual(len(seen), len(set(seen)))
        self.assertTrue(data['group_by_unit'])


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleMatrixOrder(MatrixCase):
    """Thứ tự lưới: theo MÃ NHÂN SỰ tăng dần (khóa phụ: họ tên, id); khi nhóm theo đơn vị thì theo mã trong từng nhóm."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Tên đặt NGƯỢC thứ tự chữ cái so với mã, để thứ tự theo tên và theo mã khác hẳn nhau.
        cls.p_0201 = cls._person(cls.faculty, with_user=False, name='An Thứ Tự Mã', staff_code='0201')
        cls.p_0101 = cls._person(cls.faculty2, with_user=False, name='Bình Thứ Tự Mã', staff_code='0101')
        cls.p_0007 = cls._person(cls.faculty, with_user=False, name='Yến Thứ Tự Mã', staff_code='0007')
        cls.p_0001 = cls._person(cls.faculty2, with_user=False, name='Zeta Thứ Tự Mã', staff_code='0001')

    def codes(self, filters=None, **kwargs):
        data = self.rows(dict(filters or {}, query='Thứ Tự Mã'), limit=100, **kwargs)
        return [row['staff_code'] for row in data['rows']]

    def test_rows_are_ordered_by_staff_code_ascending(self):
        self.assertEqual(self.codes(), ['0001', '0007', '0101', '0201'])

    def test_group_by_unit_keeps_each_unit_in_one_block_ordered_by_staff_code(self):
        data = self.rows({'query': 'Thứ Tự Mã', 'group_by_unit': True}, limit=100)
        by_unit = {}
        blocks = []
        for row in data['rows']:
            if not blocks or blocks[-1] != row['unit_id']:
                blocks.append(row['unit_id'])
            by_unit.setdefault(row['unit_id'], []).append(row['staff_code'])
        self.assertEqual(len(blocks), len(set(blocks)), 'mỗi đơn vị là MỘT khối liền nhau')
        self.assertEqual(by_unit, {self.faculty.id: ['0007', '0201'], self.faculty2.id: ['0001', '0101']})

    def test_paging_follows_the_staff_code_order(self):
        pages = [[row['staff_code'] for row in self.rows({'query': 'Thứ Tự Mã'}, page=page, limit=3)['rows']]
                 for page in (1, 2)]
        self.assertEqual(pages, [['0001', '0007', '0101'], ['0201']])


@tagged('post_install', '-at_install', 'edu_hr')
class TestRoleMatrixPaging(MatrixCase):

    def test_pages_split_on_the_server_and_are_clamped(self):
        people = [self._person(self.faculty2, name='Trang %02d Phân' % index) for index in range(7)]
        first = self.rows({'query': 'Phân'}, page=1, limit=3)
        self.assertEqual((first['total'], first['pages'], first['page'], first['limit']), (7, 3, 1, 3))
        self.assertEqual(len(first['rows']), 3)
        third = self.rows({'query': 'Phân'}, page=3, limit=3)
        self.assertEqual(len(third['rows']), 1)
        beyond = self.rows({'query': 'Phân'}, page=99, limit=3)
        self.assertEqual((beyond['page'], len(beyond['rows'])), (3, 1))
        names = [row['name'] for page in (1, 2, 3) for row in self.rows({'query': 'Phân'}, page=page, limit=3)['rows']]
        by_code = sorted(people, key=lambda person: (person.staff_code, person.name))   # thứ tự theo mã nhân sự
        self.assertEqual(names, [person.name for person in by_code])
        huge = self.rows({'query': 'Phân'}, limit=10 ** 6)
        self.assertEqual(huge['limit'], 100)

    def test_an_empty_result_is_one_empty_page(self):
        data = self.rows({'query': 'khong-ton-tai-b2'})
        self.assertEqual((data['rows'], data['total'], data['pages'], data['page']), ([], 0, 1, 1))
