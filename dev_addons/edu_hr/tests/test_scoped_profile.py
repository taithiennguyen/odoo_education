from datetime import timedelta

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged

from ..text_utils import norm_text
from .common import EduHrCase


@tagged('post_install', '-at_install', 'edu_hr')
class TestScopedProfile(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.grants = env['edu.hr.scope.grant']
        cls.today = cls.grants._scope_today()
        cls.rector = cls._make_user('scope_rector', [env.ref('base.group_user').id])
        cls.head = cls._make_user('scope_faculty', [env.ref('base.group_user').id])
        cls.center_head = cls._make_user('scope_center', [env.ref('base.group_user').id])
        units = env['hr.department']
        cls.faculty = units.create({'name': 'Khoa trong phạm vi', 'company_id': env.company.id,
                                    'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        cls.subject = units.create({'name': 'Bộ môn trực thuộc', 'company_id': env.company.id,
                                    'unit_type_id': env.ref('edu_hr.unit_type_bo_mon').id,
                                    'parent_id': cls.faculty.id})
        cls.center = units.create({'name': 'Trung tâm', 'company_id': env.company.id,
                                   'unit_type_id': env.ref('edu_hr.unit_type_trung_tam').id})
        cls.inside, cls.outside = env['hr.employee'].create([
            {'name': 'Nhân sự trong phạm vi', 'staff_code': 'SCOPE-IN',
             'is_lecturer': True, 'department_id': cls.subject.id},
            {'name': 'Nhân sự ngoài phạm vi', 'staff_code': 'SCOPE-OUT',
             'is_staff': True, 'department_id': cls.center.id},
        ])

    def grant(self, user, role, unit=None, **values):
        return self.grants.create({
            'user_id': user.id, 'role': role, 'department_id': unit.id if unit else False, **values,
        })

    def profiles(self, user):
        return self.env['edu.hr.scoped.profile'].with_user(user)

    def chart(self, user):
        return self.env['edu.hr.organization.chart'].with_user(user)

    def test_school_scope_is_read_only(self):
        grant = self.grant(self.rector, 'rector')
        profiles = self.profiles(self.rector)
        self.assertGreaterEqual(profiles.school_dashboard(grant.id)['total'], 2)
        self.assertFalse(profiles.read_profile(self.inside.id)['can_edit_alias'])
        self.assertFalse(profiles.read_profile(self.outside.id)['can_edit_alias'])
        with self.assertRaises(AccessError):
            profiles.update_profile(self.inside.id, {'alias_name': 'Tên mới'})
        with self.assertRaises(AccessError):
            profiles.create_profile(self.subject.id, {'name': 'Ngoài quyền'}, grant.id)
        with self.assertRaises(AccessError):
            profiles.remove_profile(self.inside.id, self.subject.id, grant.id)
        with self.assertRaises(AccessError):
            self.grants.with_user(self.rector).search([])
        with self.assertRaises(AccessError):
            self.inside.with_user(self.rector).read(['staff_code'])

    def test_faculty_scope_automatically_allows_edit_and_audits_actor(self):
        grant = self.grant(self.head, 'head_faculty', self.faculty)
        profiles = self.profiles(self.head)
        self.assertEqual([item['id'] for item in profiles.list_profiles('SCOPE-')['rows']],
                         [self.inside.id])
        with self.assertRaises(AccessError):
            profiles.read_profile(self.outside.id)
        self.assertTrue(profiles.read_profile(self.inside.id, grant.id)['can_edit_alias'])
        with self.assertRaises(AccessError):
            profiles.update_profile(self.inside.id, {'department_id': self.center.id}, grant.id)
        self.assertFalse(self.inside.alias_name)
        self.assertEqual(profiles.update_profile(self.inside.id, {'alias_name': 'Tên mới'})['alias_name'],
                         'Tên mới')
        audit = self.env['edu.hr.audit.log'].search(
            [('employee_id', '=', self.inside.id), ('field_name', '=', 'alias_name')], limit=1,
        )
        self.assertEqual(audit.user_id, self.head)
        self.assertEqual(audit.new_value, 'Tên mới')

    def post_vals(self):
        """Kiêm nhiệm do người dùng tạo bắt buộc chức vụ và số quyết định (Đợt E)."""
        position = self.env['edu.hr.position'].search([('name', '=', 'Chức vụ thử phạm vi')]) or \
            self.env['edu.hr.position'].create({'name': 'Chức vụ thử phạm vi'})
        return {'position_id': position.id, 'decision_no': 'QĐ-KN'}

    def test_concurrent_and_future_assignments_follow_effective_date(self):
        self.grant(self.head, 'head_faculty', self.faculty)
        center_grant = self.grant(self.center_head, 'head_center', self.center)
        faculty = self.profiles(self.head)
        center = self.profiles(self.center_head)
        post = self.env['edu.hr.concurrent.post'].create({
            'employee_id': self.inside.id, 'department_id': self.center.id,
            'date_from': self.today + timedelta(days=1), **self.post_vals(),
        })
        with self.assertRaises(AccessError):
            center.read_profile(self.inside.id)
        post.date_from = self.today
        self.assertEqual(center.read_profile(self.inside.id)['id'], self.inside.id)
        self.assertEqual(faculty.read_profile(self.inside.id)['id'], self.inside.id)
        post.unlink()
        self.inside.create_version({'date_version': self.today, 'department_id': self.center.id}).write({
            'department_id': self.center.id,
        })
        with self.assertRaises(AccessError):
            faculty.read_profile(self.inside.id)
        self.assertEqual(center.read_profile(self.inside.id)['id'], self.inside.id)
        center_grant.write({'date_from': self.today - timedelta(days=2),
                            'date_to': self.today - timedelta(days=1)})
        with self.assertRaises(AccessError):
            center.read_profile(self.inside.id)

    def test_grant_rejects_wrong_unit_and_admin(self):
        for user, role, unit in (
            (self.head, 'head_faculty', self.center),
            (self.manager, 'rector', None),
        ):
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                self.grant(user, role, unit)

    def test_school_read_does_not_extend_unit_write_scope(self):
        school = self.grant(self.head, 'vice_rector')
        grant = self.grant(self.head, 'deputy_faculty', self.faculty)
        profiles = self.profiles(self.head)
        self.assertEqual([row['id'] for row in profiles.get_workspace()], [school.id, grant.id])
        self.assertFalse(profiles.read_profile(self.inside.id, school.id)['can_edit_alias'])
        self.assertTrue(profiles.read_profile(self.inside.id)['can_edit_alias'])
        self.assertFalse(profiles.read_profile(self.outside.id)['can_edit_alias'])
        with self.assertRaises(AccessError):
            profiles.update_profile(self.outside.id, {'alias_name': 'Ngoài phạm vi'})
        grant.active = False
        self.assertFalse(profiles.read_profile(self.inside.id)['can_edit_alias'])
        with self.assertRaises(AccessError):
            profiles.list_profiles('', 0, grant.id)

    def test_institute_can_create_update_and_archive_in_child_subject(self):
        unit_type = self.env.ref('edu_hr.unit_type_vien')
        institute = self.env['hr.department'].create({
            'name': 'Viện trong phạm vi', 'company_id': self.env.company.id, 'unit_type_id': unit_type.id,
        })
        self.subject.parent_id = institute
        grant = self.grant(self.head, 'deputy_institute', institute)
        profiles = self.profiles(self.head)
        with self.assertRaises(AccessError):
            profiles.create_profile(self.center.id, {'name': 'Ngoài phạm vi'}, grant.id)
        with self.assertRaises(AccessError):
            profiles.school_dashboard(grant.id)

        result = profiles.create_profile(self.subject.id, {
            'name': 'Hồ sơ mới', 'staff_code': 'SCOPE-CREATED', 'is_staff': True,
        }, grant.id)
        employee = self.env['hr.employee'].browse(result['id'])
        self.assertEqual(employee.department_id, self.subject)
        self.assertEqual(result['removal_targets'][0]['kind'], 'main')
        profiles.update_profile(employee.id, {'work_phone': '0123456789'}, grant.id)
        self.assertEqual(employee.work_phone, '0123456789')
        self.assertEqual(profiles.remove_profile(employee.id, self.subject.id, grant.id), 'archived')
        self.assertTrue(employee.exists())
        self.assertFalse(employee.active)
        # Xóa mềm có dấu vết riêng: ai xóa, khi nào; không phải nghỉ việc
        self.assertEqual(employee.deleted_by_id, self.head)
        self.assertTrue(employee.deleted_at)
        self.assertEqual(employee.work_status, 'active')
        self.assertTrue(employee.with_context(active_test=False).version_ids)
        self.assertTrue(self.env['edu.hr.audit.log'].search_count([
            ('employee_id', '=', employee.id), ('field_name', '=', 'active'),
            ('user_id', '=', self.head.id),
        ]))

    def test_scoped_removal_locks_linked_account_temporarily(self):
        grant = self.grant(self.head, 'head_faculty', self.faculty)
        account = self._make_user('scope_removed', [self.env.ref('base.group_user').id])
        self.inside.write({'user_id': account.id})
        self.assertEqual(self.profiles(self.head).remove_profile(self.inside.id, self.subject.id, grant.id),
                         'archived')
        self.assertFalse(self.inside.active)
        self.assertEqual(self.inside.deleted_by_id, self.head)
        self.assertEqual(account.edu_hr_account_state, 'inactive')   # tạm khóa; Admin mở lại khi khôi phục
        self.assertFalse(account.active)

    def test_scoped_user_cannot_archive_through_orm_or_forge_deletion(self):
        self.grant(self.head, 'head_faculty', self.faculty)
        with self.assertRaises(AccessError):
            self.inside.with_user(self.head).write({'active': False})
        with self.assertRaises(AccessError):
            self.inside.with_user(self.head).sudo().write({'active': False})
        with self.assertRaises(AccessError):
            self.inside.with_user(self.head).sudo().write({'deleted_by_id': self.head.id})
        self.assertTrue(self.inside.active)

    def test_remove_concurrent_assignment_effective_today_keeps_employee_and_other_posts(self):
        grant = self.grant(self.center_head, 'head_center', self.center)
        posts = self.env['edu.hr.concurrent.post'].create([
            {'employee_id': self.inside.id, 'department_id': unit.id, 'date_from': self.today,
             **self.post_vals()}
            for unit in (self.center, self.faculty)
        ])
        profiles = self.profiles(self.center_head)
        self.assertEqual(profiles.read_profile(self.inside.id, grant.id)['removal_targets'], [{
            'id': self.center.id, 'name': self.center.name, 'kind': 'concurrent',
        }])
        with self.assertRaises(AccessError):
            profiles.remove_profile(self.inside.id, self.subject.id, grant.id)
        self.assertEqual(profiles.remove_profile(self.inside.id, self.center.id, grant.id), 'ended')
        self.assertTrue(self.inside.active)
        self.assertEqual(self.inside.department_id, self.subject)
        self.assertEqual((posts[0].date_from, posts[0].date_to, posts[0].state),
                         (self.today, self.today, 'ended'))
        self.assertFalse(posts[1].date_to)
        self.assertEqual(posts[1].state, 'running')
        self.assertTrue(posts.exists())
        self.assertTrue(self.inside.sudo().is_staff)    # kiêm nhiệm ở khoa còn chạy: dấu cấp chuyển sang, chưa thu hồi
        self.assertTrue(posts[1].staff_role_granted)
        with self.assertRaises(AccessError):
            profiles.read_profile(self.inside.id, grant.id)
        self.assertNotIn(self.inside.id, [
            item['id'] for item in self.chart(self.center_head).get_branch(self.center.id)['members']
        ])

    def test_home_action_uses_effective_roles(self):
        admin = self.env.ref('base.user_admin')
        self.assertEqual(admin._edu_hr_home_action(), 'edu_hr.action_edu_hr_org_chart')
        self.assertFalse(self.head._edu_hr_home_action())
        grant = self.grant(self.head, 'head_faculty', self.faculty)
        self.assertEqual(self.head._edu_hr_home_action(), 'edu_hr.action_scoped_profiles')
        self.assertEqual(self.profiles(self.head).get_workspace()[0]['department_id'], self.faculty.id)
        grant.active = False
        self.assertFalse(self.head._edu_hr_home_action())

    def test_scoped_write_checks_selected_grant_and_blocks_account_email(self):
        grant = self.grant(self.head, 'head_faculty', self.faculty)
        another_grant = self.grant(self.center_head, 'head_center', self.center)
        self.inside.user_id = self.plain
        profiles = self.profiles(self.head)
        self.assertNotIn('work_email', profiles.read_profile(self.inside.id, grant.id)['editable_fields'])
        with self.assertRaises(AccessError):
            profiles.update_profile(self.inside.id, {'work_email': 'changed@example.invalid'}, grant.id)
        with self.assertRaises(AccessError):
            profiles.update_profile(self.inside.id, {'alias_name': 'Không hợp lệ'}, another_grant.id)

    def test_chart_reuses_unit_scope_and_preserves_branch_path(self):
        another_faculty = self.env['hr.department'].create({
            'name': 'Khoa ngoài phạm vi', 'company_id': self.env.company.id,
            'unit_type_id': self.env.ref('edu_hr.unit_type_khoa').id,
        })
        self.grant(self.head, 'head_faculty', self.faculty)
        self.grant(self.rector, 'rector')
        school_units = {item['id'] for item in self.chart(self.rector).get_branch()['children']}
        self.assertTrue({self.faculty.id, another_faculty.id}.issubset(school_units))
        chart = self.chart(self.head)
        self.assertEqual([item['id'] for item in chart.get_branch()['children']], [self.faculty.id])
        branch = chart.get_branch(self.subject.id)
        self.assertEqual([item['id'] for item in branch['breadcrumbs']],
                         [self.faculty.id, self.subject.id])
        self.assertEqual([item['id'] for item in branch['members']], [self.inside.id])
        profile = chart.get_member_profile(self.subject.id, self.inside.id)
        self.assertEqual(profile['staff_code'], 'SCOPE-IN')
        self.assertNotIn('management_action', profile)
        with self.assertRaises(AccessError):
            chart.get_branch(self.center.id)
        with self.assertRaises(AccessError):
            chart.get_branch(another_faculty.id)
        with self.assertRaises(AccessError):
            chart.get_member_profile(self.subject.id, self.outside.id)
        with self.assertRaises(AccessError):
            self.chart(self.plain).get_branch()

    def test_chart_only_shows_effective_concurrent_posts(self):
        self.grant(self.center_head, 'head_center', self.center)
        chart = self.chart(self.center_head)
        post = self.env['edu.hr.concurrent.post'].create({
            'employee_id': self.inside.id, 'department_id': self.center.id,
            'date_from': self.today + timedelta(days=1),
            'position_id': self.env['edu.hr.position'].create({'name': 'Phụ trách chương trình'}).id,
            'decision_no': 'QĐ-KN',
        })
        self.assertEqual([item['id'] for item in chart.get_branch(self.center.id)['members']],
                         [self.outside.id])
        post.date_from = self.today
        branch = chart.get_branch(self.center.id)
        member = next(item for item in branch['members'] if item['id'] == self.inside.id)
        self.assertTrue(member['concurrent'])
        self.assertEqual(member['title'], 'Phụ trách chương trình')
        self.assertFalse(chart.get_member_profile(self.center.id, self.inside.id)['department'])

    def test_chart_uses_real_board_assignments_and_admin_form(self):
        board = self.env['hr.department'].create({
            'name': 'Ban Giám hiệu', 'company_id': self.env.company.id,
            'unit_type_id': self.env.ref('edu_hr.unit_type_ban').id,
        })
        leader = self.env['hr.employee'].create({
            'name': 'Người phụ trách trường', 'staff_code': 'SCOPE-LEADER', 'is_lecturer': True,
            'department_id': board.id, 'position_title': 'Hiệu trưởng',
        })
        self.grant(self.rector, 'rector')
        leader_chart = self.chart(self.rector)
        self.assertEqual(leader_chart.get_branch(board.id)['members'][0]['title'], 'Hiệu trưởng')
        self.assertEqual(leader_chart.get_branch(board.id)['members'][0]['group'], 'head')
        self.assertNotIn('management_action',
                         leader_chart.get_member_profile(board.id, leader.id))
        admin = self.env.ref('base.user_admin')
        action = self.chart(admin).get_member_profile(board.id, leader.id)['management_action']
        self.assertEqual((action['res_model'], action['res_id'], action['target']),
                         ('hr.employee', leader.id, 'new'))

    def test_chart_groups_school_units_without_changing_parent_links(self):
        units = self.env['hr.department']
        school = units.create({
            'name': 'Trường mẫu', 'unit_type_id': self.env.ref('edu_hr.unit_type_truong').id,
        })
        board = units.create({
            'name': 'Ban Giám hiệu mẫu', 'parent_id': school.id,
            'unit_type_id': self.env.ref('edu_hr.unit_type_ban').id,
        })
        faculty, office, center = units.create([
            {'name': label, 'parent_id': parent.id,
             'unit_type_id': self.env.ref('edu_hr.unit_type_' + unit_type).id}
            for label, parent, unit_type in (
                ('Khoa mẫu', school, 'khoa'), ('Phòng mẫu', board, 'phong'),
                ('Trung tâm mẫu', school, 'trung_tam'),
            )
        ])
        chart = self.env['edu.hr.organization.chart']
        overview = chart._overview(school, school | board | faculty | office | center)
        self.assertEqual(overview['board']['id'], board.id)
        self.assertEqual({group['key']: [node['id'] for node in group['units']]
                          for group in overview['groups']},
                         {'academic': [faculty.id], 'office': [office.id], 'center': [center.id]})
        self.assertEqual(office.parent_id, board)

    def test_chart_groups_every_catalog_position_by_its_vtvl_code(self):
        """B4: 24 chức vụ của danh mục đều rơi đúng nhóm nhờ mã VTVL quản lý (QL), không nhờ chữ của tên; "Chuyên viên" (T6) là
        chức vụ không quản lý nên rơi vào nhóm theo cờ của người (ở đây Chuyên viên)."""
        chart = self.env['edu.hr.organization.chart']
        person = self.env['hr.employee'].create({'name': 'Người thử nhóm', 'staff_code': 'GRP-1', 'is_staff': True})
        heads = ('Hiệu trưởng', 'Trưởng khoa', 'Viện trưởng', 'Trưởng phòng', 'Trưởng ban', 'Trưởng trạm Y tế',
                 'Giám đốc Trung tâm', 'Giám đốc Phân hiệu', 'Chánh văn phòng Đảng ủy', 'Tổng biên tập Tạp chí khoa học',
                 'Trưởng bộ môn')
        deputies = ('Phó Hiệu trưởng', 'Phó Trưởng khoa', 'Phó Viện trưởng', 'Phó Trưởng phòng', 'Phó Trưởng ban',
                    'Phó Trưởng trạm Y tế', 'Phó Giám đốc Trung tâm', 'Phó Giám đốc Phân hiệu',
                    'Phó Chánh văn phòng Đảng ủy', 'Phó Tổng biên tập Tạp chí khoa học', 'Phó Trưởng bộ môn')
        positions = self.env['edu.hr.position'].search([])
        by_name = {norm_text(position.name): position for position in positions}
        for names, expected in ((heads, 'head'), (deputies, 'deputy'), (('Thư ký khoa',), 'secretary'),
                                (('Chuyên viên',), 'staff')):
            for name in names:
                with self.subTest(name=name):
                    self.assertIn(norm_text(name), by_name)
                    self.assertEqual(chart._member_group(person, by_name[norm_text(name)]), expected)
        self.assertEqual(len(heads) + len(deputies) + 2, len(positions))              # không sót chức vụ nào của danh mục

