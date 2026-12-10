"""Nền cho test kỳ và phiếu KPI (GĐ5): dùng lại hai khoa, bộ môn, tài khoản theo vai và bộ dựng bản ghi NCKH."""
from datetime import date

from odoo import Command

from odoo.addons.edu_hr_research.tests.record_common import RecordCase

GROUP_LABELS = {'lecturer': 'Giảng viên', 'staff': 'Chuyên viên'}


class SheetCase(RecordCase):
    """Bộ tiêu chí Giảng viên (3 tiêu chí: số lượng, giờ NCKH, đạt/không đạt) và Chuyên viên, kỳ KPI nháp cho năm 2026-2027."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Template = cls.env['edu.hr.kpi.template'].with_user(cls.admin)
        cls.Period = cls.env['edu.hr.kpi.period'].with_user(cls.admin)
        cls.Sheet = cls.env['edu.hr.kpi.sheet']
        cls.kpi = cls.env['edu.hr.kpi.service']
        cls.template_lecturer = cls._template('KPI Giảng viên thử', 'lecturer', [
            ('GD', 'Hướng dẫn đề tài', 40, 'count', 2.0, 'manual'),
            ('NCKH', 'Giờ NCKH', 40, 'hours', 600.0, 'research_hours'),
            ('KL', 'Chấp hành quy chế', 20, 'pass_fail', 0.0, 'manual')], bands=True)
        cls.template_staff = cls._template('KPI Chuyên viên thử', 'staff', [
            ('HT', 'Hoàn thành nhiệm vụ', 70, 'percent', 100.0, 'manual'),
            ('KL', 'Chấp hành quy chế', 30, 'pass_fail', 0.0, 'manual')], bands=False)
        cls.template_lecturer.action_publish()
        cls.template_staff.action_publish()
        cls.period = cls.Period.create({'year_id': cls.year.id, 'name': 'Kỳ KPI thử'})
        # Người có cả hai nhóm, người Tạm nghỉ và người đã lưu trữ để thử các quy tắc sinh phiếu.
        cls.emp_both = cls.env['hr.employee'].create({
            'name': 'NS Cả hai', 'staff_code': 'K-BOTH', 'is_lecturer': True, 'is_staff': True,
            'department_id': cls.subject_a.id})
        cls.emp_leave = cls.env['hr.employee'].create({
            'name': 'NS Tạm nghỉ', 'staff_code': 'K-LEAVE', 'is_lecturer': True, 'department_id': cls.subject_a.id})
        cls.emp_leave.with_user(cls.admin).write({'work_status': 'on_leave'})
        # Người giữ vai quản lý cũng là nhân sự (có hồ sơ): Trưởng khoa A và Phó bộ môn A1 (phiếu của họ chỉ Admin đánh giá).
        cls.emp_head_a = cls.env['hr.employee'].create({
            'name': 'Trưởng khoa A', 'staff_code': 'K-HA', 'is_lecturer': True, 'department_id': cls.faculty_a.id})
        cls.emp_head_a.user_id = cls.head_a
        cls.emp_dep = cls.env['hr.employee'].create({
            'name': 'Phó bộ môn A1', 'staff_code': 'K-DA', 'is_lecturer': True, 'department_id': cls.subject_a.id})
        cls.emp_dep.user_id = cls.deputy_sa
        cls.fixture = cls.emp_head_a | cls.emp_dep | cls.emp_a | cls.emp_a2 | cls.emp_b | cls.emp_c | cls.emp_fac_a | cls.emp_both | cls.emp_leave

    @classmethod
    def _year(cls, start_year, **vals):
        """Năm học thử xa trong tương lai (không đụng dữ liệu khác)."""
        return cls.Year.create(dict({
            'name': '%s-%s' % (start_year, start_year + 1), 'date_start': date(start_year, 8, 22),
            'date_end': date(start_year + 1, 7, 15)}, **vals))

    @classmethod
    def _template(cls, name, group, rows, bands=False):
        bands_cmd = [Command.create({'name': label, 'score_from': low, 'score_to': high})
                     for label, low, high in (('Xuất sắc', 90, 100), ('Tốt', 80, 89.99), ('Đạt', 50, 79.99),
                                              ('Chưa đạt', 0, 49.99))] if bands else []
        return cls.Template.create({
            'name': name, 'staff_group': group, 'band_ids': bands_cmd,
            'criterion_ids': [Command.create({
                'code': code, 'name': title, 'weight': weight, 'measure': measure, 'target': target, 'source': source,
                'uom': '', 'sequence': 10 * index}) for index, (code, title, weight, measure, target, source)
                in enumerate(rows, 1)]})

    # ---------------------------------------------------------------- tiện ích
    def open_period(self):
        self.period.action_open()
        return self.period

    def sheet_of(self, employee, group='lecturer', period=None):
        return self.Sheet.with_user(self.admin).search([
            ('period_id', '=', (period or self.period).id), ('employee_id', '=', employee.id), ('staff_group', '=', group)])

    def line(self, sheet, code):
        return sheet.line_ids.filtered(lambda line: line.code == code)

    def approve_hours(self, employee, hours_activity=None, year=None, **extra):
        """Một bản ghi NCKH đã duyệt, `employee` vai chính duy nhất: act_main H=800 → 800 giờ."""
        record = self.make_record(activity=hours_activity or self.act_main, declarant=employee,
                                  parts=[(employee, 'main')], year=year, **extra)
        record.action_submit()
        record.action_approve()
        return record

    def call_kpi(self, user, method, *args, **kwargs):
        return getattr(self.kpi.with_user(user), method)(*args, **kwargs)

    def values(self, sheet_detail, **by_code):
        """[{line_id, value}] cho các dòng nhập tay theo mã tiêu chí."""
        by_id = {line['code']: line['id'] for line in sheet_detail['lines']}
        return [{'line_id': by_id[code], 'value': value} for code, value in by_code.items()]

    def submit_flow(self, user, employee, group='lecturer', **by_code):
        """Chủ phiếu nhập kết quả tự khai rồi gửi."""
        sheet = self.sheet_of(employee, group)
        detail = self.call_kpi(user, 'get_sheet', sheet.id)
        self.call_kpi(user, 'save_self', sheet.id, self.values(detail, **by_code))
        return self.call_kpi(user, 'submit_sheet', sheet.id)

    @staticmethod
    def day(year, month, day_):
        return date(year, month, day_)
