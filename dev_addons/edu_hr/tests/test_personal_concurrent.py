from datetime import date

from freezegun import freeze_time

from odoo.tests import tagged

from .common import EduHrCase, sd, st

NOW = st('2026-12-10 03:00:00')        # 10:00 ngày 10/12/2026 giờ Bangkok
D10 = sd(2026, 12, 10)
BLOCK = 'Nghiệp vụ chuyên viên'


@tagged('post_install', '-at_install', 'edu_hr')
class TestPersonalConcurrentBlock(EduHrCase):
    """Trang cá nhân: khối "Nghiệp vụ chuyên viên" lấy từ kiêm nhiệm đang hiệu lực; tên hiển thị kiêm nhiệm."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.main = env['hr.department'].create({'name': 'ĐV chính TCN', 'unit_code': 'PC_MAIN'})
        cls.x = env['hr.department'].create({'name': 'ĐV kiêm nhiệm X', 'unit_code': 'PC_X'})
        cls.y = env['hr.department'].create({'name': 'ĐV kiêm nhiệm Y', 'unit_code': 'PC_Y'})
        cls.job_main = env['hr.job'].create({'name': 'Giảng viên chính'})
        cls.job_x = env['hr.job'].create({'name': 'Chuyên viên đào tạo'})
        cls.job_y = env['hr.job'].create({'name': 'Chuyên viên khảo thí'})
        cls.pos_x = env['edu.hr.position'].create({'name': 'Phó phòng KN'})
        cls.pos_y = env['edu.hr.position'].create({'name': 'Trưởng ban KN'})
        cls.acct = cls._make_user('pc_user', [env.ref('edu_hr.group_edu_hr_lecturer').id])
        cls.emp = env['hr.employee'].create({
            'name': 'Nhân sự TCN', 'staff_code': 'PC-1', 'is_lecturer': True, 'is_staff': True,
            'department_id': cls.main.id, 'job_id': cls.job_main.id, 'position_title': 'Trưởng bộ môn'})
        cls.emp.write({'user_id': cls.acct.id})
        cls.other = env['hr.employee'].create({
            'name': 'Người khác TCN', 'staff_code': 'PC-2', 'is_lecturer': True, 'department_id': cls.main.id})
        cls.Post = env['edu.hr.concurrent.post']

    def _post(self, dept, emp=None, **extra):
        vals = {'employee_id': (emp or self.emp).id, 'department_id': dept.id, 'date_from': sd(2026, 12, 1),
                'position_id': self.pos_x.id, 'decision_no': 'QĐ-PC-1'}
        vals.update(extra)
        return self.Post.with_user(self.manager).create(vals)

    def _groups(self, mode='staff'):
        page = self.env['edu.hr.personal.view'].with_user(self.acct).get_personal_page(mode)
        return {g['title']: g['rows'] for g in page['groups']}

    @staticmethod
    def _as_dict(rows):
        return {row['label']: row['value'] for row in rows}

    def _assert_main_block_unchanged(self, groups):
        info = self._as_dict(groups['Thông tin công tác'])
        self.assertEqual(info['Đơn vị'], 'ĐV chính TCN')
        self.assertEqual(info['Chức danh'], 'Giảng viên chính')
        self.assertEqual(info['Chức vụ'], 'Trưởng bộ môn')

    # --- khối Nghiệp vụ chuyên viên ---
    @freeze_time(NOW)
    def test_without_running_post_block_uses_main_unit(self):
        groups = self._groups()
        block = self._as_dict(groups[BLOCK])
        self.assertEqual(block, {'Vị trí công việc': 'Giảng viên chính', 'Chức vụ': 'Trưởng bộ môn',
                                 'Đơn vị công tác': 'ĐV chính TCN'})
        self._assert_main_block_unchanged(groups)

    @freeze_time(NOW)
    def test_single_running_post_replaces_block_values(self):
        self._post(self.x, job_id=self.job_x.id)
        groups = self._groups()
        block = self._as_dict(groups[BLOCK])
        self.assertEqual(block, {'Vị trí công việc': 'Chuyên viên đào tạo', 'Chức vụ': 'Phó phòng KN',
                                 'Đơn vị công tác': 'ĐV kiêm nhiệm X'})
        self.assertNotIn('ĐV chính TCN', ' '.join(block.values()))
        self._assert_main_block_unchanged(groups)                    # khối bên trái vẫn là đơn vị chính

    @freeze_time(NOW)
    def test_post_without_job_shows_dash_not_main_job(self):
        self._post(self.x)
        block = self._as_dict(self._groups()[BLOCK])
        self.assertEqual(block['Vị trí công việc'], '—')
        self.assertEqual(block['Đơn vị công tác'], 'ĐV kiêm nhiệm X')

    @freeze_time(NOW)
    def test_several_running_posts_are_listed_one_by_one(self):
        self._post(self.x, job_id=self.job_x.id)
        self._post(self.y, job_id=self.job_y.id, position_id=self.pos_y.id, decision_no='QĐ-PC-2')
        rows = self._groups()[BLOCK]
        labels = [row['label'] for row in rows]
        self.assertEqual(len(labels), len(set(labels)))                # nhãn duy nhất (OWL dùng nhãn làm khóa)
        self.assertEqual(len(rows), 6)                                 # 2 kiêm nhiệm x 3 dòng
        text = ' | '.join('%s=%s' % (row['label'], row['value']) for row in rows)
        for expected in ('ĐV kiêm nhiệm X', 'ĐV kiêm nhiệm Y', 'Chuyên viên đào tạo', 'Chuyên viên khảo thí',
                         'Phó phòng KN', 'Trưởng ban KN'):
            self.assertIn(expected, text)
        self.assertNotIn('ĐV chính TCN', text)
        self._assert_main_block_unchanged(self._groups())

    @freeze_time(NOW)
    def test_pending_and_ended_posts_are_not_shown(self):
        self._post(self.x, date_from=sd(2026, 12, 20))                # chờ hiệu lực
        self._post(self.y, date_from=sd(2026, 1, 1), date_to=sd(2026, 11, 30), decision_no='QĐ-PC-2')  # đã kết thúc
        block = self._as_dict(self._groups()[BLOCK])
        self.assertEqual(block['Đơn vị công tác'], 'ĐV chính TCN')     # không có kiêm nhiệm hiệu lực -> như cũ
        self.assertEqual(len(block), 3)

    @freeze_time(NOW)
    def test_running_post_shown_alongside_pending_one_only_running(self):
        self._post(self.x, job_id=self.job_x.id)
        self._post(self.y, date_from=sd(2026, 12, 25), decision_no='QĐ-PC-2')
        rows = self._groups()[BLOCK]
        text = ' '.join(row['value'] for row in rows)
        self.assertIn('ĐV kiêm nhiệm X', text)
        self.assertNotIn('ĐV kiêm nhiệm Y', text)
        self.assertEqual(len(rows), 3)

    def test_display_follows_dates_not_stale_stored_state(self):
        with freeze_time(NOW):
            post = self._post(self.x, date_to=sd(2026, 12, 12))
            self.assertEqual(post.state, 'running')
        with freeze_time(st('2026-12-14 03:00:00')):                         # cron chưa kịp đồng bộ trạng thái
            self.assertEqual(post.state, 'running')
            block = self._as_dict(self._groups()[BLOCK])
            self.assertEqual(block['Đơn vị công tác'], 'ĐV chính TCN')

    @freeze_time(NOW)
    def test_other_employees_posts_are_never_shown(self):
        self._post(self.x, emp=self.other, job_id=self.job_x.id)
        block = self._as_dict(self._groups()[BLOCK])
        self.assertEqual(block['Đơn vị công tác'], 'ĐV chính TCN')

    @freeze_time(NOW)
    def test_lecturer_mode_is_unchanged(self):
        self._post(self.x, job_id=self.job_x.id)
        groups = self._groups('lecturer')
        self.assertNotIn(BLOCK, groups)
        self.assertIn('Chuyên môn giảng dạy', groups)
        self._assert_main_block_unchanged(groups)

    # --- tên hiển thị của kiêm nhiệm ---
    @freeze_time(NOW)
    def test_display_name_is_employee_and_unit(self):
        post = self._post(self.x)
        self.assertEqual(post.display_name, 'Nhân sự TCN – ĐV kiêm nhiệm X')
        self.assertNotIn('edu.hr.concurrent.post', post.display_name)
        self.assertEqual(post.with_user(self.manager).display_name, 'Nhân sự TCN – ĐV kiêm nhiệm X')

    @freeze_time(NOW)
    def test_display_name_updates_and_survives_list_read(self):
        post = self._post(self.x)
        post.with_user(self.manager).write({'department_id': self.y.id})
        self.assertEqual(post.display_name, 'Nhân sự TCN – ĐV kiêm nhiệm Y')
        rows = self.Post.with_user(self.manager).search_read([('id', '=', post.id)], ['display_name'])
        self.assertEqual(rows[0]['display_name'], 'Nhân sự TCN – ĐV kiêm nhiệm Y')
        # đổi tên nhân sự cũng cập nhật tên hiển thị
        self.emp.sudo().write({'name': 'Nhân sự TCN Mới'})
        self.assertEqual(post.display_name, 'Nhân sự TCN Mới – ĐV kiêm nhiệm Y')

    def test_display_name_of_empty_record_does_not_crash(self):
        self.assertEqual(self.Post.new({}).display_name, '')
