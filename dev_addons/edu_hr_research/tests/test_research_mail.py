"""Năm học, bản ghi NCKH và tổng hợp NCKH không phát sinh email thật, thông báo trong ứng dụng hay hoạt động (11/12/2026).

Cùng cách làm với `edu_hr_kpi/tests/test_kpi_mail.py`. Chatter vẫn ghi: tin nhắn nhật ký còn nguyên.
"""
from odoo.tests import tagged

from .test_summary import SummaryCase

MODELS = ('edu.hr.academic.year', 'edu.hr.research.record', 'edu.hr.research.summary')


def uses_silent_thread(model):
    """`_inherit` của lớp đăng ký bị ghi đè khi module khác mở rộng model, nên xét chuỗi kế thừa thực (MRO)."""
    return any(getattr(cls, '_name', None) == 'edu.hr.silent.thread' for cls in type(model).__mro__)


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestResearchNoMail(SummaryCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Mail = cls.env['mail.mail']
        cls.Notification = cls.env['mail.notification']
        cls.Message = cls.env['mail.message']
        cls.Activity = cls.env['mail.activity']
        # Người có email thật dạng tên miền nhân sự: Admin và hai nhân sự có tài khoản.
        for user in (cls.admin, cls.u_a, cls.u_a2):
            user.partner_id.email = '%s@hcmute.edu.vn' % user.login.replace('@', '_')
        cls.partners = (cls.admin | cls.u_a | cls.u_a2).partner_id

    def counts(self):
        return (self.Mail.sudo().search_count([]), self.Notification.sudo().search_count([]),
                self.Activity.sudo().search_count([]))

    def follow_everyone(self, record):
        record.sudo().message_subscribe(partner_ids=self.partners.ids)

    def post(self, record, body):
        record.with_user(self.admin).message_post(
            body=body, partner_ids=self.partners.ids, subtype_xmlid='mail.mt_comment', message_type='comment')

    # ------------------------------------------------------------------
    def test_control_plain_thread_does_notify(self):
        """Đối chứng: cùng cách gọi trên một model `mail.thread` thường thì CÓ thông báo (test đủ nhạy)."""
        target = self.env['res.partner'].create({'name': 'Đối chứng chatter', 'email': 'doi.chung@hcmute.edu.vn'})
        target.message_subscribe(partner_ids=self.partners.ids)
        before = self.counts()
        self.post(target, 'Đối chứng')
        self.assertGreater(self.counts()[1], before[1], 'đối chứng phải sinh mail.notification')

    def test_models_use_the_silent_thread_and_have_no_activity(self):
        for name in MODELS:
            model = self.env[name]
            self.assertTrue(uses_silent_thread(model), name)
            self.assertNotIn('activity_ids', model._fields, name)
            self.assertNotIn('mail.activity.mixin', model._inherit, name)
        for name in ('edu.hr.research.participant', 'edu.hr.research.activity', 'edu.hr.research.group',
                     'edu.hr.academic.year.log'):
            self.assertNotIn('message_ids', self.env[name]._fields, name)

    def test_the_six_models_share_one_mixin(self):
        """Cả sáu model (3 NCKH, 3 KPI) cùng dùng một lớp im lặng nằm ở edu_hr_research."""
        if 'edu.hr.kpi.sheet' not in self.env:
            self.skipTest('edu_hr_kpi chưa cài')
        for name in MODELS + ('edu.hr.kpi.template', 'edu.hr.kpi.period', 'edu.hr.kpi.sheet'):
            self.assertTrue(uses_silent_thread(self.env[name]), name)

    def test_create_does_not_subscribe_the_creator(self):
        record = self.make_record(parts=[(self.emp_a, 'main')])
        self.assertFalse(record.message_follower_ids)
        self.assertFalse(self.year.message_follower_ids)
        record.action_submit()
        record.action_approve()
        self.assertFalse(self.row(self.emp_a).message_follower_ids)

    def test_explicit_post_with_followers_and_mentions_sends_nothing(self):
        record = self.approved()
        summary = self.row(self.emp_a)
        targets = (self.year, record, summary)
        for target in targets:
            self.follow_everyone(target)
        before = self.counts()
        messages_before = self.Message.sudo().search_count([('model', 'in', MODELS)])
        for target in targets:
            self.post(target, 'Ghi chú thử NCKH')
        self.assertEqual(self.counts(), before)
        # Chatter vẫn ghi đúng: ba tin nhắn mới nằm trên đúng bản ghi.
        self.assertEqual(self.Message.sudo().search_count([('model', 'in', MODELS)]), messages_before + 3)
        for target in targets:
            logged = target.sudo().message_ids.filtered(lambda m: m.body and 'Ghi chú thử NCKH' in m.body)
            self.assertEqual(logged.model, target._name)

    def test_whole_flow_sends_nothing_and_still_logs(self):
        self.follow_everyone(self.year)
        before = self.counts()
        # Kê khai → gửi → trả lại → gửi lại → duyệt → đặt định mức → khóa năm → mở khóa kèm lý do.
        record = self.make_record(parts=[(self.emp_a, 'main'), (self.emp_a2, 'member')])
        self.follow_everyone(record)
        record.action_submit()
        record._do_return('Thiếu minh chứng')
        record.action_submit()
        record.action_approve()
        summary = self.row(self.emp_a)
        self.follow_everyone(summary)
        summary.write({'quota': 600})
        summary.action_recompute()
        record._do_reopen('Sửa số liệu')
        record.action_submit()
        record.action_approve()
        year = self.year.with_user(self.admin)
        year.write({'name': '2026-2027 (đổi tên, theo dõi thay đổi trường)'})
        year.action_lock()
        year._do_unlock('Cần sửa định mức sau khi khóa')
        self.assertEqual(self.counts(), before, 'không email, không thông báo, không hoạt động nào được tạo')
        bodies = ' '.join((self.year.sudo().message_ids | record.sudo().message_ids).mapped(lambda m: m.body or ''))
        for text in ('khóa năm học', 'mở khóa năm học'):
            self.assertIn(text, bodies)
        self.assertTrue(record.sudo().message_ids, 'chatter của bản ghi vẫn ghi')

    def test_generation_paths_send_nothing(self):
        """Sinh dòng tổng hợp hàng loạt và tính lại cũng không gửi gì."""
        self.approved()
        before = self.counts()
        self.year.with_user(self.admin).action_generate_summaries()
        self.year.with_user(self.admin).action_open_summaries()
        self.assertEqual(self.counts(), before)
