{
    "name": "Nhân sự trường (edu_hr)",
    "version": "19.0.2.1.0",
    "category": "Human Resources",
    "summary": "Quản lý hồ sơ nhân sự trường đại học: đơn vị, hồ sơ, trạng thái, nhập Excel, trang cá nhân",
    "description": """
Module Nhân sự cho ERP Education (Đợt 1 + Đợt 2)
=================================================
* Danh mục đơn vị trên hr.department (mã đơn vị, loại đơn vị, nhóm hiển thị, khoa suy ra từ cây).
* Hồ sơ nhân sự trên hr.employee: mã nhân sự, số hiệu công chức, loại nhân sự (Giảng viên / Chuyên viên),
  trạng thái công tác, thông tin cá nhân, chuyên môn.
* Nhập Excel đơn vị và nhân sự có xem trước, kiểm tra, xung đột; nhập lại không tạo trùng.
* Nhật ký thay đổi hồ sơ và lịch sử trạng thái.
* Phân quyền do máy chủ kiểm soát.
* (Đợt 2) Cấp/liên kết tài khoản theo loại nhân sự; Trang cá nhân OWL (Hồ sơ – Quá trình – Bảng lương mẫu)
  có nút chuyển vai trò Giảng viên / Chuyên viên; chặn nhân sự tự sửa hồ sơ qua tài khoản.
""",
    "author": "ERP Education",
    "license": "LGPL-3",
    "depends": ["hr", "mail"],
    "data": [
        "security/edu_hr_security.xml",
        "security/ir.model.access.csv",
        "data/edu_hr_data.xml",
        "views/catalog_views.xml",
        "views/hr_department_views.xml",
        "views/hr_employee_views.xml",
        "views/log_views.xml",
        "views/import_wizard_views.xml",
        "views/grant_user_wizard_views.xml",
        "views/personal_view_views.xml",
        "views/menus.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "edu_hr/static/src/js/personal_page.js",
            "edu_hr/static/src/xml/personal_page.xml",
            "edu_hr/static/src/scss/personal_page.scss",
        ],
    },
    "installable": True,
    "application": True,
}

