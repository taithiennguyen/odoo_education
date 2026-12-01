{
    "name": "Cầu nối Nhân sự - OpenEduCat (edu_hr_openeducat)",
    "version": "19.0.1.0.0",
    "category": "Human Resources",
    "summary": "Liên kết edu_hr với OpenEduCat: ánh xạ đơn vị và giảng viên",
    "description": """
Module cầu nối edu_hr ↔ OpenEduCat
==================================
* Bảng ánh xạ op.department ↔ hr.department (tạo theo mã, không đồng bộ tự động).
* Liên kết giảng viên OpenEduCat ↔ hồ sơ nhân sự qua op.faculty.emp_id (1–1).
* KHÔNG khai báo trường tham chiếu OpenEduCat trong edu_hr.
""",
    "author": "ERP Education",
    "license": "LGPL-3",
    "depends": ["edu_hr", "openeducat_core"],
    "data": [
        "security/ir.model.access.csv",
        "views/bridge_views.xml",
    ],
    "installable": True,
    "application": False,
}
