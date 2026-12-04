# -*- coding: utf-8 -*-
"""Dịch vụ tổng hợp Quá trình công tác: tại trường (hr.version + kiêm nhiệm
+ điều chuyển) hợp nhất với giai đoạn trước khi vào trường (nhập tay).
Không nhân đôi dữ liệu: phần tại trường luôn dựng từ nguồn gốc.
"""
from odoo import api, fields, models


class EduHrWorkTimeline(models.AbstractModel):
    _name = 'edu.hr.work.timeline'
    _description = 'Tổng hợp quá trình công tác'

    @api.model
    def _edu_versions(self, emp):
        """Giai đoạn tại trường dựng từ hr.version (không nhập lại)."""
        rows = []
        versions = emp.version_ids.filtered('active').sorted('date_version')
        for idx, ver in enumerate(versions):
            start = ver.date_version
            nxt = versions[idx + 1] if idx + 1 < len(versions) else None
            rows.append({
                'type': 'main',
                'date_from': fields.Date.to_string(start) if start else '',
                'date_to': fields.Date.to_string(nxt.date_version) if nxt else '',
                'department': ver.department_id.name or '',
                'job': ver.job_id.name or '',
                'source': 'Hồ sơ công tác (hr.version)',
            })
        return rows

    @api.model
    def _edu_concurrent(self, emp):
        rows = []
        posts = self.env['edu.hr.concurrent.post'].sudo().search(
            [('employee_id', '=', emp.id)], order='date_from')
        for post in posts:
            rows.append({
                'type': 'concurrent',
                'date_from': fields.Date.to_string(post.date_from) if post.date_from else '',
                'date_to': fields.Date.to_string(post.date_to) if post.date_to else '',
                'department': post.department_id.name or '',
                'job': post.job_id.name or post.position_title or '',
                'source': 'Kiêm nhiệm',
                'state': post.state or '',
            })
        return rows

    @api.model
    def _edu_prior(self, emp):
        rows = []
        history = self.env['edu.hr.work.history'].sudo().search(
            [('employee_id', '=', emp.id)], order='date_from desc')
        for item in history:
            rows.append({
                'type': 'prior',
                'date_from': fields.Date.to_string(item.date_from) if item.date_from else '',
                'date_to': fields.Date.to_string(item.date_to) if item.date_to else '',
                'department': '',
                'job': item.content or '',
                'source': 'Trước khi vào trường (nhập tay)',
            })
        return rows

    @api.model
    def get_work_timeline(self):
        """Trả danh sách giai đoạn, phân biệt công tác chính / kiêm nhiệm / trước đó."""
        employee = self.env['hr.employee']._edu_own_profile()
        return self._edu_timeline_for(employee)

    @api.model
    def _edu_timeline_for(self, emp):
        """Timeline của một hồ sơ cụ thể (dùng cho báo cáo của người phụ trách)."""
        emp = emp.sudo()
        rows = self._edu_prior(emp) + self._edu_versions(emp) + self._edu_concurrent(emp)
        labels = {
            'prior': 'Trước khi vào trường',
            'main': 'Công tác chính',
            'concurrent': 'Kiêm nhiệm',
        }
        for row in rows:
            row['label'] = labels[row['type']]
        return rows
