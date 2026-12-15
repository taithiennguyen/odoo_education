/** Tour kiểm giao diện dashboard bằng trình duyệt thật (chỉ nạp khi chạy test, bundle web.assets_tests).
 * Đợt U: bố cục thẻ số liệu + kỳ tự cập nhật + 4 tab; bản Trưởng/phó không có khóa hay chữ liên quan kỷ luật. */
import { registry } from "@web/core/registry";

const ROOT = ".o_edu_hr_dashboard";
const FORBIDDEN = /kỷ luật|ky luat|discipline|khiển trách/i;
const DMY = /^\d{2}\/\d{2}\/\d{4}$/;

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

function check(condition, message) {
    return () => {
        if (!condition()) {
            fail(message);
        }
    };
}

function choose(selector, value) {
    return () => {
        const select = document.querySelector(selector);
        if (!select) {
            fail(`Không thấy ${selector}`);
        }
        select.value = value;
        select.dispatchEvent(new Event("change", { bubbles: true }));
    };
}

function tab(name) {
    return { trigger: `${ROOT} .eh-tab[data-tab="${name}"]`, content: `Tab ${name}`, run: "click" };
}

const ORANGE = "rgb(255, 79, 0)";
const DARK = "rgb(26, 26, 26)";

/** Nút hành động chính: cam đặc #ff4f00, chữ tối #1a1a1a, cỡ chữ 16px. */
const isOrangeButton = (selector) =>
    check(() => {
        const element = document.querySelector(selector);
        const css = element && getComputedStyle(element);
        return css && css.backgroundColor === ORANGE && css.color === DARK && css.fontSize === "16px";
    }, `${selector} phải là nút cam #ff4f00, chữ #1a1a1a, 16px`);

const noForbiddenText = (why) => ({
    trigger: ROOT,
    content: why,
    run: () => {
        const root = document.querySelector(ROOT);
        const html = root.outerHTML;
        if (FORBIDDEN.test(root.innerText) || FORBIDDEN.test(html) || /show_discipline/.test(html)) {
            fail(`${why}: giao diện còn chữ liên quan kỷ luật`);
        }
    },
});

// Phụ trách nhân sự không phải quản trị: không có menu dashboard, vào bằng mục systray.
registry.category("web_tour.tours").add("edu_hr_dashboard_manager", {
    steps: () => [
        { trigger: ".o_edu_hr_dashboard_systray button", content: "Mục Dashboard nhân sự trên thanh trên", run: "click" },
        { trigger: `${ROOT}.eh`, content: "Gốc dashboard mang lớp riêng của edu_hr" },
        { trigger: `${ROOT} .o_edu_hr_dash_totals .eh-kpi`, content: "Thẻ số liệu" },
        {
            trigger: `${ROOT} .o_edu_hr_dash_title`,
            content: "Chỉ một tiêu đề, không lặp",
            run: check(
                () =>
                    document.querySelectorAll(`${ROOT} .o_edu_hr_dash_title`).length === 1 &&
                    !document.querySelector(`${ROOT} h1, ${ROOT} h2`),
                "Dashboard phải có đúng một tiêu đề và không tự thêm h1/h2"
            ),
        },
        { trigger: `${ROOT} .o_edu_hr_dash_total_active`, run: mustBeNumber(`${ROOT} .o_edu_hr_dash_total_active`) },
        { trigger: `${ROOT} .o_edu_hr_dash_unassigned`, content: "Nhóm Chưa phân đơn vị chỉ BGH/Phụ trách thấy" },
        {
            trigger: `#edu_hr_dash_period`,
            content: "Mặc định 30 ngày gần nhất, chưa có ô Năm/Quý",
            run: check(
                () =>
                    document.querySelector("#edu_hr_dash_period").value === "last30" &&
                    !document.querySelector("#edu_hr_dash_qyear, #edu_hr_dash_year, #edu_hr_dash_quarter") &&
                    !document.querySelector(`${ROOT} .o_edu_hr_dash_period button[type="submit"]`),
                "Kỳ mặc định phải là 30 ngày gần nhất, không có nút Xem, không có ô Năm/Quý"
            ),
        },
        // --- Tab Tổng quan
        { trigger: `${ROOT} .eh-tab-active[data-tab="overview"]`, content: "Tab đầu là Tổng quan" },
        { trigger: `${ROOT} .o_edu_hr_dash_units .eh-bar-fill`, content: "Đơn vị vẽ bằng thanh ngang" },
        { trigger: `${ROOT} .o_edu_hr_dash_status .eh-bar-fill` },
        // --- Kỳ tự cập nhật
        { trigger: "#edu_hr_dash_period", run: choose("#edu_hr_dash_period", "quarter") },
        { trigger: "#edu_hr_dash_qyear", content: "Chọn theo quý: hiện ô Năm và Quý" },
        { trigger: "#edu_hr_dash_quarter" },
        { trigger: `${ROOT} .o_edu_hr_dash_period_label:contains("Quý")`, content: "Tự cập nhật, không cần bấm nút" },
        { trigger: "#edu_hr_dash_period", run: choose("#edu_hr_dash_period", "year") },
        { trigger: "#edu_hr_dash_year", content: "Chọn theo năm: chỉ ô Năm" },
        {
            trigger: `${ROOT} .o_edu_hr_dash_period_label:contains("Năm")`,
            run: check(() => !document.querySelector("#edu_hr_dash_quarter, #edu_hr_dash_qyear"), "Theo năm không có ô Quý"),
        },
        { trigger: "#edu_hr_dash_period", run: choose("#edu_hr_dash_period", "last30") },
        { trigger: `${ROOT} .o_edu_hr_dash_period_label:contains("30 ngày gần nhất")` },
        {
            trigger: `${ROOT}:not(.eh-enter)`,
            content: "Đổi kỳ không phát lại hoạt ảnh vào trang",
            run: check(
                () => !document.querySelector(`${ROOT}.eh-enter`) && !document.querySelector(`${ROOT} .eh-skel`),
                "Sau khi tải xong không còn lớp hoạt ảnh vào trang và khung xương"
            ),
        },
        // --- Tab Biến động
        tab("movements"),
        { trigger: `${ROOT} .o_edu_hr_dash_movements`, content: "Biến động" },
        {
            trigger: `${ROOT} .o_edu_hr_dash_movements`,
            run: check(() => {
                const cells = [...document.querySelectorAll(`${ROOT} .o_edu_hr_dash_movements tbody tr td:first-child`)]
                    .filter((cell) => !cell.hasAttribute("colspan"));
                return cells.every((cell) => DMY.test(cell.innerText.trim()));
            }, "Ngày biến động phải dạng dd/mm/yyyy"),
        },
        // --- Tab Khen thưởng & Kỷ luật (bản toàn trường)
        {
            trigger: `${ROOT} .eh-tab[data-tab="decisions"]:contains("Khen thưởng & Kỷ luật")`,
            content: "Tên tab bản toàn trường",
            run: "click",
        },
        { trigger: `${ROOT} .o_edu_hr_dash_rewards`, content: "Khen thưởng" },
        { trigger: `${ROOT} [data-decision="discipline"]`, content: "Chuyển sang Kỷ luật", run: "click" },
        { trigger: `${ROOT} .o_edu_hr_dash_discipline`, content: "Bản toàn trường có kỷ luật" },
        { trigger: `${ROOT} .o_edu_hr_dash_discipline select[aria-label="Lọc theo đơn vị"]`, content: "Kỷ luật có lọc theo đơn vị" },
        { trigger: `${ROOT} .o_edu_hr_dash_discipline button[type="submit"]`, content: "Nút Lọc là nút cam",
          run: isOrangeButton(`${ROOT} .o_edu_hr_dash_discipline button[type="submit"]`) },
        {
            trigger: `${ROOT} .o_edu_hr_dash_discipline tbody tr td:first-child`,
            run: check(() => {
                const cell = document.querySelector(`${ROOT} .o_edu_hr_dash_discipline tbody tr td:first-child`);
                return DMY.test(cell.innerText.trim());
            }, "Ngày kỷ luật phải dạng dd/mm/yyyy"),
        },
        // --- Tab Danh sách nhân sự
        tab("people"),
        { trigger: `${ROOT} .o_edu_hr_dash_people`, content: "Danh sách nhân sự nằm trong tab, không dính dưới dashboard" },
        { trigger: `${ROOT} .o_edu_hr_dash_open_profiles`, content: "Phụ trách mở danh sách hồ sơ ở màn quản trị",
          run: isOrangeButton(`${ROOT} .o_edu_hr_dash_open_profiles`) },
    ],
});

// Trưởng/phó (không phải quản trị): trang mặc định là Không gian nhân sự, dashboard của đơn vị mình.
registry.category("web_tour.tours").add("edu_hr_dashboard_head", {
    steps: () => [
        { trigger: `${ROOT}.eh .o_edu_hr_dash_units`, content: "Dashboard đơn vị hiện ngay trang mặc định" },
        { trigger: `${ROOT} .o_edu_hr_dash_title:contains("Khoa Giao diện G")` },
        { trigger: `${ROOT} .o_edu_hr_dash_total_active`, run: mustBeNumber(`${ROOT} .o_edu_hr_dash_total_active`) },
        { trigger: ".o_edu_hr_dashboard_systray_root[data-ready='1']", run: mustNotExist(
            `${ROOT} .o_edu_hr_dash_discipline`, "bản đơn vị không có kỷ luật") },
        { trigger: ROOT, run: mustNotExist(`${ROOT} .o_edu_hr_dash_unassigned`, "bản đơn vị không có nhóm chưa phân đơn vị") },
        { trigger: ROOT, run: mustNotExist(`${ROOT} .eh-tab[data-tab="vtvl"]`, "tab VTVL và bậc chỉ dành cho Admin kiêm Phụ trách") },
        { trigger: ROOT, run: mustNotExist(`${ROOT} [data-section="discipline"]`, "không có kỷ luật dưới mọi dạng") },
        { trigger: ROOT, run: mustNotExist(`${ROOT} [data-decision]`, "bản đơn vị không có nút chuyển Khen thưởng/Kỷ luật") },
        noForbiddenText("Tab Tổng quan"),
        tab("movements"),
        { trigger: `${ROOT} .o_edu_hr_dash_movements` },
        noForbiddenText("Tab Biến động"),
        {
            trigger: `${ROOT} .eh-tab[data-tab="decisions"]`,
            content: "Tab chỉ có Khen thưởng",
            run: check(
                () => document.querySelector(`${ROOT} .eh-tab[data-tab="decisions"]`).innerText.trim() === "Khen thưởng",
                "Tên tab bản Trưởng/phó phải đúng là Khen thưởng"
            ),
        },
        tab("decisions"),
        { trigger: `${ROOT} .o_edu_hr_dash_rewards` },
        noForbiddenText("Tab Khen thưởng"),
        tab("people"),
        { trigger: `${ROOT} .o_edu_hr_dash_people table`, content: "Danh sách nhân sự theo đơn vị" },
        { trigger: `${ROOT} .o_edu_hr_dash_people td:contains("NS UI 1")` },
        { trigger: `${ROOT} .o_edu_hr_dash_people button[type="submit"]`, content: "Nút Tìm kiếm là nút cam",
          run: isOrangeButton(`${ROOT} .o_edu_hr_dash_people button[type="submit"]`) },
        noForbiddenText("Tab Danh sách nhân sự"),
    ],
});

// Thư ký: không có dashboard (mục systray không hiện, khung dashboard không dựng) nhưng vẫn có danh sách hồ sơ của khoa.
registry.category("web_tour.tours").add("edu_hr_secretary_list", {
    steps: () => [
        { trigger: ".o_edu_hr_people_only table", content: "Thư ký thấy danh sách hồ sơ, không qua khung dashboard" },
        { trigger: ".o_edu_hr_people_only td:contains(\"NS UI 1\")" },
        { trigger: ".o_edu_hr_dashboard_systray_root[data-ready='1']", run: mustNotExist(
            ROOT, "thư ký không có khung dashboard (cũng không hiện lỗi từ chối)") },
        { trigger: ".o_main_navbar", run: mustNotExist(
            ".o_edu_hr_dashboard_systray button", "thư ký không có mục dashboard") },
    ],
});

// Người thường: không có dashboard, mục systray không hiện.
registry.category("web_tour.tours").add("edu_hr_dashboard_none", {
    steps: () => [
        { trigger: ".o_edu_hr_dashboard_systray_root[data-ready='1']", content: "Máy chủ đã trả lời: không có dashboard" },
        { trigger: ".o_main_navbar", run: mustNotExist(
            ".o_edu_hr_dashboard_systray button", "người này không có dashboard nào") },
        { trigger: ".o_main_navbar", run: mustNotExist(ROOT, "không mở dashboard") },
    ],
});

// A7: tab "VTVL và bậc" của Admin kiêm Phụ trách (thống kê, bộ lọc, so với tỷ lệ bậc).
const cellsOf = (selector) => [...document.querySelectorAll(selector)];
registry.category("web_tour.tours").add("edu_hr_dashboard_vtvl", {
    steps: () => [
        { trigger: ".o_edu_hr_dashboard_systray button", content: "Mở dashboard", run: "click" },
        { trigger: `${ROOT}.eh`, content: "Gốc dashboard" },
        tab("vtvl"),
        { trigger: `${ROOT} [data-hook="vtvl-identified"] [data-k="total"]`, content: "Thẻ đã/chưa xác định VTVL",
          run: mustBeNumber(`${ROOT} [data-hook="vtvl-identified"] [data-k="total"]`) },
        {
            trigger: `${ROOT} [data-hook="vtvl-groups"] tr[data-group="QL"]`,
            content: "Theo nhóm: QL, CM, HT và dòng tổng, số người tách khỏi số lượt vị trí",
            run: check(() => ["QL", "CM", "HT", "all"].every((group) =>
                document.querySelector(`${ROOT} [data-hook="vtvl-groups"] tr[data-group="${group}"] [data-k="positions"]`)),
                "Thiếu nhóm hoặc cột số lượt vị trí"),
        },
        { trigger: `${ROOT} [data-hook="vtvl-codes"] tr[data-code="CM76"]`, content: "Có dòng CM76 trong thống kê theo mã" },
        {
            trigger: `${ROOT} [data-hook="vtvl-quota"] tr[data-code="HT50"][data-level="4"][data-status="over"] .eh-badge--stop:contains("VƯỢT CHỈ TIÊU")`,
            content: "HT50 bậc 4 vượt chỉ tiêu: nhãn đỏ",
        },
        { trigger: `${ROOT} [data-hook="vtvl-apply"]`, content: "Nút Xem là nút cam", run: isOrangeButton(`${ROOT} [data-hook="vtvl-apply"]`) },
        { trigger: "#edu_hr_vtvl_code", content: "Lọc theo VTVL CM76", run: () => {
            const select = document.querySelector("#edu_hr_vtvl_code");
            const option = [...select.options].find((item) => item.textContent.startsWith("CM76"));
            select.value = option.value;
            select.dispatchEvent(new Event("change", { bubbles: true }));
        } },
        { trigger: `${ROOT} [data-hook="vtvl-apply"]`, run: "click" },
        {
            trigger: `${ROOT} [data-hook="vtvl-quota"] tbody:not(:has(tr[data-code]:not([data-code="CM76"]))) tr[data-code="CM76"]`,
            content: "Sau lọc (đợi tải lại xong) chỉ còn CM76 ở bảng theo mã và bảng tỷ lệ",
            run: check(() => {
                const codes = new Set(cellsOf(`${ROOT} [data-hook="vtvl-codes"] tr[data-code]`).map((row) => row.dataset.code));
                const quota = new Set(cellsOf(`${ROOT} [data-hook="vtvl-quota"] tr[data-code]`).map((row) => row.dataset.code));
                return codes.size === 1 && codes.has("CM76") && quota.size === 1 && quota.has("CM76");
            }, "Lọc VTVL phải giới hạn cả hai bảng"),
        },
    ],
});
