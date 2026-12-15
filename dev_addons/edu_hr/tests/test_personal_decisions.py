"""Đợt U (U2): khóa `decisions` của `get_personal_page` – bảng quá trình thống nhất của CHÍNH chủ hồ sơ.

Chỉ thêm khóa, không thêm dữ liệu mới và không đổi quyền: chủ hồ sơ thấy 5 loại (Bổ nhiệm, Khen thưởng, Kỷ luật,
Điều chuyển, Kiêm nhiệm), KHÔNG thấy Nghỉ việc; điều chuyển Nháp/Đã hủy không bao giờ hiện; mới nhất lên trên;
tệp tải qua route F2 vẫn do máy chủ kiểm quyền.
"""
import json
from datetime import timedelta
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .attachment_common import ACCESS, AttachmentCase, make_file

ROW_KEYS = {'kind', 'kind_label', 'date', 'date_to', 'content', 'decision_no', 'state', 'state_label', 'files'}
STATE_KEYS = {'ok', 'wait', 'stop', 'gone'}


@tagged('post_install', '-at_install', 'edu_hr')
class TestPersonalDecisions(AttachmentCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.owner = cls._make_user('u_owner', [env.ref('base.group_user').id, env.ref('edu_hr.group_edu_hr_lecturer').id])
        cls.stranger = cls._make_user('u_stranger', [
            env.ref('base.group_user').id, env.ref('edu_hr.group_edu_hr_lecturer').id])
        cls.me = env['hr.employee'].create({
            'name': 'Chủ hồ sơ U', 'staff_code': 'U-OWN', 'is_lecturer': True, 'department_id': cls.subject_a.id,
            'user_id': cls.owner.id, 'work_email': cls.owner.login})
        cls.other = env['hr.employee'].create({
            'name': 'Người khác U', 'staff_code': 'U-OTH', 'is_lecturer': True, 'department_id': cls.subject_a.id})
        cls.position = env['edu.hr.position'].create({'name': 'Trưởng bộ môn U'})

    # ------------------------------------------------------------------
    def decisions(self, user=None):
        page = self.env['edu.hr.personal.view'].with_user(user or self.owner).get_personal_page()
        self.assertIn('decisions', page)
        return page['decisions']

    def kinds(self, rows):
        return [row['kind'] for row in rows]

    def add_all(self):
        """Mỗi loại một bản ghi, ngày khác nhau để kiểm thứ tự."""
        env, today = self.env, self.today
        rewards = env['edu.hr.reward'].create({
            'employee_id': self.me.id, 'date': today - timedelta(days=10), 'reward_type': 'Giấy khen U',
            'reason': 'Hoàn thành tốt', 'decision_no': 'KT-U'})
        discipline = env['edu.hr.discipline'].create({
            'employee_id': self.me.id, 'date': today - timedelta(days=20), 'discipline_type': 'Khiển trách U',
            'decision_no': 'KL-U'})
        appointment = env['edu.hr.appointment'].create({
            'employee_id': self.me.id, 'date_from': today - timedelta(days=400), 'decision_no': 'BN-U',
            'department_id': self.subject_a.id, 'position_id': self.position.id})
        transfer = env['edu.hr.transfer'].create({
            'employee_id': self.me.id, 'effective_date': today + timedelta(days=30), 'decision_no': 'DC-U',
            'department_to': self.subject_a2.id})
        transfer.action_confirm()
        post = env['edu.hr.concurrent.post'].create({
            'employee_id': self.me.id, 'department_id': self.center.id, 'position_id': self.position.id,
            'date_from': today - timedelta(days=5), 'decision_no': 'KN-U'})
        return rewards, discipline, appointment, transfer, post

    # ---------------------------------------------------------------- hình dạng
    def test_payload_rows_have_exactly_the_whitelisted_keys(self):
        self.add_all()
        rows = self.decisions()
        self.assertEqual(len(rows), 5)
        for row in rows:
            with self.subTest(kind=row['kind']):
                self.assertEqual(set(row), ROW_KEYS)
                self.assertIn(row['state'], STATE_KEYS)
                self.assertRegex(row['date'], r'^\d{4}-\d{2}-\d{2}$')
                self.assertRegex(row['date_to'], r'^(\d{4}-\d{2}-\d{2})?$')

    def test_date_to_is_only_filled_for_kinds_that_have_an_end(self):
        env, today = self.env, self.today
        env['edu.hr.appointment'].create({
            'employee_id': self.me.id, 'date_from': today - timedelta(days=400), 'date_to': today - timedelta(days=100),
            'decision_no': 'BN-HET', 'department_id': self.subject_a.id, 'position_id': self.position.id})
        env['edu.hr.concurrent.post'].create({
            'employee_id': self.me.id, 'department_id': self.center.id, 'position_id': self.position.id,
            'date_from': today - timedelta(days=50), 'date_to': today + timedelta(days=50), 'decision_no': 'KN-HET'})
        env['edu.hr.reward'].create({
            'employee_id': self.me.id, 'date': today - timedelta(days=2), 'reward_type': 'K', 'decision_no': 'KT-1'})
        by_no = {row['decision_no']: row for row in self.decisions()}
        self.assertEqual(by_no['BN-HET']['date_to'], str(today - timedelta(days=100)))
        self.assertEqual(by_no['KN-HET']['date_to'], str(today + timedelta(days=50)))
        self.assertEqual(by_no['KT-1']['date_to'], '')

    def test_empty_profile_gets_an_empty_list_not_an_error(self):
        self.assertEqual(self.decisions(), [])

    def test_existing_keys_of_the_page_are_unchanged(self):
        page = self.env['edu.hr.personal.view'].with_user(self.owner).get_personal_page()
        for key in ('mode', 'modes', 'dual', 'employee', 'groups', 'payslip', 'processes', 'decision_files',
                    'work_timeline'):
            self.assertIn(key, page)
        self.assertEqual([item['title'] for item in page['processes']], [
            'Diễn biến lương', 'Lịch sử bản thân', 'Đào tạo', 'Bồi dưỡng', 'Bổ nhiệm', 'Khen thưởng', 'Kỷ luật', 'Xếp bậc'])

    # ---------------------------------------------------------------- thứ tự
    def test_newest_first_by_date(self):
        self.add_all()
        rows = self.decisions()
        dates = [row['date'] for row in rows]
        self.assertEqual(dates, sorted(dates, reverse=True))
        self.assertEqual(self.kinds(rows), ['transfer', 'concurrent', 'reward', 'discipline', 'appointment'])

    def test_same_date_orders_by_newest_record_first(self):
        env, day = self.env, self.today - timedelta(days=3)
        first = env['edu.hr.reward'].create({'employee_id': self.me.id, 'date': day, 'reward_type': 'Trước',
                                             'decision_no': 'S-1'})
        second = env['edu.hr.reward'].create({'employee_id': self.me.id, 'date': day, 'reward_type': 'Sau',
                                              'decision_no': 'S-2'})
        self.assertGreater(second.id, first.id)
        self.assertEqual([row['decision_no'] for row in self.decisions()], ['S-2', 'S-1'])

    # ---------------------------------------------------------------- quyền xem từng loại
    def test_owner_does_not_see_departure_rows(self):
        self.add_all()
        admin = self.env.ref('base.user_admin')
        departure, _file = make_file(self.env, 'edu.hr.departure', self.me, 'U-DEP', owner=admin)
        self.assertTrue(departure.exists())
        rows = self.decisions()
        self.assertNotIn('departure', self.kinds(rows))
        text = json.dumps(rows, ensure_ascii=False)
        for word in ('Nghỉ việc', 'Thử tệp F2', 'U-DEP', 'departure'):
            self.assertNotIn(word, text)

    def test_draft_and_cancelled_transfers_never_appear(self):
        env, today = self.env, self.today
        draft = env['edu.hr.transfer'].create({
            'employee_id': self.me.id, 'effective_date': today + timedelta(days=20), 'decision_no': 'DC-NHAP',
            'department_to': self.subject_a2.id})
        cancelled = env['edu.hr.transfer'].create({
            'employee_id': self.me.id, 'effective_date': today + timedelta(days=21), 'decision_no': 'DC-HUY',
            'department_to': self.subject_a2.id})
        cancelled.action_cancel()
        self.assertEqual((draft.state, cancelled.state), ('draft', 'cancelled'))
        self.assertEqual(self.decisions(), [])
        confirmed = env['edu.hr.transfer'].create({
            'employee_id': self.me.id, 'effective_date': today + timedelta(days=22), 'decision_no': 'DC-XN',
            'department_to': self.subject_a2.id})
        confirmed.action_confirm()
        self.assertEqual([row['decision_no'] for row in self.decisions()], ['DC-XN'])

    def test_each_owner_sees_only_their_own_records(self):
        self.add_all()
        self.env['edu.hr.reward'].create({
            'employee_id': self.other.id, 'date': self.today - timedelta(days=1), 'reward_type': 'Của người khác',
            'decision_no': 'KT-NK'})
        self.assertNotIn('KT-NK', json.dumps(self.decisions(), ensure_ascii=False))

    def test_user_without_employee_is_denied_like_before(self):
        no_profile = self._make_user('u_no_profile', [self.env.ref('base.group_user').id])
        self.deny(self.env['edu.hr.personal.view'].with_user(no_profile).get_personal_page,
                  exc=(AccessError, UserError))

    def test_client_cannot_choose_another_employee(self):
        view = self.env['edu.hr.personal.view'].with_user(self.owner)
        with self.assertRaises(TypeError):
            view.get_personal_page(None, self.other.id)          # không nhận employee_id từ máy khách
        self.add_all()
        self.assertNotIn('Người khác U', json.dumps(self.decisions(), ensure_ascii=False))

    # ---------------------------------------------------------------- nhãn trạng thái
    def test_state_colours_and_labels(self):
        env, today = self.env, self.today
        reward, discipline, appointment, transfer, post = self.add_all()
        rows = {row['kind']: row for row in self.decisions()}
        self.assertEqual((rows['reward']['state'], rows['reward']['state_label']), ('ok', 'Đã ghi nhận'))
        self.assertEqual((rows['discipline']['state'], rows['discipline']['state_label']), ('stop', 'Kỷ luật'))
        self.assertEqual((rows['appointment']['state'], rows['appointment']['state_label']), ('ok', 'Hiệu lực'))
        self.assertEqual((rows['transfer']['state'], rows['transfer']['state_label']), ('wait', 'Chờ hiệu lực'))
        self.assertEqual((rows['concurrent']['state'], rows['concurrent']['state_label']),
                         ('ok', 'Đang kiêm nhiệm'))
        appointment.date_to = today - timedelta(days=1)
        post.sudo().write({'date_to': today - timedelta(days=1)})
        rows = {row['kind']: row for row in self.decisions()}
        self.assertEqual((rows['appointment']['state'], rows['appointment']['state_label']), ('gone', 'Đã kết thúc'))
        self.assertEqual((rows['concurrent']['state'], rows['concurrent']['state_label']), ('gone', 'Đã kết thúc'))
        env['edu.hr.appointment'].create({
            'employee_id': self.me.id, 'date_from': today + timedelta(days=7), 'decision_no': 'BN-SAU',
            'department_id': self.subject_a.id, 'position_id': self.position.id})
        later = {row['decision_no']: row for row in self.decisions()}
        self.assertEqual((later['BN-SAU']['state'], later['BN-SAU']['state_label']), ('wait', 'Chờ hiệu lực'))

    def test_applied_and_superseded_transfers_have_their_own_labels(self):
        env, today = self.env, self.today
        old = env['edu.hr.transfer'].create({
            'employee_id': self.me.id, 'effective_date': today - timedelta(days=9), 'decision_no': 'DC-CU',
            'department_to': self.subject_a2.id})
        old.action_confirm()
        old.action_apply()
        rows = {row['decision_no']: row for row in self.decisions()}
        self.assertEqual((rows['DC-CU']['state'], rows['DC-CU']['state_label']), ('ok', 'Đã áp dụng'))
        old.sudo()._write({'state': 'superseded'})
        self.env.invalidate_all()
        rows = {row['decision_no']: row for row in self.decisions()}
        self.assertEqual((rows['DC-CU']['state'], rows['DC-CU']['state_label']), ('gone', 'Đã thay thế'))

    # ---------------------------------------------------------------- tệp (route F2 vẫn kiểm quyền)
    def test_rows_carry_the_same_files_as_decision_files_and_f2_still_checks_rights(self):
        env = self.env
        record, attachment = make_file(env, 'edu.hr.reward', self.me, 'U-FILE', name='quyet-dinh-u.pdf')
        rows = self.decisions()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['files'], [{'id': attachment.id, 'name': 'quyet-dinh-u.pdf'}])
        page = env['edu.hr.personal.view'].with_user(self.owner).get_personal_page()
        self.assertEqual([item['id'] for item in page['decision_files']], [attachment.id])
        access = env[ACCESS]
        self.assertEqual(access.with_user(self.owner).authorize_download(attachment.id)[0].id, attachment.id)
        self.deny(access.with_user(self.stranger).authorize_download, attachment.id)
        self.deny(access.with_user(self.head_b).authorize_download, attachment.id)

    def test_row_without_file_has_an_empty_list(self):
        self.env['edu.hr.reward'].create({
            'employee_id': self.me.id, 'date': self.today - timedelta(days=2), 'reward_type': 'Không tệp',
            'decision_no': 'KT-0'})
        self.assertEqual(self.decisions()[0]['files'], [])

    def test_number_of_queries_does_not_explode_with_the_number_of_rows(self):
        self.add_all()
        view = self.env['edu.hr.personal.view'].with_user(self.owner)
        view.get_personal_page()                                  # làm nóng bộ nhớ đệm
        with self.count_queries() as few:
            view.get_personal_page()
        for index in range(20):
            self.env['edu.hr.reward'].create({
                'employee_id': self.me.id, 'date': self.today - timedelta(days=40 + index),
                'reward_type': 'Nhiều %d' % index, 'decision_no': 'N-%d' % index})
        view.get_personal_page()
        with self.count_queries() as many:
            view.get_personal_page()
        # Mỗi dòng thêm tối đa vài truy vấn (tệp đính kèm): chặn kiểu N+1 lồng nhau.
        self.assertLessEqual(many.count, few.count + 20 * 4, 'số truy vấn tăng quá mức theo số dòng')

    def count_queries(self):
        test = self

        class Counter:
            count = 0

            def __enter__(inner):
                cursor_class = type(test.env.cr)
                inner.original = cursor_class.execute

                def counting(cursor, *args, **kwargs):
                    inner.count += 1
                    return inner.original(cursor, *args, **kwargs)

                inner.patch = patch.object(cursor_class, 'execute', counting)
                inner.patch.start()
                return inner

            def __exit__(inner, *exc):
                inner.patch.stop()
                return False

        return Counter()
