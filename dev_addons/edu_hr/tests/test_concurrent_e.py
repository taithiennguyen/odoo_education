from datetime import date

from freezegun import freeze_time
from psycopg2 import IntegrityError  # noqa: F401  (giữ cho nhất quán với các test khác)

from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import EduHrCase, system_operation, sd, st

NOW = st('2026-12-10 03:00:00')        # 10:00 ngày 10/12/2026 giờ Bangkok
D10 = sd(2026, 12, 10)
STAFF = 'edu_hr.group_edu_hr_staff'


@tagged('post_install', '-at_install', 'edu_hr')
class TestConcurrentDotE(EduHrCase):
    """Đợt E: trạng thái kiêm nhiệm lưu thật, Q2 hai chiều (bật/thu hồi vai trò chuyên viên), tài khoản được bảo vệ."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.main = env['hr.department'].create({'name': 'ĐV chính KN', 'unit_code': 'CE_MAIN'})
        cls.x = env['hr.department'].create({'name': 'ĐV kiêm nhiệm X', 'unit_code': 'CE_X'})
        cls.y = env['hr.department'].create({'name': 'ĐV kiêm nhiệm Y', 'unit_code': 'CE_Y'})
        cls.pos = env['edu.hr.position'].create({'name': 'Phụ trách KN'})
        cls.lecturer_group = env.ref('edu_hr.group_edu_hr_lecturer')
        cls.staff_group = env.ref(STAFF)
        cls.acct = cls._make_user('ce_lecturer', [cls.lecturer_group.id])
        cls.emp = cls._employee('CE-1', cls.acct)
        cls.Post = env['edu.hr.concurrent.post']

    @classmethod
    def _employee(cls, code, user=None, **extra):
        vals = {'name': 'Nhân sự %s' % code, 'staff_code': code, 'is_lecturer': True,
                'department_id': cls.main.id}
        vals.update(extra)
        emp = cls.env['hr.employee'].create(vals)
        if user:
            emp.write({'user_id': user.id})
        return emp

    def _post(self, emp=None, dept=None, **extra):
        vals = {'employee_id': (emp or self.emp).id, 'department_id': (dept or self.x).id,
                'date_from': D10, 'position_id': self.pos.id, 'decision_no': 'QĐ-KN-1'}
        vals.update(extra)
        return self.Post.with_user(self.manager).create(vals)

    def _audit(self, emp, field=None):
        domain = [('employee_id', '=', emp.id), ('source', '=', 'concurrent')]
        if field:
            domain.append(('field_name', '=', field))
        return self.env['edu.hr.audit.log'].search(domain)

    def _direct_groups(self, user):
        return set(user.sudo().group_ids.ids)

    # ---------------- trạng thái lưu thật ----------------
    @freeze_time(NOW)
    def test_state_is_stored_and_follows_dates(self):
        self.assertTrue(self.Post._fields['state'].store)
        self.assertEqual([s for s, _l in self.Post._fields['state'].selection], ['pending', 'running', 'ended'])
        pending = self._post(date_from=sd(2026, 12, 11))
        running = self._post(dept=self.y)
        ended = self._post(dept=self.main.copy({'name': 'ĐV khác', 'unit_code': 'CE_Z'}),
                           date_from=sd(2026, 1, 1), date_to=sd(2026, 12, 9))
        self.assertEqual((pending.state, running.state, ended.state), ('pending', 'running', 'ended'))

    def test_cron_moves_pending_to_running_and_running_to_ended_by_bangkok_date(self):
        with freeze_time(st('2026-12-10 03:00:00')):
            post = self._post(date_from=sd(2026, 12, 11), date_to=sd(2026, 12, 12))
            self.assertEqual(post.state, 'pending')
            self.assertEqual(self.Post._cron_sync_states(), 0)
        with freeze_time(st('2026-12-10 17:00:00')):                         # 00:00 ngày 11 giờ Bangkok
            self.assertEqual(self.Post._cron_sync_states(), 1)
            self.assertEqual(post.state, 'running')
            self.assertEqual(self.Post._cron_sync_states(), 0)           # chạy lặp không đổi
        with freeze_time(st('2026-12-12 16:59:59')):
            self.assertEqual(self.Post._cron_sync_states(), 0)
            self.assertEqual(post.state, 'running')                       # ngày kết thúc còn hiệu lực
        with freeze_time(st('2026-12-12 17:00:00')):
            self.assertEqual(self.Post._cron_sync_states(), 1)
            self.assertEqual(post.state, 'ended')

    # ---------------- Q2: chiều bật ----------------
    @freeze_time(NOW)
    def test_activation_turns_on_staff_flag_and_adds_only_staff_group(self):
        before = self._direct_groups(self.acct)
        post = self._post()
        self.assertEqual(post.state, 'running')
        self.assertTrue(self.emp.sudo().is_staff)
        self.assertTrue(post.staff_role_granted)
        self.assertTrue(post.staff_group_granted)
        self.assertEqual(self._direct_groups(self.acct), before | {self.staff_group.id})   # đúng một nhóm
        self.assertTrue(self.acct.sudo().has_group(STAFF))
        self.assertFalse(self.acct.sudo().has_group('edu_hr.group_edu_hr_manager'))
        self.assertTrue(self.emp.sudo().is_lecturer)                       # loại nhân sự giảng viên giữ nguyên
        self.assertTrue(self._audit(self.emp, 'is_staff'))
        self.assertTrue(self._audit(self.emp, 'user.group_ids'))

    @freeze_time(NOW)
    def test_pending_post_changes_nothing_until_start(self):
        post = self._post(date_from=sd(2026, 12, 11))
        self.assertFalse(self.emp.sudo().is_staff)
        self.assertFalse(post.staff_role_granted or post.staff_group_granted)
        self.assertFalse(self.acct.sudo().has_group(STAFF))
        with freeze_time(st('2026-12-10 17:00:00')):
            self.Post._cron_sync_states()
            self.assertTrue(self.emp.sudo().is_staff)
            self.assertTrue(self.acct.sudo().has_group(STAFF))
            self.assertTrue(post.staff_role_granted)

    @freeze_time(NOW)
    def test_employee_without_account_gets_flag_only(self):
        emp = self._employee('CE-NOACC')
        post = self._post(emp)
        self.assertTrue(emp.sudo().is_staff)
        self.assertTrue(post.staff_role_granted)
        self.assertFalse(post.staff_group_granted)

    @freeze_time(NOW)
    def test_existing_staff_role_is_not_claimed_by_the_post(self):
        acct = self._make_user('ce_both', [self.lecturer_group.id, self.staff_group.id])
        emp = self._employee('CE-BOTH', acct, is_staff=True)
        post = self._post(emp)
        self.assertFalse(post.staff_role_granted or post.staff_group_granted)
        self.assertFalse(self._audit(emp))
        post.action_close()
        with freeze_time(st('2026-12-11 03:00:00')):
            self.Post._cron_sync_states()
            self.assertEqual(post.state, 'ended')
            self.assertTrue(emp.sudo().is_staff)
            self.assertTrue(acct.sudo().has_group(STAFF))

    @freeze_time(NOW)
    def test_staff_group_already_present_but_flag_off_only_claims_flag(self):
        acct = self._make_user('ce_grp', [self.lecturer_group.id, self.staff_group.id])
        emp = self._employee('CE-GRP', acct)
        post = self._post(emp)
        self.assertTrue(post.staff_role_granted)
        self.assertFalse(post.staff_group_granted)
        post.action_close()
        with freeze_time(st('2026-12-11 03:00:00')):
            self.Post._cron_sync_states()
            self.assertFalse(emp.sudo().is_staff)
            self.assertTrue(acct.sudo().has_group(STAFF))                  # nhóm có sẵn không bị thu hồi

    # ---------------- Q2: chiều thu hồi ----------------
    @freeze_time(NOW)
    def test_end_revokes_only_what_the_post_granted(self):
        requires_google = self.acct.sudo()._edu_hr_requires_google()
        post = self._post(date_to=sd(2026, 12, 12))
        with freeze_time(st('2026-12-12 17:00:00')):                           # sang ngày 13 giờ Bangkok
            self.Post._cron_sync_states()
            self.assertEqual(post.state, 'ended')
            self.assertFalse(self.emp.sudo().is_staff)
            self.assertFalse(self.acct.sudo().has_group(STAFF))
            self.assertTrue(self.acct.sudo().has_group('edu_hr.group_edu_hr_lecturer'))
            self.assertTrue(self.emp.sudo().is_lecturer)
            self.assertEqual(self.acct.sudo()._edu_hr_requires_google(), requires_google)
            self.assertTrue(self.acct.sudo().active)
            self.assertTrue(self._audit(self.emp, 'is_staff').filtered(lambda r: r.new_value == 'Không'))
            self.assertTrue(self._audit(self.emp, 'user.group_ids'))
            self.Post._cron_sync_states()                                   # lặp: không đổi thêm
            self.assertFalse(self.emp.sudo().is_staff)

    @freeze_time(NOW)
    def test_overlapping_posts_revoke_only_when_last_one_ends(self):
        first = self._post(dept=self.x, date_to=sd(2026, 12, 11))
        second = self._post(dept=self.y)
        self.assertTrue(first.staff_role_granted)
        self.assertFalse(second.staff_role_granted)                         # đã là chuyên viên nhờ first
        with freeze_time(st('2026-12-12 03:00:00')):
            self.Post._cron_sync_states()
            self.assertEqual((first.state, second.state), ('ended', 'running'))
            self.assertTrue(self.emp.sudo().is_staff)                        # còn kiêm nhiệm khác đang chạy
            self.assertTrue(self.acct.sudo().has_group(STAFF))
            self.assertTrue(second.staff_role_granted and second.staff_group_granted)   # dấu cấp chuyển sang
            second.action_close()
            self.Post._cron_sync_states()
        with freeze_time(st('2026-12-13 03:00:00')):
            self.Post._cron_sync_states()
            self.assertEqual(second.state, 'ended')
            self.assertFalse(self.emp.sudo().is_staff)
            self.assertFalse(self.acct.sudo().has_group(STAFF))

    @freeze_time(NOW)
    def test_pending_post_does_not_keep_role_alive(self):
        first = self._post(dept=self.x, date_to=sd(2026, 12, 10))
        later = self._post(dept=self.y, date_from=sd(2026, 12, 20))
        with freeze_time(st('2026-12-11 03:00:00')):
            self.Post._cron_sync_states()
            self.assertEqual(first.state, 'ended')
            self.assertFalse(self.emp.sudo().is_staff)
            self.assertEqual(later.state, 'pending')
        with freeze_time(st('2026-12-20 03:00:00')):
            self.Post._cron_sync_states()
            self.assertEqual(later.state, 'running')
            self.assertTrue(self.emp.sudo().is_staff)                        # cấp lại khi bắt đầu
            self.assertTrue(later.staff_role_granted)

    @freeze_time(NOW)
    def test_legacy_post_without_markers_never_revokes(self):
        emp = self._employee('CE-LEG', is_staff=True)
        self.env.flush_all()
        self.env.cr.execute(
            "INSERT INTO edu_hr_concurrent_post (employee_id, department_id, date_from, state)"
            " VALUES (%s, %s, %s, 'running') RETURNING id", [emp.id, self.x.id, date(2024, 1, 1)])
        legacy = self.Post.browse(self.env.cr.fetchone()[0])
        self.env.invalidate_all()
        self.assertFalse(legacy.staff_role_granted or legacy.staff_group_granted)
        legacy.sudo()._edu_close(date_to=D10, by_scope=True)
        self.assertEqual(legacy.state, 'ended')
        self.assertTrue(emp.sudo().is_staff)

    @freeze_time(NOW)
    def test_legacy_running_post_neither_keeps_role_alive_nor_inherits_markers(self):
        emp = self._employee('CE-LEG2')
        self.env.flush_all()
        self.env.cr.execute(
            "INSERT INTO edu_hr_concurrent_post (employee_id, department_id, date_from, state, legacy_post)"
            " VALUES (%s, %s, %s, 'running', TRUE) RETURNING id", [emp.id, self.y.id, date(2024, 1, 1)])
        legacy = self.Post.browse(self.env.cr.fetchone()[0])
        self.env.invalidate_all()
        post = self._post(emp, date_to=sd(2026, 12, 10))
        self.assertTrue(post.staff_role_granted)
        self.assertFalse(post.legacy_post)
        with freeze_time(st('2026-12-11 03:00:00')):
            self.Post._cron_sync_states()
            self.assertEqual(post.state, 'ended')
            self.assertFalse(emp.sudo().is_staff)                      # thu hồi đúng phần kiêm nhiệm mới đã cấp
            self.assertFalse(legacy.staff_role_granted or legacy.staff_group_granted)
            self.assertEqual(legacy.state, 'running')                   # kiêm nhiệm cũ không bị đụng tới

    def test_user_cannot_set_legacy_flag(self):
        post = self._post(date_from=date(2030, 1, 1), legacy_post=True)
        self.assertIs(post.legacy_post, False)
        post.with_user(self.manager).write({'legacy_post': True})
        self.assertIs(post.legacy_post, False)

    @freeze_time(NOW)
    def test_does_not_leave_profile_without_any_type(self):
        post = self._post()
        self.emp.sudo().write({'is_lecturer': False})                        # còn mỗi cờ chuyên viên
        post.action_close()
        with freeze_time(st('2026-12-11 03:00:00')):
            self.Post._cron_sync_states()
            self.assertEqual(post.state, 'ended')
            self.assertTrue(self.emp.sudo().is_staff)                         # không tắt: sẽ hết mọi loại
            self.assertTrue(self._audit(self.emp).filtered(lambda r: 'không tắt' in (r.new_value or '').lower()))

    @freeze_time(NOW)
    def test_unlinking_running_post_releases_the_role(self):
        post = self._post()
        self.assertTrue(self.emp.sudo().is_staff)
        post.with_user(self.manager).unlink()
        self.assertFalse(self.emp.sudo().is_staff)
        self.assertFalse(self.acct.sudo().has_group(STAFF))

    # ---------------- tài khoản được bảo vệ ----------------
    def _protected_employee(self, user, code):
        emp = user.sudo().employee_ids[:1]
        if emp:
            emp.sudo().write({'staff_code': code, 'is_lecturer': True, 'is_staff': False})
            return emp.sudo()
        return self._employee(code, user)

    @freeze_time(NOW)
    def test_admin_account_groups_are_never_touched_but_flag_follows(self):
        admin = self.env.ref('base.user_admin')
        emp = self._protected_employee(admin, 'CE-ADM')
        before = self._direct_groups(admin)
        post = self._post(emp)
        self.assertTrue(emp.is_staff)
        self.assertTrue(post.staff_role_granted)
        self.assertFalse(post.staff_group_granted)
        self.assertEqual(self._direct_groups(admin), before)
        self.assertTrue(self._audit(emp).filtered(lambda r: 'bảo vệ' in (r.new_value or '')))
        post.action_close()
        with freeze_time(st('2026-12-11 03:00:00')):
            self.Post._cron_sync_states()
            self.assertFalse(emp.is_staff)
            self.assertEqual(self._direct_groups(admin), before)
            self.assertTrue(admin.active)

    @freeze_time(NOW)
    def test_hr_manager_account_groups_are_not_touched(self):
        emp = self._protected_employee(self.manager, 'CE-MGR')
        before = self._direct_groups(self.manager)
        post = self._post(emp)
        self.assertFalse(post.staff_group_granted)
        self.assertEqual(self._direct_groups(self.manager), before)
        self.assertFalse(self.manager.sudo().has_group(STAFF))

    # ---------------- ràng buộc ----------------
    def test_only_lecturers_can_hold_a_concurrent_post(self):
        staff_only = self._employee('CE-STAFF', is_lecturer=False, is_staff=True)
        with self.assertRaises(ValidationError):
            self._post(staff_only)

    @freeze_time(NOW)
    def test_legacy_post_of_staff_only_employee_is_still_readable_and_closable(self):
        staff_only = self._employee('CE-STAFF2', is_lecturer=False, is_staff=True)
        self.env.flush_all()
        self.env.cr.execute(
            "INSERT INTO edu_hr_concurrent_post (employee_id, department_id, date_from, state)"
            " VALUES (%s, %s, %s, 'running') RETURNING id", [staff_only.id, self.x.id, date(2024, 1, 1)])
        legacy = self.Post.browse(self.env.cr.fetchone()[0])
        self.env.invalidate_all()
        self.assertEqual(legacy.with_user(self.manager).state, 'running')
        self.assertEqual(legacy.with_user(self.manager).employee_id.sudo().staff_code, 'CE-STAFF2')
        legacy.sudo()._edu_close(date_to=D10)
        self.assertTrue(legacy.date_to)

    def test_position_and_decision_number_required_for_users(self):
        with self.assertRaises(ValidationError):
            self._post(position_id=False)
        with self.assertRaises(ValidationError):
            self._post(decision_no=' ')
        post = self._post()
        with self.assertRaises(ValidationError):
            post.with_user(self.manager).write({'decision_no': False})

    @freeze_time(NOW)
    def test_system_operations_are_not_blocked_by_missing_number_or_position(self):
        with system_operation(self.env):
            old = self.Post.sudo().create({
                'employee_id': self.emp.id, 'department_id': self.x.id, 'date_from': date(2025, 1, 1)})
        self.assertFalse(old.decision_no or old.position_id)
        old.sudo()._edu_close(date_to=D10, by_scope=True)
        self.assertEqual(old.state, 'ended')
        self.assertFalse(old.decision_no)

    def test_existing_overlap_rules_still_apply(self):
        self._post(date_from=date(2024, 1, 1), date_to=date(2024, 12, 31))
        with self.assertRaises(ValidationError):
            self._post(date_from=date(2024, 6, 1), date_to=date(2025, 6, 30))
        with self.assertRaises(ValidationError):
            self._post(dept=self.main, date_from=date(2024, 1, 1))

    def test_post_end_before_start_rejected(self):
        with self.assertRaises(ValidationError):
            self._post(date_from=D10, date_to=sd(2026, 12, 9))

    # ---------------- dấu cấp do máy khách không đặt được ----------------
    def test_client_cannot_set_grant_markers(self):
        with mute_logger('odoo.models'):
            post = self._post(date_from=date(2030, 1, 1))
            post.with_user(self.manager).write({'staff_role_granted': True})
        self.assertFalse(post.staff_role_granted)                              # trường chỉ đọc, máy chủ bỏ qua

    # ---------------- Trưởng/phó kết thúc kiêm nhiệm tại đơn vị ----------------
    @freeze_time(NOW)
    def test_scoped_removal_ends_post_now_and_applies_revocation(self):
        post = self._post(dept=self.x)
        self.assertTrue(self.emp.sudo().is_staff)
        post.sudo()._edu_close(date_to=D10, by_scope=True)
        self.assertEqual((post.state, post.date_to, post.ended_by_scope), ('ended', D10, True))
        self.assertFalse(self.emp.sudo().is_staff)
        self.assertFalse(self.acct.sudo().has_group(STAFF))
