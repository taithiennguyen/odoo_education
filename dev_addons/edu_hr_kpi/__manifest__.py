{
    "name": "Đánh giá KPIs theo năm học (edu_hr_kpi)",
    "version": "19.0.1.0.0",
    "category": "Human Resources",
    "summary": "Bộ tiêu chí KPI, trọng số, chỉ tiêu và thang xếp loại cho Giảng viên và Chuyên viên",
    "description": """
Module mở rộng của edu_hr_research (tiến trình 8.0 Đánh giá KPIs)
=================================================================
* Giai đoạn 4 (khung): bộ tiêu chí cho từng nhóm (Giảng viên, Chuyên viên), tiêu chí có trọng số và chỉ tiêu,
  thang xếp loại; ban hành khi tổng trọng số bằng 100.
* Kỳ đánh giá, phiếu KPI, tính điểm, quy trình tự đánh giá - đơn vị đánh giá - khóa kỳ làm ở các giai đoạn sau.
* Không thêm trường lên hr.employee, không có tệp đính kèm, không có bộ tiêu chí minh họa.
""",
    "author": "ERP Education",
    "license": "LGPL-3",
    "depends": ["edu_hr_research"],
    "data": [
        "security/kpi_security.xml",
        "security/ir.model.access.csv",
        "views/kpi_template_views.xml",
        "views/menus.xml",
    ],
    "installable": True,
    "application": False,
}
