"""Đợt H4: tải tệp thật bằng giao diện (Chrome thật) với tài khoản Trưởng khoa KHÔNG phải quản trị.

Ba tour `edu_hr_h4_files_types`, `edu_hr_h4_files_oversize`, `edu_hr_h4_files_limit` (static/tests/tours/files_tour.js, chạy nối tiếp) tải lên 7 loại tệp thật, tệp 9,9 MB, thử 10,1 MB (giao diện chặn)
và 10,1 MB/12 MB gửi thẳng (máy chủ chặn), rồi tải về so SHA-256. Ở đây kiểm thêm tình trạng cơ sở dữ liệu sau tour."""
import hashlib
import unicodedata

from odoo.tests import tagged
from odoo.tests.common import HttpCase
from odoo.tools import file_open

SAMPLES = 'edu_hr/static/tests/samples/'
UPLOADED = {   # tên đã chuẩn hóa NFC sau khi lưu -> tệp mẫu gốc
    'Quyết định khen thưởng.pdf': 'quyet-dinh-mau.pdf',
    'Ảnh chụp quyết định.jpg': 'anh-mau.jpg',
    'Ảnh chụp quyết định.png': 'anh-mau.png',
    'Văn bản Word cũ.doc': 'van-ban-mau.doc',
    'Văn bản Word.docx': 'van-ban-mau.docx',
    'Bảng Excel cũ.xls': 'bang-mau.xls',
    'Bảng Excel.xlsx': 'bang-mau.xlsx',
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


@tagged('post_install', '-at_install', 'edu_hr')
class TestFilesUi(HttpCase):

    @classmethod
    def setUpClass(cls):
        try:
            import websocket  # noqa: F401
        except ImportError:
            raise AssertionError(
                'Thiếu websocket-client nên tour trình duyệt sẽ bị bỏ qua âm thầm. Cài vào .pydeps: '
                'python -m pip install --target .pydeps websocket-client (scripts/run_edu_hr_tests.ps1 tự dùng .pydeps).'
            ) from None
        super().setUpClass()
        env = cls.env
        company = env.company.id
        units = env['hr.department']
        cls.faculty = units.create({'name': 'Khoa Tệp H4', 'company_id': company,
                                    'unit_type_id': env.ref('edu_hr.unit_type_khoa').id})
        cls.subject = units.create({'name': 'Bộ môn Tệp H4', 'company_id': company, 'parent_id': cls.faculty.id,
                                    'unit_type_id': env.ref('edu_hr.unit_type_bo_mon').id})
        cls.u_head = env['res.users'].with_context(no_reset_password=True, tracking_disable=True).create({
            'name': 'h4_ui_head', 'login': 'h4_ui_head', 'email': 'h4_ui_head@test.local', 'password': 'h4_ui_head',
            'group_ids': [(6, 0, [env.ref('base.group_user').id])]})
        env['edu.hr.scope.grant'].create({'user_id': cls.u_head.id, 'role': 'head_faculty', 'department_id': cls.faculty.id})
        cls.emp = env['hr.employee'].create({'name': 'NS H4 UI', 'staff_code': 'H4-UI', 'is_lecturer': True,
                                             'department_id': cls.subject.id})
        cls.reward = env['edu.hr.reward'].create({
            'employee_id': cls.emp.id, 'reward_type': 'Giấy khen', 'decision_no': 'QĐ-H4-UI'})
        env.flush_all()

    def test_head_uploads_every_real_file_type_in_chrome_and_nothing_is_left_behind(self):
        self.assertFalse(self.u_head.has_group('base.group_system'))
        Attachment = self.env['ir.attachment'].sudo().with_context(active_test=False)
        before = Attachment.search_count([])
        # Ba tour nối tiếp, mỗi tour một trình duyệt mới và ngắn hơn: tệp hợp lệ → tệp quá cỡ → đủ 10 tệp.
        for tour in ('edu_hr_h4_files_types', 'edu_hr_h4_files_oversize', 'edu_hr_h4_files_limit'):
            self.start_tour('/odoo', tour, login=self.u_head.login, timeout=400)
        mine = Attachment.search([('res_model', '=', 'edu.hr.reward'), ('res_id', '=', self.reward.id)])
        self.assertEqual(len(mine), 10, 'đúng 10 tệp hợp lệ gắn vào bản ghi')
        self.assertEqual(Attachment.search_count([]), before + 10,
                         'tệp quá cỡ bị từ chối không được để lại tệp mồ côi nào trong ir_attachment')
        by_name = {att.name: att for att in mine}
        for name, sample_name in UPLOADED.items():
            with self.subTest(name=name):
                self.assertIn(unicodedata.normalize('NFC', name), by_name, 'tên lưu phải ở dạng NFC')
                with file_open(SAMPLES + sample_name, 'rb') as handle:
                    expected = handle.read()
                self.assertEqual(sha(by_name[name].raw), sha(expected))
        big = [att for att in mine if att.name.startswith('Gần giới hạn')]
        self.assertEqual(len(big), 1)
        self.assertGreater(big[0].file_size, 10_000_000)
        self.assertLess(big[0].file_size, 10 * 1024 * 1024)
        self.assertFalse(Attachment.search([('name', 'in', ('Qua-10mb.pdf', 'Vuot-gioi-han.pdf'))]))
