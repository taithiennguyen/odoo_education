from datetime import date

from odoo.tests import tagged

from .common import EduHrCase, FROZEN_TODAY, STAFF_HEADERS

PICK = ['0760', '0761', '0780', '0785', '0788', '0790', '0797', '0799', '0808', '0809']


@tagged('post_install', '-at_install', 'edu_hr')
class TestImportStaff(EduHrCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.import_units_done = cls.run_import(cls, 'unit', cls.sample('du_lieu_don_vi_mau.xlsx'))

    def _counts(self):
        return {
            'users': self.env['res.users'].with_context(active_test=False).search_count([]),
            'employees': self.env['hr.employee'].with_context(active_test=False).search_count([]),
            'partners': self.env['res.partner'].with_context(active_test=False).search_count([]),
            'mails': self.env['mail.mail'].search_count([]),
        }

    def _staff(self, rows, confirm=True, extra_headers=(), extra_rows=None):
        headers = list(STAFF_HEADERS) + list(extra_headers)
        data = self.xlsx(headers, rows)
        return self.run_import('staff', data, confirm=confirm)

    def _row(self, code='5001', name='Người Thử', email=None, unit='K_KT', khoa='K_KT', bm='',
             gv=1, cv=0):
        return [code, name, email or '%s@t.vn' % code, unit, khoa, bm, gv, cv]

    # ------------------------------------------------------------------
    # Nghiệm thu: 10 hồ sơ từ file mẫu
    # ------------------------------------------------------------------
    def test_acceptance_first_file_without_status_columns(self):
        before = self._counts()
        wiz = self.run_import('staff', self.sample('nghiem_thu_10_lan1.xlsx'), confirm=False, user=self.admin)
        actions = {l.key: l.action for l in wiz.line_ids}
        self.assertEqual(actions.pop('0809'), 'error')
        self.assertEqual(set(actions.values()), {'create'})
        self.assertEqual(len(actions), 9)
        msg = [l.message for l in wiz.line_ids if l.key == '0809'][0]
        self.assertIn('Ngày hiệu lực', msg)
        self.assertIn('Lý do', msg)
        # Xem trước không ghi gì
        self.assertEqual(self._counts(), before)
        wiz.action_confirm()
        after = self._counts()
        self.assertEqual(after['employees'], before['employees'] + 9)
        # Không tạo tài khoản, không gửi mail
        self.assertEqual(after['users'], before['users'])
        self.assertEqual(after['mails'], before['mails'])
        self.assertFalse(self.employee('0809'))
        self.assertFalse(self.employee('0809').user_id)

    def test_acceptance_data_and_idempotent_second_file(self):
        self.run_import('staff', self.sample('nghiem_thu_10_lan1.xlsx'), user=self.admin)
        before = self._counts()
        wiz = self.run_import('staff', self.sample('nghiem_thu_10_lan2.xlsx'), confirm=False, user=self.admin)
        actions = {l.key: l.action for l in wiz.line_ids}
        self.assertEqual(actions['0809'], 'create')
        self.assertEqual(actions['0808'], 'update')   # bổ sung ngày hiệu lực + lý do
        self.assertEqual(
            sorted(k for k, v in actions.items() if v == 'nochange'),
            sorted(set(PICK) - {'0808', '0809'}))
        wiz.action_confirm()
        after = self._counts()
        self.assertEqual(after['employees'], before['employees'] + 1)
        self.assertEqual(after['users'], before['users'])
        self.assertEqual(after['mails'], before['mails'])

        # Đơn vị, loại nhân sự, trạng thái đúng
        e0760 = self.employee('0760')
        self.assertEqual(e0760.name, 'Nguyễn Minh An')
        self.assertEqual(e0760.work_email, '0760@hcmute.edu.vn')
        self.assertEqual(e0760.department_id.unit_code, 'BM_KTTC')
        self.assertEqual(e0760.faculty_id.unit_code, 'K_KT')
        self.assertEqual(e0760.staff_role, 'both')
        self.assertEqual(e0760.sex, 'male')
        self.assertEqual(e0760.birthday, date(1980, 1, 1))
        self.assertEqual(e0760.degree_id.name, 'Tiến sĩ')
        self.assertEqual(e0760.lecturer_type_id.name, 'Cơ hữu')
        self.assertEqual(e0760.ethnicity_id.name, 'Kinh')
        self.assertEqual(e0760.job_id.name, 'Giảng viên')
        self.assertEqual(e0760.place_of_birth, 'TP. Hồ Chí Minh')
        self.assertEqual(e0760.native_place, 'Đồng Nai')
        e0761 = self.employee('0761')
        self.assertEqual(e0761.staff_role, 'lecturer')
        self.assertEqual(e0761.sex, 'female')
        self.assertEqual(e0761.degree_id.name, 'Thạc sĩ')
        e0785 = self.employee('0785')   # giảng viên thuộc thẳng khoa, không có bộ môn
        self.assertEqual(e0785.department_id.unit_code, 'K_DDT')
        self.assertEqual(e0785.faculty_id.unit_code, 'K_DDT')
        self.assertEqual(e0785.staff_role, 'both')
        e0790 = self.employee('0790')
        self.assertEqual(e0790.staff_role, 'staff')
        self.assertEqual(e0790.department_id.unit_code, 'TT_DHS')
        self.assertFalse(e0790.faculty_id)
        self.assertFalse(e0790.lecturer_type_id)
        self.assertEqual(self.employee('0797').department_id.unit_code, 'TR_THKTTH')
        e0808 = self.employee('0808')
        self.assertEqual(e0808.work_status, 'on_leave')
        self.assertTrue(e0808.active)
        self.assertEqual(e0808.work_status_date, date(2026, 10, 1))
        e0809 = self.employee('0809')
        self.assertEqual(e0809.work_status, 'resigned')
        self.assertFalse(e0809.active)          # lưu trữ nhưng vẫn còn hồ sơ
        self.assertEqual(e0809.departure_date, date(2026, 8, 31))
        self.assertEqual(e0809.departure_reason_id, self.env.ref('hr.departure_resigned'))
        self.assertEqual(self.env['edu.hr.status.log'].search_count([('employee_id', '=', e0809.id)]), 1)

        # Nhập lại: không đổi, không trùng, không động tới tài khoản
        again = self.run_import('staff', self.sample('nghiem_thu_10_lan2.xlsx'), confirm=False, user=self.admin)
        self.assertEqual(set(again.line_ids.mapped('action')), {'nochange'})
        again.action_confirm()
        self.assertEqual(self._counts(), after)

    def test_full_sample_50_rows(self):
        wiz = self.run_import('staff', self.sample('du_lieu_nhan_su_mau_50.xlsx'), user=self.admin)
        self.assertEqual(len(wiz.line_ids), 50)
        self.assertEqual(set(wiz.line_ids.mapped('action')), {'create'})
        Emp = self.env['hr.employee'].with_context(active_test=False)
        managed = Emp.search([('staff_code', '!=', False)])
        self.assertEqual(len(managed), 50)
        self.assertEqual(len(managed.filtered('is_lecturer')), 30)
        self.assertEqual(len(managed.filtered('is_staff')), 26)    # 20 chuyên viên + 6 cả hai
        self.assertEqual(len(managed.filtered(lambda e: e.staff_role == 'both')), 6)
        self.assertEqual(len(managed.filtered(lambda e: not e.active)), 1)
        # BM_* thuộc K_KT: 25 giảng viên Khoa Kinh tế
        kt = managed.filtered(lambda e: e.faculty_id.unit_code == 'K_KT')
        self.assertEqual(len(kt), 25)
        again = self.run_import('staff', self.sample('du_lieu_nhan_su_mau_50.xlsx'), confirm=False, user=self.admin)
        self.assertEqual(set(again.line_ids.mapped('action')), {'nochange'})

    # ------------------------------------------------------------------
    # Xung đột, lỗi
    # ------------------------------------------------------------------
    def test_conflict_code_and_email_of_different_people(self):
        self._staff([self._row('5001'), self._row('5002')])
        before = self._counts()
        wiz = self._staff([self._row('5001', email='5002@t.vn')], confirm=True)
        line = wiz.line_ids
        self.assertEqual(line.action, 'conflict')
        self.assertEqual(line.result, 'skipped')
        self.assertIn('Xung đột', line.message)
        self.assertEqual(self.employee('5001').work_email, '5001@t.vn')
        self.assertEqual(self._counts(), before)

    def test_conflict_new_code_existing_email(self):
        self._staff([self._row('5001')])
        wiz = self._staff([self._row('5099', email='5001@t.vn')], confirm=True)
        self.assertEqual(wiz.line_ids.action, 'conflict')
        self.assertFalse(self.employee('5099'))

    def test_errors_in_file(self):
        wiz = self._staff([
            self._row('6001'),
            self._row('6001', email='khac@t.vn'),                 # trùng mã trong file
            self._row('6002', email='dup@t.vn'),
            self._row('6003', email='dup@t.vn'),                  # trùng email trong file
            self._row('6004', unit='KHONGCO', khoa=''),           # đơn vị lạ
            self._row('6005', unit='K_DDT', khoa='K_DDT', bm='BM_KTTC'),   # bộ môn không thuộc đơn vị
            self._row('6006', khoa='K_DDT'),                      # khoa không khớp
            self._row('6007', gv=0, cv=0),                        # thiếu loại nhân sự
            self._row('6008', email='hong-hop-le'),               # email sai
            self._row('6009', unit='', khoa='', bm=''),           # thiếu đơn vị
            self._row('6010'),                                    # hợp lệ
        ])
        by_key = {}
        for line in wiz.line_ids:
            by_key.setdefault(line.key, []).append(line)
        self.assertEqual([l.action for l in by_key['6001']], ['error', 'error'])
        for code in ('6002', '6003', '6004', '6005', '6006', '6007', '6008', '6009'):
            self.assertEqual(by_key[code][0].action, 'error', code)
        self.assertEqual(by_key['6010'][0].action, 'create')
        self.assertTrue(self.employee('6010'))
        for code in ('6001', '6002', '6003', '6004', '6005', '6006', '6007', '6008', '6009'):
            self.assertFalse(self.employee(code), code)

    def test_numeric_code_cell_is_error(self):
        data = self.xlsx(STAFF_HEADERS, [[760, 'Số', 'so@t.vn', 'K_KT', 'K_KT', '', 1, 0]])
        wiz = self.run_import('staff', data, confirm=False)
        self.assertEqual(wiz.line_ids.action, 'error')
        self.assertIn('số 0 đầu', wiz.line_ids.message)

    def test_missing_required_columns(self):
        from odoo.exceptions import UserError
        data = self.xlsx(['Họ và tên', 'Email'], [['A', 'a@t.vn']])
        with self.assertRaises(UserError):
            self.run_import('staff', data, confirm=False)

    # ------------------------------------------------------------------
    # Cập nhật: ô trống giữ, [XOA] xóa
    # ------------------------------------------------------------------
    def test_blank_keeps_and_clear_token(self):
        headers = STAFF_HEADERS + ['Điện thoại', 'Tên gọi khác']
        first = self.xlsx(headers, [self._row('7001') + ['0901234567', 'Bi']])
        self.run_import('staff', first)
        emp = self.employee('7001')
        self.assertEqual(emp.private_phone, '0901234567')
        self.assertEqual(emp.alias_name, 'Bi')
        blank = self.xlsx(headers, [self._row('7001') + ['', '']])
        wiz = self.run_import('staff', blank, confirm=False)
        self.assertEqual(wiz.line_ids.action, 'nochange')
        wiz.action_confirm()
        self.assertEqual(emp.private_phone, '0901234567')
        clear = self.xlsx(headers, [self._row('7001') + ['[XOA]', '']])
        wiz = self.run_import('staff', clear, confirm=False)
        self.assertEqual(wiz.line_ids.action, 'update')
        self.assertIn('0901234567', wiz.line_ids.diff)
        wiz.action_confirm()
        self.assertFalse(emp.private_phone)
        self.assertEqual(emp.alias_name, 'Bi')

    def test_cannot_clear_required(self):
        self._staff([self._row('7002')])
        for row in (['7002', '[XOA]', '7002@t.vn', 'K_KT', 'K_KT', '', 1, 0],
                    ['7002', 'Người Thử', '[XOA]', 'K_KT', 'K_KT', '', 1, 0]):
            wiz = self.run_import('staff', self.xlsx(STAFF_HEADERS, [row]), confirm=True)
            self.assertEqual(wiz.line_ids.action, 'error')
            self.assertIn('Không thể xóa', wiz.line_ids.message)
        emp = self.employee('7002')
        self.assertEqual(emp.name, 'Người Thử')
        self.assertEqual(emp.work_email, '7002@t.vn')

    def test_update_changes_unit_and_logs_audit(self):
        self._staff([self._row('7003', unit='K_KT', khoa='K_KT', bm='BM_KTTC')])
        emp = self.employee('7003')
        self.assertEqual(emp.department_id.unit_code, 'BM_KTTC')
        wiz = self._staff([self._row('7003', unit='K_KT', khoa='K_KT', bm='BM_LOG')], confirm=False)
        self.assertEqual(wiz.line_ids.action, 'update')
        self.assertIn('Logistics', wiz.line_ids.diff)
        self.assertIn('Kế toán tài chính', wiz.line_ids.diff)
        wiz.action_confirm()
        self.assertEqual(emp.department_id.unit_code, 'BM_LOG')
        log = self.env['edu.hr.audit.log'].search(
            [('employee_id', '=', emp.id), ('field_name', '=', 'department_id')])
        self.assertTrue(log)
        self.assertEqual(log.user_id, self.manager)
        self.assertEqual(log.source, 'import')

    # ------------------------------------------------------------------
    # Trạng thái
    # ------------------------------------------------------------------
    def test_future_status_date_is_error(self):
        future = FROZEN_TODAY.replace(year=FROZEN_TODAY.year + 1).strftime('%d/%m/%Y')
        headers = STAFF_HEADERS + ['Trạng thái nhân sự', 'Ngày hiệu lực trạng thái', 'Lý do trạng thái']
        data = self.xlsx(headers, [self._row('8001') + ['Đã nghỉ việc', future, 'Thôi việc']])
        wiz = self.run_import('staff', data, confirm=False, user=self.admin)
        self.assertEqual(wiz.line_ids.action, 'error')
        self.assertIn('tương lai', wiz.line_ids.message)

    def test_retired_status_and_lookup_after_archive(self):
        headers = STAFF_HEADERS + ['Trạng thái nhân sự', 'Ngày hiệu lực trạng thái', 'Lý do trạng thái']
        data = self.xlsx(headers, [self._row('8002') + ['Đã nghỉ hưu', '01/09/2026', 'Đủ tuổi']])
        self.run_import('staff', data, user=self.admin)
        emp = self.employee('8002')
        self.assertEqual(emp.work_status, 'retired')
        self.assertFalse(emp.active)
        self.assertEqual(emp.departure_reason_id, self.env.ref('hr.departure_retired'))
        again = self.run_import('staff', data, confirm=False, user=self.admin)
        self.assertEqual(again.line_ids.action, 'nochange')

    def test_departure_status_by_excel_needs_admin(self):
        """Nhập Excel cũng là một cửa vào của tiến trình 9.0: người chỉ thuộc nhóm Phụ trách bị báo lỗi ở bước xem trước."""
        headers = STAFF_HEADERS + ['Trạng thái nhân sự', 'Ngày hiệu lực trạng thái', 'Lý do trạng thái']
        data = self.xlsx(headers, [self._row('8003') + ['Đã nghỉ việc', '01/09/2026', 'Thôi việc']])
        wiz = self.run_import('staff', data, confirm=False)
        self.assertEqual(wiz.line_ids.action, 'error')
        self.assertIn('Admin kiêm Phụ trách', wiz.line_ids.message)
        self.assertFalse(self.employee('8003'))
        self.assertEqual(self.run_import('staff', data, confirm=False, user=self.admin).line_ids.action, 'create')

    def test_invalid_status_text(self):
        headers = STAFF_HEADERS + ['Trạng thái nhân sự']
        data = self.xlsx(headers, [self._row('8003') + ['Không rõ']])
        wiz = self.run_import('staff', data, confirm=False)
        self.assertEqual(wiz.line_ids.action, 'error')

    # ------------------------------------------------------------------
    # Mã tự sinh, ngân hàng
    # ------------------------------------------------------------------
    def test_missing_code_is_generated_and_reimport_matches_by_email(self):
        self._staff([self._row('0809')])
        data = self.xlsx(STAFF_HEADERS, [['', 'Chưa Mã', 'chuama@t.vn', 'K_KT', 'K_KT', '', 1, 0]])
        wiz = self.run_import('staff', data, confirm=False)
        self.assertEqual(wiz.line_ids.action, 'create')
        wiz.action_confirm()
        emp = self.env['hr.employee'].search([('work_email', '=', 'chuama@t.vn')])
        self.assertEqual(emp.staff_code, '0810')
        again = self.run_import('staff', data, confirm=False)
        self.assertEqual(again.line_ids.action, 'nochange')

    def test_bank_account(self):
        headers = STAFF_HEADERS + ['Số tài khoản', 'Tên ngân hàng']
        data = self.xlsx(headers, [self._row('8101') + ['0123456789', 'Vietcombank']])
        self.run_import('staff', data)
        emp = self.employee('8101')
        accounts = emp.sudo().bank_account_ids
        self.assertEqual(accounts.mapped('acc_number'), ['0123456789'])
        self.assertEqual(accounts.bank_id.name, 'Vietcombank')
        again = self.run_import('staff', data, confirm=False)
        self.assertEqual(again.line_ids.action, 'nochange')

    def test_header_matching_ignores_accents_and_case(self):
        headers = ['MA NHAN SU', 'ho va ten', 'EMAIL', 'ma don vi', 'giang vien', 'chuyen vien']
        data = self.xlsx(headers, [['8201', 'Không Dấu', 'kd@t.vn', 'K_KT', 1, 0]])
        wiz = self.run_import('staff', data)
        self.assertEqual(wiz.line_ids.action, 'create')
        self.assertTrue(self.employee('8201'))

    # ------------------------------------------------------------------
    # Đợt B: MST bị bỏ qua, chức vụ theo danh mục, CCCD duy nhất
    # ------------------------------------------------------------------
    def test_tax_code_column_is_ignored_with_warning(self):
        headers = STAFF_HEADERS + ['Mã số thuế']
        data = self.xlsx(headers, [self._row('8301') + ['0123456789']])
        wiz = self.run_import('staff', data, confirm=False)
        line = wiz.line_ids
        self.assertEqual(line.action, 'create')
        self.assertIn('Mã số thuế', line.message)
        wiz.action_confirm()
        self.assertFalse(self.employee('8301').sudo().tax_code)
        # Nhập lại cùng file vẫn là "không thay đổi" (MST không tạo khác biệt)
        again = self.run_import('staff', data, confirm=False)
        self.assertEqual(again.line_ids.action, 'nochange')

    def test_position_column_is_warned_and_ignored_since_b1(self):
        """B1/P3: chức vụ quản lý cấp ở Ma trận phân quyền; cột "Chức vụ" chỉ để file cũ còn dùng được: cảnh báo, bỏ qua,
        không lưu vào hồ sơ và không tạo danh mục chức vụ mới."""
        Position = self.env['edu.hr.position']
        before = Position.search_count([('active', 'in', (True, False))])
        data = self.xlsx(STAFF_HEADERS + ['Chức vụ'], [
            self._row('8311') + ['trưởng  KHOA'],
            self._row('8312') + ['Chức vụ mới lạ'],
        ])
        wiz = self.run_import('staff', data, confirm=False)
        lines = {l.key: l for l in wiz.line_ids}
        for code in ('8311', '8312'):
            self.assertEqual(lines[code].action, 'create')
            self.assertIn('Ma trận phân quyền', lines[code].message)
        wiz.action_confirm()
        for code in ('8311', '8312'):
            employee = self.employee(code)
            self.assertTrue(employee)
            self.assertFalse(employee.position_id)
            self.assertFalse(employee.position_title)
        self.assertEqual(Position.search_count([('active', 'in', (True, False))]), before)
        again = self.run_import('staff', data, confirm=False)
        self.assertEqual({l.action for l in again.line_ids}, {'nochange'})

    def test_blank_position_is_valid_in_excel_and_creates_no_catalog_entry(self):
        """Chức vụ để trống là hợp lệ: có cột nhưng ô trống, hoặc không có cột; hồ sơ vẫn lưu, danh mục không thêm dòng."""
        Position = self.env['edu.hr.position']
        before = Position.search_count([('active', 'in', (True, False))])
        wiz = self.run_import('staff', self.xlsx(STAFF_HEADERS + ['Chức vụ'], [
            self._row('8321') + [''],
            self._row('8322') + ['   '],
        ]), confirm=False)
        self.assertEqual({l.key: l.action for l in wiz.line_ids}, {'8321': 'create', '8322': 'create'})
        wiz.action_confirm()
        self.run_import('staff', self.xlsx(STAFF_HEADERS, [self._row('8323')]))        # không có cột Chức vụ
        for code in ('8321', '8322', '8323'):
            employee = self.employee(code)
            self.assertTrue(employee)
            self.assertFalse(employee.position_id)
            self.assertFalse(employee.position_title)
        self.assertEqual(Position.search_count([('active', 'in', (True, False))]), before)

    def test_duplicate_identification_is_row_error(self):
        headers = STAFF_HEADERS + ['CCCD']
        self.run_import('staff', self.xlsx(headers, [self._row('8321') + ['079123123123']]))
        data = self.xlsx(headers, [
            self._row('8322') + ['079123123123'],      # trùng hồ sơ đã có
            self._row('8323') + ['079456456456'],
            self._row('8324') + ['079456456456'],      # trùng dòng trên trong file
        ])
        wiz = self.run_import('staff', data, confirm=True)
        lines = {l.key: l for l in wiz.line_ids}
        self.assertEqual(lines['8322'].action, 'error')
        self.assertIn('CCCD', lines['8322'].message)
        self.assertEqual(lines['8323'].action, 'error')
        self.assertEqual(lines['8324'].action, 'error')
        self.assertFalse(self.employee('8322'))
        self.assertFalse(self.employee('8323'))
