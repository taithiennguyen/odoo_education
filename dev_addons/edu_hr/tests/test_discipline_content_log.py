"""Đợt I5 – phát hiện 5.3 (báo cáo 14): mọi lượt tải tệp Kỷ luật qua đường chuẩn `/web/content` của Odoo phải để lại
đúng MỘT dòng nhật ký `edu.hr.audit.log` (nguồn `download`) giống route F2 `/edu_hr/attachment/<id>`.

Người tải được qua `/web/content` là Phụ trách nhân sự và Administrator (kiểm quyền chuẩn của Odoo theo quyền đọc bản ghi
Kỷ luật); Officer của `hr` và Giảng viên/Chuyên viên vẫn bị chặn như cũ. Giới hạn còn lại được ghi ở `11_quyen_ho_so_theo_pham_vi.md`:
đọc trực tiếp bằng ORM/RPC hoặc mã chạy `sudo()` không đi qua `ir.binary` nên không có nhật ký.
"""
from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import HttpCase
from odoo.tools import mute_logger

from .attachment_common import PNG_1X1, make_file, pdf

LOG = 'edu.hr.audit.log'
MARK = 'I5-KL-NOIDUNG'
FIELDS = ('employee_id', 'employee_name', 'staff_code', 'action', 'source', 'user_id', 'field_name', 'field_label',
          'old_value', 'new_value', 'effective_date')
PASSWORDS = {'i5_mgr': 'I5-Mgr-Pass-2026!x', 'i5_officer': 'I5-Off-Pass-2026!x',
             'i5_plain': 'I5-Plain-Pass-2026!x', 'admin': 'I5-Admin-Pass-2026!x'}
# 5 biến thể của đường chuẩn /web/content cho cùng một tệp đính kèm
VARIANTS = (
    '/web/content/%(id)s',
    '/web/content/%(id)s?download=true',
    '/web/content/%(id)s/ten-tuy-y.pdf',
    '/web/content/ir.attachment/%(id)s/raw',
    '/web/content/ir.attachment/%(id)s/datas',
)
F2_ROUTE = '/edu_hr/attachment/%(id)s'


@tagged('post_install', '-at_install', 'edu_hr')
class TestDisciplineContentLog(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        Users = env['res.users'].with_context(no_reset_password=True, tracking_disable=True)

        def user(login, xmlids):
            groups = env['res.groups']
            for xmlid in xmlids:
                groups |= env.ref(xmlid)
            return Users.create({
                'name': login, 'login': '%s@test.local' % login, 'email': '%s@test.local' % login,
                'password': PASSWORDS[login], 'group_ids': [(6, 0, groups.ids)]})

        cls.mgr = user('i5_mgr', ['edu_hr.group_edu_hr_manager'])
        cls.officer = user('i5_officer', ['hr.group_hr_user'])
        cls.plain = user('i5_plain', ['edu_hr.group_edu_hr_lecturer', 'edu_hr.group_edu_hr_staff'])
        cls.admin = env.ref('base.user_admin')
        cls.admin.password = PASSWORDS['admin']
        cls.credentials = {
            cls.mgr: (cls.mgr.login, PASSWORDS['i5_mgr']), cls.officer: (cls.officer.login, PASSWORDS['i5_officer']),
            cls.plain: (cls.plain.login, PASSWORDS['i5_plain']), cls.admin: ('admin', PASSWORDS['admin'])}
        cls.unit = env['hr.department'].create({'name': 'Đơn vị I5', 'company_id': env.company.id})
        cls.emp = env['hr.employee'].create({
            'name': 'Nhân sự Kỷ luật I5', 'staff_code': 'I5-KL', 'is_lecturer': True, 'department_id': cls.unit.id})
        cls.discipline, cls.file = make_file(env, 'edu.hr.discipline', cls.emp, MARK)
        cls.other = {
            'reward': make_file(env, 'edu.hr.reward', cls.emp, 'I5-KT-NOIDUNG'),
            'appointment': make_file(env, 'edu.hr.appointment', cls.emp, 'I5-BN-NOIDUNG',
                                     department_id=cls.unit.id),
            'transfer': make_file(env, 'edu.hr.transfer', cls.emp, 'I5-DC-NOIDUNG', department_to=cls.unit.id),
        }
        partner = env['res.partner'].create({'name': 'Đối tác I5'})
        cls.partner_file = env['ir.attachment'].create({
            'name': 'ngoai-edu-hr.pdf', 'raw': pdf('I5-NGOAI-NOIDUNG'), 'res_model': 'res.partner',
            'res_id': partner.id})
        env.flush_all()

    # ---------------------------------------------------------------- tiện ích
    def login_as(self, user):
        self.authenticate(*self.credentials[user])

    def logs(self):
        return self.env[LOG].sudo().search([('source', '=', 'download')], order='id')

    def total_logs(self):
        return self.env[LOG].sudo().search_count([])

    def fetch(self, user, template, attachment=None, headers=None):
        self.login_as(user)
        path = template % {'id': (attachment or self.file).id}
        return self.url_open(path, allow_redirects=False, headers=headers)

    @staticmethod
    def snapshot(row):
        values = {}
        for name in FIELDS:
            value = row[name]
            values[name] = value.id if row._fields[name].type == 'many2one' else value
        return values

    def new_rows(self, action):
        """Chạy `action()` và trả (kết quả, các dòng nhật ký `download` mới, số dòng nhật ký mới nói chung)."""
        before_ids = set(self.logs().ids)
        before_total = self.total_logs()
        result = action()
        rows = self.logs().filtered(lambda row: row.id not in before_ids)
        return result, rows, self.total_logs() - before_total

    # ---------------------------------------------------------------- (1) đúng một dòng, đủ trường như F2
    def test_every_variant_logs_exactly_one_row_with_the_same_fields_as_the_f2_route(self):
        for user in (self.mgr, self.admin):
            response, f2_rows, f2_total = self.new_rows(lambda: self.fetch(user, F2_ROUTE))
            self.assertEqual(response.status_code, 200)
            self.assertEqual((len(f2_rows), f2_total), (1, 1))
            reference = self.snapshot(f2_rows)
            self.assertEqual(
                (reference['user_id'], reference['employee_id'], reference['staff_code'], reference['source'],
                 reference['field_name'], reference['new_value']),
                (user.id, self.emp.id, 'I5-KL', 'download', 'attachment.download', self.file.name))
            for template in VARIANTS:
                with self.subTest(user=user.login, variant=template):
                    response, rows, total = self.new_rows(lambda: self.fetch(user, template))
                    self.assertEqual(response.status_code, 200, response.text[:200])
                    self.assertIn(MARK.encode(), response.content)
                    self.assertEqual((len(rows), total), (1, 1), 'đúng một dòng, không dòng nhật ký nào khác')
                    self.assertEqual(self.snapshot(rows), reference)

    # ---------------------------------------------------------------- (2) nhật ký lỗi thì không có tệp
    @mute_logger('odoo.http', 'odoo.addons.edu_hr.controllers.attachments')
    def test_log_failure_means_no_file_on_any_variant(self):
        for user in (self.mgr, self.admin):
            for template in VARIANTS:
                with self.subTest(user=user.login, variant=template):
                    before = self.total_logs()
                    with patch.object(type(self.env[LOG]), 'create', side_effect=RuntimeError('log hỏng')):
                        response = self.fetch(user, template)
                    self.assertIn(response.status_code, (404, 500, 503), response.status_code)
                    self.assertNotIn(MARK.encode(), response.content)
                    self.assertEqual(self.total_logs(), before)

    # ---------------------------------------------------------------- (3) tệp khác không bị ghi
    def test_other_files_are_not_logged(self):
        files = [(name, pair[1]) for name, pair in self.other.items()] + [('partner', self.partner_file)]
        for user in (self.mgr, self.admin):
            for name, attachment in files:
                for template in VARIANTS:
                    with self.subTest(user=user.login, file=name, variant=template):
                        response, rows, total = self.new_rows(lambda: self.fetch(user, template, attachment))
                        if name != 'partner' or user is self.admin:
                            self.assertEqual(response.status_code, 200, response.text[:200])
                        self.assertEqual((len(rows), total), (0, 0))

    # ---------------------------------------------------------------- (4) route F2 vẫn đúng một dòng
    def test_f2_route_still_logs_exactly_one_row(self):
        for user in (self.mgr, self.admin):
            with self.subTest(user=user.login):
                response, rows, total = self.new_rows(lambda: self.fetch(user, F2_ROUTE))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.content, pdf(MARK))
                self.assertEqual((len(rows), total), (1, 1), 'không đi qua hook mới thêm một lần nữa')

    # ---------------------------------------------------------------- (5) vai khác vẫn bị chặn như cũ
    def test_officer_and_plain_users_are_still_refused_and_not_logged(self):
        for user in (self.officer, self.plain):
            response, rows, total = self.new_rows(lambda: self.fetch(user, F2_ROUTE))
            self.assertEqual(response.status_code, 403)
            self.assertEqual((len(rows), total), (0, 0))
            for template in VARIANTS:
                with self.subTest(user=user.login, variant=template):
                    response, rows, total = self.new_rows(lambda: self.fetch(user, template))
                    self.assertEqual(response.status_code, 404)
                    self.assertNotIn(MARK.encode(), response.content)
                    self.assertEqual((len(rows), total), (0, 0))

    # ---------------------------------------------------------------- (6) tải lại nhiều lần
    def test_repeated_downloads_each_leave_their_own_row(self):
        before = self.logs()
        sequence = [(self.mgr, VARIANTS[1]), (self.mgr, VARIANTS[1]), (self.mgr, VARIANTS[1]),
                    (self.admin, VARIANTS[0]), (self.mgr, F2_ROUTE), (self.admin, VARIANTS[4]),
                    (self.mgr, VARIANTS[1])]
        for user, template in sequence:
            self.assertEqual(self.fetch(user, template).status_code, 200)
        rows = self.logs() - before
        self.assertEqual(len(rows), len(sequence), 'mỗi lượt một dòng, không gộp, không mất')
        self.assertEqual(len(set(rows.ids)), len(sequence))
        self.assertEqual([row.user_id for row in rows], [user for user, _template in sequence])
        self.assertEqual({row.new_value for row in rows}, {self.file.name})

    def test_a_conditional_request_that_gets_304_is_still_one_row(self):
        first = self.fetch(self.mgr, VARIANTS[0])
        self.assertEqual(first.status_code, 200)
        etag = first.headers.get('ETag')
        self.assertTrue(etag, 'đường chuẩn trả ETag')
        response, rows, _total = self.new_rows(
            lambda: self.fetch(self.mgr, VARIANTS[0], headers={'If-None-Match': etag}))
        self.assertIn(response.status_code, (200, 304))
        self.assertEqual(len(rows), 1, 'một yêu cầu = một dòng, dù trình duyệt đã có bản lưu')

    # ---------------------------------------------------------------- xem trước (thumbnail, ?download=false)
    def test_inline_preview_and_image_thumbnail_are_logged(self):
        """Xem trước hiển thị nội dung tệp cho người xem nên được ghi như tải xuống (quyết định Đợt I5)."""
        image = self.env['ir.attachment'].with_user(self.admin).create({
            'name': 'bien-ban.png', 'raw': PNG_1X1, 'res_model': 'edu.hr.discipline', 'res_id': 0})
        self.discipline.with_user(self.admin).write({'attachment_ids': [(4, image.id)]})
        self.env.flush_all()
        self.assertEqual((image.res_model, image.res_id), ('edu.hr.discipline', self.discipline.id))
        for path in ('/web/content/%(id)s?download=false', '/web/image/%(id)s', '/web/image/%(id)s/80x80',
                     '/web/image/ir.attachment/%(id)s/raw/80x80'):
            with self.subTest(path=path):
                response, rows, total = self.new_rows(lambda: self.fetch(self.mgr, path, image))
                self.assertEqual(response.status_code, 200, response.text[:200])
                self.assertEqual((len(rows), total), (1, 1))
                self.assertEqual((rows.new_value, rows.employee_id, rows.user_id), ('bien-ban.png', self.emp, self.mgr))

    # ---------------------------------------------------------------- tệp chưa gắn vào bản ghi
    def test_unattached_discipline_upload_has_no_employee_so_nothing_is_logged(self):
        """Tệp widget vừa tải lên khi form chưa lưu (`res_id = 0`) chưa thuộc nhân sự nào: không có ai để ghi nhật ký."""
        orphan = self.env['ir.attachment'].with_user(self.mgr).create({
            'name': 'chua-luu.pdf', 'raw': pdf('I5-CHUA-LUU'), 'res_model': 'edu.hr.discipline', 'res_id': 0})
        self.env.flush_all()
        response, rows, total = self.new_rows(lambda: self.fetch(self.mgr, VARIANTS[1], orphan))
        self.assertEqual(response.status_code, 200)
        self.assertEqual((len(rows), total), (0, 0))
