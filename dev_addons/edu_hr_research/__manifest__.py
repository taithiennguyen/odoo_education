{
    "name": "Nghiên cứu khoa học - giờ NCKH theo năm học (edu_hr_research)",
    "version": "19.0.1.0.0",
    "category": "Human Resources",
    "summary": "Thống kê giờ nghiên cứu khoa học theo năm học: năm học, nhóm và loại hoạt động, giờ chuẩn",
    "description": """
Module mở rộng của edu_hr (tiến trình 7.0 Quản lý NCKH)
=======================================================
* Giai đoạn 1: danh mục năm học, nhóm hoạt động và loại hoạt động NCKH (giờ chuẩn, cách chia giờ).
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
        "views/menus.xml",
        "data/research_activity_data.xml",
    ],
    "installable": True,
    "application": False,
}
