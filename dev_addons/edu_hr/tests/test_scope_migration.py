"""Đợt F1: migration 19.0.2.13.0 chỉ rút ngắn `nextcall` của cron "áp dụng điều chuyển"."""
import importlib.util
from datetime import timedelta

from odoo import fields
from odoo.tests import tagged
from odoo.tools import file_path

from .common import EduHrCase


def migration_module():
    path = file_path('edu_hr/migrations/19.0.2.13.0/post-migrate.py')
    spec = importlib.util.spec_from_file_location('edu_hr_migration_2_13_0_post', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@tagged('post_install', '-at_install', 'edu_hr')
class TestScopeMigration(EduHrCase):

    def setUp(self):
        super().setUp()
        self.transfer_cron = self.env.ref('edu_hr.ir_cron_edu_hr_apply_transfers')
        self.other_crons = [
            self.env.ref('edu_hr.ir_cron_edu_hr_sync_concurrent'),
            self.env.ref('edu_hr.ir_cron_edu_hr_apply_departures'),
        ]

    def run_migration(self):
        migration_module().migrate(self.env.cr, '19.0.2.12.0')
        self.transfer_cron.invalidate_recordset()

    def test_manifest_version_is_2_13_0(self):
        from odoo.modules.module import get_manifest
        self.assertEqual(get_manifest('edu_hr')['version'], '19.0.2.13.0')

    def test_far_nextcall_is_pulled_back_to_now(self):
        far = fields.Datetime.now() + timedelta(hours=7)
        self.transfer_cron.nextcall = far
        before = fields.Datetime.now()
        self.run_migration()
        self.assertLessEqual(self.transfer_cron.nextcall, fields.Datetime.now() + timedelta(seconds=5))
        self.assertGreaterEqual(self.transfer_cron.nextcall, before - timedelta(seconds=5))

    def test_migration_is_idempotent(self):
        self.transfer_cron.nextcall = fields.Datetime.now() + timedelta(hours=7)
        self.run_migration()
        first = self.transfer_cron.nextcall
        self.run_migration()
        self.assertEqual(self.transfer_cron.nextcall, first)

    def test_sooner_nextcall_is_never_postponed(self):
        sooner = fields.Datetime.now() + timedelta(minutes=2)
        self.transfer_cron.nextcall = sooner
        self.run_migration()
        self.assertEqual(self.transfer_cron.nextcall, sooner)
        past = fields.Datetime.now() - timedelta(hours=1)
        self.transfer_cron.nextcall = past
        self.run_migration()
        self.assertEqual(self.transfer_cron.nextcall, past)

    def test_only_the_transfer_cron_is_touched(self):
        far = fields.Datetime.now() + timedelta(hours=9)
        for cron in self.other_crons:
            cron.nextcall = far
        self.transfer_cron.nextcall = far
        self.run_migration()
        for cron in self.other_crons:
            cron.invalidate_recordset()
            self.assertEqual(cron.nextcall, far)
            self.assertEqual(cron.interval_number, 5)

    def test_inactive_cron_is_left_alone(self):
        far = fields.Datetime.now() + timedelta(hours=7)
        self.transfer_cron.write({'nextcall': far, 'active': False})
        self.run_migration()
        self.assertEqual(self.transfer_cron.nextcall, far)
        self.assertFalse(self.transfer_cron.active)

    def test_migration_does_not_change_data(self):
        counts = lambda: (  # noqa: E731
            self.env['hr.employee'].with_context(active_test=False).search_count([]),
            self.env['edu.hr.scope.grant'].with_context(active_test=False).search_count([]),
            self.env['edu.hr.transfer'].search_count([]),
        )
        before = counts()
        self.run_migration()
        self.assertEqual(counts(), before)
