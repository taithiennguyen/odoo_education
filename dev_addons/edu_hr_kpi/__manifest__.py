{
    "name": "Đánh giá KPIs theo năm học (edu_hr_kpi)",
    "version": "19.0.1.3.0",
    "category": "Human Resources",
    "summary": "Bộ tiêu chí KPI, trọng số, chỉ tiêu và thang xếp loại cho Giảng viên và Chuyên viên",
    "description": """
Module mở rộng của edu_hr_research (tiến trình 8.0 Đánh giá KPIs)
=================================================================
* Giai đoạn 4 (khung): bộ tiêu chí cho từng nhóm (Giảng viên, Chuyên viên), tiêu chí có trọng số và chỉ tiêu,
  thang xếp loại; ban hành khi tổng trọng số bằng 100.
* Giai đoạn 5: kỳ đánh giá (mỗi năm học một kỳ), phiếu và dòng phiếu, tự đánh giá, đơn vị đánh giá, kéo giờ NCKH đã
  duyệt, khóa kỳ và chụp số liệu; dịch vụ RPC có kiểm vai theo phạm vi đơn vị.
* Giai đoạn 6a: tab KPIs trên Trang cá nhân (tự đánh giá và gửi, đơn vị đánh giá theo phạm vi) và báo cáo KPI theo vai;
  Hiệu trưởng/Phó Hiệu trưởng chỉ thấy số liệu tổng hợp. Dashboard làm ở giai đoạn 6b.
* Không thêm trường lên hr.employee, không có tệp đính kèm, không có bộ tiêu chí minh họa.
""",
    "author": "ERP Education",
    "license": "LGPL-3",
    "depends": ["edu_hr_research"],
    "data": [
        "security/kpi_security.xml",
        "security/ir.model.access.csv",
        "views/kpi_template_views.xml",
        "views/kpi_period_views.xml",
        "views/kpi_sheet_views.xml",
        "views/menus.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "edu_hr_kpi/static/src/css/kpi_tab.css",
            "edu_hr_kpi/static/src/js/kpi_tab.js",
            "edu_hr_kpi/static/src/xml/kpi_tab.xml",
        ],
        "web.assets_tests": [
            "edu_hr_kpi/static/tests/tours/**/*",
        ],
    },
    "installable": True,
    "application": False,
}
