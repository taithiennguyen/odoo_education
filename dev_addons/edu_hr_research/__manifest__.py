{
    "name": "Nghiên cứu khoa học - giờ NCKH theo năm học (edu_hr_research)",
    "version": "19.0.1.2.1",
    "category": "Human Resources",
    "summary": "Thống kê giờ nghiên cứu khoa học theo năm học: năm học, nhóm và loại hoạt động, giờ chuẩn",
    "description": """
Module mở rộng của edu_hr (tiến trình 7.0 Quản lý NCKH)
=======================================================
* Giai đoạn 1: danh mục năm học, nhóm hoạt động và loại hoạt động NCKH (giờ chuẩn, cách chia giờ).
* Giai đoạn 2: bản ghi và người tham gia NCKH, tính giờ (4 cách chia), luồng Nháp - Chờ duyệt - Trả lại - Đã duyệt,
  kê khai, nhập hộ, duyệt và điều chỉnh giờ qua tab trên Trang cá nhân.
* Giai đoạn 3: tổng hợp giờ theo năm học (định mức, miễn giảm, kiêm nhiệm, kết quả), khóa năm học và mở khóa kèm lý do,
  thống kê và báo cáo NCKH cho Admin và đơn vị.
* Dữ liệu khởi tạo: 16 nhóm và 103 loại hoạt động theo quy định năm học 2025-2026 (không có dữ liệu cá nhân).
* Không thêm trường lên hr.employee, không có tệp đính kèm.
""",
    "author": "ERP Education",
    "license": "LGPL-3",
    "depends": ["edu_hr"],
    "data": [
        "security/research_security.xml",
        "security/ir.model.access.csv",
        "views/academic_year_views.xml",
        "views/research_catalog_views.xml",
        "views/research_record_views.xml",
        "views/research_summary_views.xml",
        "report/research_reports.xml",
        "views/menus.xml",
        "data/research_activity_data.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "edu_hr_research/static/src/css/research_tab.css",
            "edu_hr_research/static/src/js/research_tab.js",
            "edu_hr_research/static/src/xml/research_tab.xml",
        ],
        "web.assets_tests": [
            "edu_hr_research/static/tests/tours/**/*",
        ],
    },
    "installable": True,
    "application": False,
}
