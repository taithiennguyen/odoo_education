from datetime import date

from freezegun import freeze_time

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import ResearchCase


@tagged('post_install', '-at_install', 'edu_hr_research')
class TestAcademicYear(ResearchCase):

    def test_defaults_follow_the_academic_calendar(self):
        for today, name, start, end in (
            ('2026-12-10 03:00:00', '2026-2027', date(2026, 8, 22), date(2027, 7, 15)),
            ('2026-03-01 03:00:00', '2025-2026', date(2025, 8, 22), date(2026, 7, 15)),
            ('2026-08-21 03:00:00', '2025-2026', date(2025, 8, 22), date(2026, 7, 15)),
            ('2026-08-22 03:00:00', '2026-2027', date(2026, 8, 22), date(2027, 7, 15)),
            ('2026-07-15 03:00:00', '2025-2026', date(2025, 8, 22), date(2026, 7, 15)),
        ):
            with freeze_time(today):
                defaults = self.Year.default_get(['name', 'date_start', 'date_end'])
            self.assertEqual((defaults['name'], defaults['date_start'], defaults['date_end']), (name, start, end), today)

    def test_default_state_open_and_name_is_unique(self):
        year = self._year(2060)
        self.assertEqual(year.state, 'open')
        with self.assertRaises(Exception), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
            self._year(2060, date_start=date(2070, 8, 22), date_end=date(2071, 7, 15))

    def test_end_must_follow_start(self):
        with self.assertRaises(Exception), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
            self._year(2061, date_end=date(2061, 8, 22))
        with self.assertRaises(Exception), mute_logger('odoo.sql_db'), self.env.cr.savepoint():
            self._year(2061, date_end=date(2061, 8, 21))

    def test_years_cannot_overlap_but_adjacent_days_are_fine(self):
        self._year(2062)
        # trùng ngày đầu của năm sau với ngày cuối của năm trước (15/07 = 15/07)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._year(2063, name='x-overlap', date_start=date(2063, 7, 15), date_end=date(2064, 7, 14))
        # liền kề (16/07) là hợp lệ
        ok = self._year(2064, name='x-adjacent', date_start=date(2063, 7, 16), date_end=date(2064, 7, 15))
        self.assertTrue(ok)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            ok.date_start = date(2062, 9, 1)

    def test_state_cannot_be_written_directly(self):
        year = self._year(2065)
        with self.assertRaises(UserError):
            year.write({'state': 'locked'})
        with self.assertRaises(UserError):
            year.sudo().write({'state': 'locked'})
        with self.assertRaises(UserError):
            self.Year.create({'name': 'x-locked', 'date_start': date(2090, 8, 22),
                              'date_end': date(2091, 7, 15), 'state': 'locked'})
        self.assertEqual(year.state, 'open')

    def test_only_admin_with_manager_group_can_lock_and_unlock(self):
        year = self._year(2066)
        with self.assertRaises(AccessError):
            year.with_user(self.manager).action_lock()
        with self.assertRaises(AccessError):
            year.with_user(self.plain).action_lock()
        year.with_user(self.admin).action_lock()
        self.assertEqual(year.state, 'locked')
        with self.assertRaises(AccessError):
            year.with_user(self.manager).action_unlock()
        with self.assertRaises(UserError):
            year.with_user(self.admin).action_lock()           # đã khóa
        year.with_user(self.admin)._do_unlock('Mở khóa để thử nghiệm')
        self.assertEqual(year.state, 'open')
        with self.assertRaises(UserError):
            year.with_user(self.admin).action_unlock()         # chưa khóa

    def test_locked_year_keeps_name_dates_and_cannot_be_deleted(self):
        year = self._year(2067)
        year.with_user(self.admin).action_lock()
        for vals in ({'name': 'khac'}, {'date_start': date(2067, 8, 23)}, {'date_end': date(2068, 7, 14)}):
            with self.assertRaises(UserError):
                year.write(vals)
        with self.assertRaises(UserError):
            year.unlink()
        year.with_user(self.admin)._do_unlock('Sửa ngày kết thúc')
        year.write({'date_end': date(2068, 7, 14)})
        year.unlink()
        self.assertFalse(year.exists())

    def test_lock_is_tracked_in_chatter(self):
        year = self._year(2068)
        self.env.flush_all()
        self.env.cr.precommit.run()          # lúc tạo, mail.thread tắt theo dõi đến hết giao dịch; tách giao dịch như thực tế
        year.with_user(self.admin).action_lock()
        self.env.flush_all()
        self.env.cr.precommit.run()          # theo dõi thay đổi chạy khi commit; test không commit nên chạy tay
        tracked = self.env['mail.tracking.value'].search([
            ('mail_message_id.model', '=', 'edu.hr.academic.year'), ('mail_message_id.res_id', '=', year.id),
            ('field_id.name', '=', 'state')])
        self.assertEqual(len(tracked), 1)
        self.assertEqual((tracked.old_value_char, tracked.new_value_char), ('Đang mở', 'Đã khóa'))
        self.assertEqual(tracked.mail_message_id.author_id, self.admin.partner_id)

    def test_name_is_normalised(self):
        year = self._year(2069, name='  2069-2070   ')
        self.assertEqual(year.name, '2069-2070')
