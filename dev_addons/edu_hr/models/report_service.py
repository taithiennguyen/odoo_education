# -*- coding: utf-8 -*-
"""Báo cáo và sơ yếu lý lịch (Đợt 4).

- `edu.hr.report.service`: dữ liệu tổng hợp cho các báo cáo PDF (đúng nguồn dữ liệu,
  không trùng lặp logic hiển thị).
- Sơ yếu lý lịch: các trường cố định đã thống nhất (WF02). Các trường từ "ảnh ghi chú"
  **chưa xác minh** (O1) – để trống với ghi chú "chưa thống nhất" trong bản in.
"""
from odoo import api, fields, models


class EduHrReportService(models.AbstractModel):
    _name = 'edu.hr.report.service'
    _description = 'Dịch vụ dữ liệu báo cáo nhân sự'

    @api.model
    def get_resume_data(self):
        """Sơ yếu lý lịch của chính người đăng nhập (chỉ đọc, whitelist trường)."""
        emp = self.env['hr.employee']._edu_own_profile().sudo()
        ver = emp.current_version_id
        sex_labels = dict(self.env['hr.version']._fields['sex']._description_selection(
            self.env))
        status_labels = dict(self.env['hr.employee']._fields['work_status']
                             ._description_selection(self.env))
        return {
            'name': emp.name,
            'staff_code': emp.staff_code,
            'civil_servant_no': emp.civil_servant_no,
            'alias_name': emp.alias_name,
            'sex': sex_labels.get(ver.sex, '') if ver else '',
            'birthday': fields.Date.to_string(emp.birthday) if emp.birthday else '',
            'place_of_birth': emp.place_of_birth,
            'native_place': emp.native_place,
            'ethnicity': emp.ethnicity_id.name,
            'religion': emp.religion_id.name,
            'identification_id': ver.identification_id if ver else '',
            'work_email': emp.work_email,
            'work_phone': emp.work_phone,
            'mobile_phone': emp.mobile_phone,
            'contact_address': emp.contact_address,
            'department': emp.department_id.name,
            'faculty': emp.faculty_id.name,
            'job': ver.job_id.name if ver else '',
            'position_title': emp.position_title,
            'degree': emp.degree_id.name,
            'academic_rank': emp.academic_rank_id.name,
            'lecturer_type': emp.lecturer_type_id.name,
            'work_status': status_labels.get(emp.work_status, ''),
            'staff_type': ('Cả hai' if emp.is_lecturer and emp.is_staff
                           else 'Giảng viên' if emp.is_lecturer
                           else 'Chuyên viên' if emp.is_staff else ''),
            'work_history': self.env['edu.hr.work.timeline']._edu_timeline_for(emp),
            'processes': self.env['edu.hr.personal.view']._edu_processes(emp),
        }


class EduHrStaffListReport(models.AbstractModel):
    _name = 'report.edu_hr.report_staff_list'
    _description = 'Dữ liệu báo cáo danh sách nhân sự'

    @api.model
    def _get_report_values(self, docids, data=None):
        employees = self.env['hr.employee'].browse(docids)
        employees._edu_check_private_profile_access()
        return {'doc_ids': employees.ids, 'doc_model': employees._name, 'docs': employees}


class EduHrResumeReport(models.AbstractModel):
    _name = 'report.edu_hr.report_resume'
    _inherit = 'report.edu_hr.report_staff_list'
    _description = 'Dữ liệu báo cáo sơ yếu lý lịch nhân sự'
