from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from .record_common import RecordCase


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestRecordFlow(RecordCase):
    """Luồng Nháp → Chờ duyệt → Trả lại / Đã duyệt → Mở lại và các bất biến của mô hình."""

    def _audit(self, record, label):
        return self.env['edu.hr.audit.log'].search([
            ('source', '=', 'research'), ('field_label', 'ilike', label), ('employee_id', '=', record.declarant_id.id)])

    # ---------------------------------------------------------------- luồng chính
    def test_full_flow_draft_submit_approve(self):
        record = self.make_record(parts=[(self.emp_a, 'main'), (self.emp_a2, 'member')])
        self.assertEqual(record.state, 'draft')
        record.action_submit()
        self.assertEqual(record.state, 'submitted')
        record.action_approve()
        self.assertEqual(record.state, 'approved')
        self.assertEqual(record.approved_by, self.admin)
        self.assertTrue(record.approved_at)
        self.assertTrue(self._audit(record, 'gửi duyệt'))
        self.assertTrue(self._audit(record, 'NCKH: duyệt'))

    def test_return_needs_reason_then_edit_and_resubmit(self):
        record = self.make_record()
        record.action_submit()
        with self.assertRaises(ValidationError):
            record._do_return('   ')
        record._do_return('Thiếu thông tin xuất bản')
        self.assertEqual(record.state, 'returned')
        self.assertEqual(record.return_reason, 'Thiếu thông tin xuất bản')
        record.write({'publication_info': 'Tạp chí X, 2026'})
        record.action_submit()
        self.assertEqual(record.state, 'submitted')
        self.assertFalse(record.return_reason)

    def test_return_only_from_submitted_and_approve_only_from_submitted(self):
        record = self.make_record()
        with self.assertRaises(UserError):
            record.action_approve()
        with self.assertRaises(UserError):
            record._do_return('Lý do')
        record.action_submit()
        with self.assertRaises(UserError):
            record.action_submit()

    def test_approved_record_is_locked_until_admin_reopens_with_reason(self):
        record = self.make_record()
        record.action_submit()
        record.action_approve()
        with self.assertRaises(UserError):
            record.write({'name': 'Đổi tên'})
        with self.assertRaises(UserError):
            record.unlink()
        with self.assertRaises(UserError):
            record.participant_ids.unlink()
        with self.assertRaises(UserError):
            record.participant_ids.write({'adjusted_hours': 5, 'adjust_reason': 'Sửa sau duyệt'})
        with self.assertRaises(ValidationError):
            record._do_reopen('')
        record._do_reopen('Cập nhật số liệu theo đề nghị')
        self.assertEqual(record.state, 'draft')
        self.assertFalse(record.approved_by)
        self.assertTrue(self._audit(record, 'mở lại'))
        record.write({'name': 'Đổi tên sau khi mở lại'})

    def test_reopen_is_admin_only_even_inside_the_service_gate(self):
        from odoo.addons.edu_hr_research.models.research_gate import research_operation
        record = self.make_record()
        record.action_submit()
        record.action_approve()
        with research_operation(self.env):
            with self.assertRaises(AccessError):
                record.with_user(self.manager)._do_reopen('Không phải Admin')

    def test_state_cannot_be_written_directly(self):
        record = self.make_record()
        for vals in ({'state': 'approved'}, {'approved_by': self.admin.id}, {'return_reason': 'x'},
                     {'approved_at': '2026-12-10 00:00:00'}):
            with self.assertRaises(AccessError), self.env.cr.savepoint():
                record.write(vals)
        draft = self.Record.with_user(self.admin).with_context(default_state='approved').create({
            'year_id': self.year.id, 'activity_id': self.act_main.id, 'name': 'Ép trạng thái',
            'declarant_id': self.emp_a.id})
        self.assertEqual(draft.state, 'draft')
        forced = self.Record.with_user(self.admin).create({
            'year_id': self.year.id, 'activity_id': self.act_main.id, 'name': 'Ép trạng thái 2',
            'declarant_id': self.emp_a.id, 'state': 'approved', 'approved_by': self.admin.id})
        self.assertEqual((forced.state, forced.approved_by.id), ('draft', False))

    def test_content_only_editable_when_draft_or_returned(self):
        record = self.make_record()
        record.action_submit()
        with self.assertRaises(UserError):
            record.write({'name': 'Sửa khi chờ duyệt'})
        with self.assertRaises(UserError):
            record.participant_ids.write({'role': 'member'})

    # ---------------------------------------------------------------- điều kiện gửi duyệt, duyệt
    def test_submit_needs_participants_and_a_main_role_for_main_shared(self):
        record = self.make_record(parts=[])
        with self.assertRaises(UserError) as ctx:
            record.action_submit()
        self.assertIn('Chưa khai người tham gia', str(ctx.exception))
        record = self.make_record(parts=[(self.emp_a, 'member')])
        with self.assertRaises(UserError) as ctx:
            record.action_submit()
        self.assertIn('vai chính', str(ctx.exception))

    def test_approve_needs_hours_for_manual_and_unconfigured_activities(self):
        record = self.make_record(self.act_manual, parts=[(self.emp_a, 'member')])
        record.action_submit()
        with self.assertRaises(UserError) as ctx:
            record.action_approve()
        self.assertIn('Thiếu cấu hình', str(ctx.exception))
        record.participant_ids.write({'adjusted_hours': 80, 'adjust_reason': 'BGH duyệt 80 giờ'})
        record.action_approve()
        self.assertEqual(record.participant_ids.counted_hours, 80)

    def test_activity_must_be_valid_for_the_year_and_active(self):
        future = self._activity('Chỉ từ năm sau', 100, 'each_full')
        future.year_from_id = self.Year.create({
            'name': '2027-2028', 'date_start': self.year.date_end.replace(year=2027, month=8, day=22),
            'date_end': self.year.date_end.replace(year=2028, month=7, day=15)})
        with self.assertRaises(ValidationError):
            self.make_record(future)
        ended = self._activity('Đã hết hiệu lực', 100, 'each_full')
        ended.year_to_id = self.old_year
        with self.assertRaises(ValidationError):
            self.make_record(ended)
        self.make_record(ended, year=self.old_year)
        record = self.make_record(self.act_equal)
        self.act_equal.active = False
        with self.assertRaises(UserError) as ctx:
            record.action_submit()
        self.assertIn('ngừng dùng', str(ctx.exception))

    def test_declarant_and_participants_must_be_active(self):
        gone = self.env['hr.employee'].create({'name': 'Đã nghỉ', 'staff_code': 'F-GONE', 'is_staff': True})
        gone.active = False
        with self.assertRaises(ValidationError):
            self.make_record(declarant=gone, parts=[])
        with self.assertRaises(ValidationError):
            self.make_record(parts=[(self.emp_a, 'main'), (gone, 'member')])

    def test_departure_after_creation_keeps_the_record(self):
        record = self.make_record(parts=[(self.emp_a, 'main'), (self.ext, 'member')])
        record.action_submit()
        self.ext.with_user(self.admin).write({
            'work_status': 'resigned', 'work_status_date': self.today, 'work_status_reason': 'Nghỉ việc'})
        self.assertFalse(self.ext.active)
        record.action_approve()                          # bản ghi cũ vẫn duyệt được
        self.assertEqual(record.state, 'approved')
        self.assertEqual(len(record.participant_ids), 2)

    def test_duplicate_warning_is_soft(self):
        first = self.make_record(name='Duplicate Paper')
        second = self.make_record(name='  duplicate PAPER ', declarant=self.emp_a2, parts=[(self.emp_a2, 'main')])
        self.assertTrue(second.duplicate_warning)
        self.assertTrue(first.duplicate_warning)
        second.action_submit()                           # chỉ cảnh báo, không chặn
        other = self.make_record(self.act_equal, name='Duplicate Paper', parts=[(self.emp_a, 'member')])
        self.assertFalse(other.duplicate_warning)

    # ---------------------------------------------------------------- năm học khóa
    def test_locked_year_blocks_every_change(self):
        record = self.make_record()
        submitted = self.make_record(name='Chờ duyệt khi khóa')
        submitted.action_submit()
        approved = self.make_record(name='Đã duyệt khi khóa')
        approved.action_submit()
        approved.action_approve()
        self.year.with_user(self.admin).action_lock()
        with self.assertRaises(UserError):
            self.make_record(name='Thêm khi khóa')
        with self.assertRaises(UserError):
            record.write({'name': 'Sửa khi khóa'})
        with self.assertRaises(UserError):
            record.action_submit()
        with self.assertRaises(UserError):
            submitted.action_approve()
        with self.assertRaises(UserError):
            submitted._do_return('Trả lại khi khóa')
        with self.assertRaises(UserError):
            approved._do_reopen('Mở lại khi khóa')
        with self.assertRaises(UserError):
            record.unlink()
        with self.assertRaises(UserError):
            record.participant_ids.write({'role': 'member'})
        with self.assertRaises(UserError):
            record.write({'year_id': self.old_year.id, 'name': 'Chuyển năm'})
        self.year.with_user(self.admin)._do_unlock('Mở khóa để sửa sau khi kiểm thử')
        record.write({'name': 'Sửa sau khi mở khóa'})
        approved._do_reopen('Mở lại sau khi mở khóa')

    def test_cannot_move_record_into_a_locked_year(self):
        record = self.make_record()
        self.old_year.with_user(self.admin).action_lock()
        with self.assertRaises(UserError):
            record.write({'year_id': self.old_year.id})

    # ---------------------------------------------------------------- quyền ghi trực tiếp
    def test_only_hr_admin_may_write_through_the_orm(self):
        record = self.make_record()
        manager_records = self.Record.with_user(self.manager)
        self.assertTrue(manager_records.search([('id', '=', record.id)]))       # nhóm Phụ trách vẫn đọc được
        for func in (
            lambda: manager_records.create({
                'year_id': self.year.id, 'activity_id': self.act_main.id, 'name': 'X', 'declarant_id': self.emp_a.id}),
            lambda: record.with_user(self.manager).write({'name': 'Đổi tên'}),
            lambda: record.with_user(self.manager).unlink(),
            lambda: record.with_user(self.manager).action_submit(),
            lambda: record.with_user(self.manager).participant_ids.write({'role': 'member'}),
            lambda: self.Part.with_user(self.manager).create({
                'record_id': record.id, 'employee_id': self.emp_b.id, 'role': 'member'}),
        ):
            with self.assertRaises(AccessError), self.env.cr.savepoint():
                func()

    def test_plain_users_have_no_direct_access(self):
        record = self.make_record()
        for user in (self.u_a, self.head_a):
            with self.assertRaises(AccessError):
                self.Record.with_user(user).search([])
            with self.assertRaises(AccessError):
                record.with_user(user).read(['name'])
            with self.assertRaises(AccessError):
                self.Record.with_user(user)._read_group([], ['year_id'], ['__count'])
            with self.assertRaises(AccessError):
                self.Part.with_user(user).search([])
            with self.assertRaises(UserError):                         # AccessError cũng là UserError
                record.with_user(user).export_data(['name'])

    def test_reason_wizard_for_admin(self):
        record = self.make_record()
        record.action_submit()
        wizard = self.env['edu.hr.research.reason.wizard'].with_user(self.admin).create({
            'record_id': record.id, 'kind': 'return', 'reason': 'Bổ sung thông tin'})
        wizard.action_confirm()
        self.assertEqual((record.state, record.return_reason), ('returned', 'Bổ sung thông tin'))
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.env['edu.hr.research.reason.wizard'].with_user(self.admin).create({
                'record_id': record.id, 'kind': 'reopen', 'reason': ' '}).action_confirm()
        wizard = self.env['edu.hr.research.reason.wizard'].with_user(self.manager)
        with self.assertRaises(AccessError):
            wizard.create({'record_id': record.id, 'kind': 'return', 'reason': 'Không phải Admin'}).action_confirm()
