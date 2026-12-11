"""Kỳ và phiếu KPI không phát sinh email thật, thông báo trong ứng dụng hay hoạt động (11/12/2026).

Chatter vẫn ghi: tin nhắn nhật ký còn nguyên và theo dõi giá trị trường vẫn tạo `mail.tracking.value`.

Vì sao trước đây `tracking=True` không tạo giá trị theo dõi trong test: xem docstring test cuối (dấu "bỏ theo dõi" còn
treo trong `cr.precommit.data` vì test không commit).
"""
from odoo.tests import tagged

from .sheet_common import SheetCase


@tagged('post_install', '-at_install', 'edu_hr_kpi')
class TestKpiNoMail(SheetCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Mail = cls.env['mail.mail']
        cls.Notification = cls.env['mail.notification']
        cls.Message = cls.env['mail.message']
        cls.Activity = cls.env['mail.activity']
        # Người có email thật dạng tên miền nhân sự: Admin, nhân sự A và Trưởng khoa A.
        for user in (cls.admin, cls.u_a, cls.head_a):
            user.partner_id.email = '%s@hcmute.edu.vn' % user.login.replace('@', '_')
        cls.partners = (cls.admin | cls.u_a | cls.head_a).partner_id

    def counts(self):
        return (self.Mail.sudo().search_count([]), self.Notification.sudo().search_count([]),
                self.Activity.sudo().search_count([]))

    def follow_everyone(self, record):
        record.sudo().message_subscribe(partner_ids=self.partners.ids)

    # ------------------------------------------------------------------
    def test_control_plain_thread_does_notify(self):
        """Đối chứng: cùng cách gọi trên một model `mail.thread` thường thì CÓ thông báo (test đủ nhạy)."""
        target = self.env['res.partner'].create({'name': 'Đối chứng chatter', 'email': 'doi.chung@hcmute.edu.vn'})
        target.message_subscribe(partner_ids=self.partners.ids)
        before = self.counts()
        target.with_user(self.admin).message_post(
            body='Đối chứng', partner_ids=self.partners.ids, subtype_xmlid='mail.mt_comment', message_type='comment')
        after = self.counts()
        self.assertGreater(after[1], before[1], 'đối chứng phải sinh mail.notification')

    def test_models_use_the_silent_thread_and_have_no_activity(self):
        for name in ('edu.hr.kpi.template', 'edu.hr.kpi.period', 'edu.hr.kpi.sheet'):
            model = self.env[name]
            self.assertIn('edu.hr.silent.thread', model._inherit, name)
            self.assertNotIn('activity_ids', model._fields, name)            # không dùng mail.activity.mixin
            self.assertNotIn('mail.activity.mixin', model._inherit, name)
        for name in ('edu.hr.kpi.criterion', 'edu.hr.kpi.rating', 'edu.hr.kpi.sheet.line', 'edu.hr.kpi.line.research'):
            self.assertNotIn('message_ids', self.env[name]._fields, name)    # không phải mail.thread

    def test_create_does_not_subscribe_the_creator(self):
        period = self.open_period()
        self.assertFalse(period.message_follower_ids)
        sheets = self.Sheet.with_user(self.admin).search([('period_id', '=', period.id)])
        self.assertTrue(sheets)
        self.assertFalse(sheets.message_follower_ids)

    def test_template_chatter_is_silent_too(self):
        before = self.counts()
        self.follow_everyone(self.template_lecturer)
        self.template_lecturer.with_user(self.admin).message_post(
            body='Ghi chú bộ tiêu chí', partner_ids=self.partners.ids, subtype_xmlid='mail.mt_comment',
            message_type='comment')
        self.assertEqual(self.counts(), before)
        self.assertTrue(self.template_lecturer.sudo().message_ids.filtered(lambda m: 'Ghi chú bộ tiêu chí' in (m.body or '')))

    def test_explicit_post_with_followers_and_mentions_sends_nothing(self):
        period = self.open_period()
        sheet = self.sheet_of(self.emp_a)
        for record in (period, sheet):
            self.follow_everyone(record)
        before = self.counts()
        messages_before = self.Message.sudo().search_count([('model', 'in', ('edu.hr.kpi.period', 'edu.hr.kpi.sheet'))])
        for record in (period, sheet):
            record.with_user(self.admin).message_post(
                body='Ghi chú thử', partner_ids=self.partners.ids, subtype_xmlid='mail.mt_comment',
                message_type='comment')
        self.assertEqual(self.counts(), before)
        # Chatter vẫn ghi đúng: hai tin nhắn mới nằm trên đúng bản ghi.
        messages = self.Message.sudo().search([('model', 'in', ('edu.hr.kpi.period', 'edu.hr.kpi.sheet'))])
        self.assertEqual(len(messages), messages_before + 2)
        self.assertEqual(sheet.sudo().message_ids.filtered(lambda m: m.body and 'Ghi chú thử' in m.body).model,
                         'edu.hr.kpi.sheet')

    def test_whole_flow_sends_nothing_and_still_logs(self):
        period = self.open_period()
        self.follow_everyone(period)
        for sheet in self.Sheet.with_user(self.admin).search([('period_id', '=', period.id)]):
            self.follow_everyone(sheet)
        before = self.counts()
        # tự đánh giá → gửi → trả lại → gửi lại → đánh giá (Trưởng khoa) → Admin khóa kỳ.
        self.submit_flow(self.u_a, self.emp_a, GD=1, KL=1)
        sheet = self.sheet_of(self.emp_a)
        self.call_kpi(self.head_a, 'return_sheet', sheet.id, 'Thiếu minh chứng')
        self.submit_flow(self.u_a, self.emp_a, GD=2, KL=1)
        detail = self.call_kpi(self.head_a, 'get_sheet', sheet.id)
        self.call_kpi(self.head_a, 'evaluate_sheet', sheet.id, self.values(detail, GD=2, KL=1), 'Tốt')
        period.write({'name': 'Kỳ KPI đổi tên (theo dõi thay đổi trường)'})
        period.action_lock()
        self.assertEqual(self.sheet_of(self.emp_a).state, 'locked')
        self.assertEqual(self.counts(), before, 'không email, không thông báo, không hoạt động nào được tạo')
        bodies = ' '.join(sheet.sudo().message_ids.mapped(lambda m: m.body or ''))
        for text in ('Đã gửi phiếu KPI', 'Trả lại phiếu KPI', 'Đã đánh giá phiếu KPI'):
            self.assertIn(text, bodies)
        self.assertTrue(period.sudo().message_ids, 'chatter của kỳ vẫn ghi')

    def test_scheduled_and_generation_paths_send_nothing(self):
        """Mở kỳ (sinh phiếu hàng loạt), sinh thêm phiếu và thêm phiếu bằng tay cũng không gửi gì."""
        before = self.counts()
        period = self.open_period()
        newcomer = self.env['hr.employee'].create({
            'name': 'NS vào giữa kỳ', 'staff_code': 'K-MAIL', 'is_lecturer': True, 'department_id': self.subject_a.id})
        period.action_generate_sheets()
        self.assertTrue(self.sheet_of(newcomer))
        period.add_sheet(self.emp_leave, 'lecturer')
        self.assertEqual(self.counts(), before)

    def test_field_tracking_creates_tracking_values_when_pending_discards_are_flushed(self):
        """Điều tra 11/12/2026: `tracking=True` vẫn chạy trong test; chỉ bị chặn do trạng thái "đã hủy theo dõi" còn treo.

        Bản ghi tạo khi `tracking_disable=True` được đánh dấu "bỏ theo dõi" (`_track_discard`) trong
        `cr.precommit.data`. Ngoài thực tế dấu này bị xóa ở lần commit của yêu cầu; trong test không có commit nên dấu
        còn treo suốt giao dịch và mọi lần ghi sau đó của bản ghi ấy KHÔNG được theo dõi (dù đã bật lại hai cờ
        `tracking_disable`, `mail_notrack`). Chạy `cr.precommit.run()` trước khi ghi thì theo dõi hoạt động bình thường.
        """
        period = self.open_period()
        self.env.cr.precommit.run()                       # xóa dấu "bỏ theo dõi" còn treo từ lúc tạo kỳ
        tracked = period.with_context(tracking_disable=False, mail_notrack=False).with_user(self.admin)
        tracked.write({'name': 'Kỳ KPI đổi tên để thử theo dõi'})
        self.env.cr.precommit.run()
        values = self.env['mail.tracking.value'].sudo().search([
            ('mail_message_id.model', '=', 'edu.hr.kpi.period'), ('mail_message_id.res_id', '=', period.id)])
        self.assertTrue(values, 'đổi tên kỳ phải tạo giá trị theo dõi khi theo dõi được bật')
        self.assertIn('Kỳ KPI đổi tên để thử theo dõi', values.mapped('new_value_char'))
