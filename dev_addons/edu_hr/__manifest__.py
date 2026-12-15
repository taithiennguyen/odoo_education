{
    "name": "Nhân sự trường (edu_hr)",
    "version": "19.0.2.20.0",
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
    "depends": ["hr", "mail", "auth_signup", "web"],
    "external_dependencies": {"python": ["PyJWT>=2.10.1", "cryptography"]},
    "data": [
        "security/edu_hr_security.xml",
        "security/ir.model.access.csv",
        "data/edu_hr_data.xml",
        "data/edu_hr_vtvl.xml",
        "data/edu_hr_grade_quota.xml",
        "data/edu_hr_quota_params.xml",
        "data/edu_hr_unit_position.xml",
        "data/edu_hr_cron.xml",
        "views/catalog_views.xml",
        "views/vtvl_views.xml",
        "views/grade_quota_views.xml",
        "views/quota_import_views.xml",
        "views/hr_department_views.xml",
        "views/import_wizard_views.xml",
        "views/grant_user_wizard_views.xml",
        "views/hr_employee_views.xml",
        "views/log_views.xml",
        "views/personal_view_views.xml",
        "views/menus.xml",
        "views/scope_grant_views.xml",
        "views/role_assignment_views.xml",
        "views/role_matrix_views.xml",
        "views/process_views.xml",
        "views/departure_views.xml",
        "report/edu_hr_reports.xml",
        "views/hr_employee_report.xml",
        "views/google_login_views.xml",
        "views/res_users_views.xml",
    ],
    "assets": {
        "web.assets_tests": [
            "edu_hr/static/tests/tours/**/*",
        ],
        "edu_hr.assets_google_login": [
            "edu_hr/static/src/scss/google_login.scss",
        ],
        "web.assets_backend": [
            "edu_hr/static/src/css/edu_hr_theme.css",
            "edu_hr/static/src/js/edu_hr_format.js",
            "edu_hr/static/src/js/personal_page.js",
            "edu_hr/static/src/xml/personal_page.xml",
            "edu_hr/static/src/scss/personal_page.scss",
            "edu_hr/static/src/js/dashboard.js",
            "edu_hr/static/src/xml/dashboard.xml",
            "edu_hr/static/src/js/dashboard_systray.js",
            "edu_hr/static/src/xml/dashboard_systray.xml",
            "edu_hr/static/src/js/scoped_profiles.js",
            "edu_hr/static/src/xml/scoped_profiles.xml",
            "edu_hr/static/src/js/organization_chart.js",
            "edu_hr/static/src/xml/organization_chart.xml",
            "edu_hr/static/src/scss/organization_chart.scss",
            "edu_hr/static/src/js/role_matrix.js",
            "edu_hr/static/src/xml/role_matrix.xml",
            "edu_hr/static/src/scss/role_matrix.scss",
        ],
    },
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": True,
}

