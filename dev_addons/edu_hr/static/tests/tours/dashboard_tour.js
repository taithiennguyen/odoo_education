/** Tour kiểm giao diện dashboard bằng trình duyệt thật (chỉ nạp khi chạy test, bundle web.assets_tests). */
import { registry } from "@web/core/registry";

const ROOT = ".o_edu_hr_dashboard";

function fail(message) {
    throw new Error(message);
}

function mustNotExist(selector, why) {
    return () => {
        if (document.querySelector(selector)) {
            fail(`Không được hiện ${selector}: ${why}`);
        }
    };
}

function mustBeNumber(selector) {
    return () => {
        const element = document.querySelector(selector);
        if (!element || !/^\d+$/.test(element.innerText.trim())) {
            fail(`${selector} phải là một số, đang là: ${element && element.innerText}`);
        }
    };
}

// Phụ trách nhân sự không phải quản trị: không có menu dashboard, vào bằng mục systray.
registry.category("web_tour.tours").add("edu_hr_dashboard_manager", {
    steps: () => [
        { trigger: ".o_edu_hr_dashboard_systray button", content: "Mục Dashboard nhân sự trên thanh trên", run: "click" },
        { trigger: `${ROOT} .o_edu_hr_dash_units`, content: "Bảng nhân sự theo đơn vị" },
        { trigger: `${ROOT} .o_edu_hr_dash_status` },
        { trigger: `${ROOT} .o_edu_hr_dash_movements` },
        { trigger: `${ROOT} .o_edu_hr_dash_rewards` },
        { trigger: `${ROOT} .o_edu_hr_dash_discipline`, content: "Bản toàn trường có kỷ luật" },
        { trigger: `${ROOT} .o_edu_hr_dash_unassigned`, content: "Nhóm Chưa phân đơn vị chỉ BGH/Phụ trách thấy" },
        { trigger: `${ROOT} .o_edu_hr_dash_total_active`, run: mustBeNumber(`${ROOT} .o_edu_hr_dash_total_active`) },
    ],
});

// Trưởng/phó (không phải quản trị): trang mặc định là Không gian nhân sự, dashboard của đơn vị mình.
registry.category("web_tour.tours").add("edu_hr_dashboard_head", {
    steps: () => [
        { trigger: `${ROOT} .o_edu_hr_dash_units`, content: "Dashboard đơn vị hiện ngay trang mặc định" },
        { trigger: `${ROOT} .o_edu_hr_dash_title:contains("Khoa Giao diện G")` },
        { trigger: `${ROOT} .o_edu_hr_dash_rewards` },
        { trigger: `${ROOT} .o_edu_hr_dash_total_active`, run: mustBeNumber(`${ROOT} .o_edu_hr_dash_total_active`) },
        { trigger: ".o_edu_hr_dashboard_systray_root[data-ready='1']", run: mustNotExist(
            `${ROOT} .o_edu_hr_dash_discipline`, "bản đơn vị không có kỷ luật") },
        { trigger: ROOT, run: mustNotExist(`${ROOT} .o_edu_hr_dash_unassigned`, "bản đơn vị không có nhóm chưa phân đơn vị") },
        { trigger: ROOT, run: mustNotExist(`${ROOT} [data-section="discipline"]`, "không có kỷ luật dưới mọi dạng") },
    ],
});

// Thư ký và người thường: không có dashboard, mục systray không hiện.
registry.category("web_tour.tours").add("edu_hr_dashboard_none", {
    steps: () => [
        { trigger: ".o_edu_hr_dashboard_systray_root[data-ready='1']", content: "Máy chủ đã trả lời: không có dashboard" },
        { trigger: ".o_main_navbar", run: mustNotExist(
            ".o_edu_hr_dashboard_systray button", "người này không có dashboard nào") },
        { trigger: ".o_main_navbar", run: mustNotExist(ROOT, "không mở dashboard") },
    ],
});
