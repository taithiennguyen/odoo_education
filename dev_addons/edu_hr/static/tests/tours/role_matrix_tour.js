/** Tour kiểm Dashboard ma trận vai trò (B2) bằng trình duyệt thật. Chỉ nạp khi chạy test (bundle web.assets_tests). */
import { registry } from "@web/core/registry";

const ROOT = ".edu_hr_matrix";
const GRID = `${ROOT} [data-hook="grid"]`;

function fail(message) {
    throw new Error(message);
}

function check(condition, message) {
    return () => {
        if (!condition()) {
            fail(typeof message === "function" ? message() : message);
        }
    };
}

function rows() {
    return [...document.querySelectorAll(`${GRID} tbody tr.edu_hr_matrix_row`)];
}

function names() {
    return rows().map((row) => row.querySelector("th.edu_hr_matrix_name .edu_hr_matrix_link").innerText.trim());
}

function typeInto(selector, value) {
    return () => {
        const input = document.querySelector(selector);
        if (!input) {
            fail(`Không thấy ${selector}`);
        }
        input.value = value;
        input.dispatchEvent(new Event("input", { bubbles: true }));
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

function waitNames(expected, message) {
    return {
        trigger: `${GRID} tbody:has(tr.edu_hr_matrix_row)`,
        content: message,
        run: check(
            () => JSON.stringify(names()) === JSON.stringify(expected),
            () => `${message}: đang là ${JSON.stringify(names())}`,
        ),
    };
}

registry.category("web_tour.tours").add("edu_hr_role_matrix_grid", {
    steps: () => [
        { trigger: `${GRID} thead`, content: "Lưới ma trận hiện ra" },
        {
            trigger: `${GRID} thead tr:nth-child(2) th.edu_hr_matrix_role_head`,
            content: "Đủ 9 cột vai",
            run: check(
                () => document.querySelectorAll(`${GRID} thead th.edu_hr_matrix_role_head`).length === 9,
                "Phải có 9 cột vai",
            ),
        },
        { trigger: `${ROOT} [data-hook="query"]`, content: "Tìm theo tên", run: typeInto(`${ROOT} [data-hook="query"]`, "Tour B2") },
        { trigger: `${ROOT} [data-hook="total"]:contains("4 nhân sự")`, content: "Có 4 người tên Tour B2" },
        waitNames(["Tour B2 An", "Tour B2 Bình", "Tour B2 Chi", "Tour B2 Dũng"], "Bốn hàng theo tên"),
        {
            trigger: `${GRID} tr[data-employee] [data-column="head_unit"] .edu_hr_matrix_chip strong:contains("Trưởng khoa · QL31")`,
            content: "Chip chức danh kèm mã QL",
        },
        {
            trigger: `${ROOT} [data-hook="role"]`,
            content: "Lọc: chưa có vai quản lý",
            run: choose(`${ROOT} [data-hook="role"]`, "none"),
        },
        waitNames(["Tour B2 Chi", "Tour B2 Dũng"], "Chỉ những người chưa có vai quản lý"),
        {
            trigger: `${ROOT} [data-hook="role"]`,
            content: "Lọc: Trưởng đơn vị",
            run: choose(`${ROOT} [data-hook="role"]`, "head_unit"),
        },
        waitNames(["Tour B2 An"], "Chỉ Trưởng đơn vị"),
        {
            trigger: `${ROOT} [data-hook="role"]`,
            content: "Bỏ lọc vai",
            run: choose(`${ROOT} [data-hook="role"]`, ""),
        },
        {
            trigger: `${ROOT} [data-hook="group"]`,
            content: "Nhóm theo đơn vị",
            run: "click",
        },
        {
            trigger: `${GRID} tr.edu_hr_matrix_group`,
            content: "Có tiêu đề nhóm đơn vị",
            run: check(() => document.querySelectorAll(`${GRID} tr.edu_hr_matrix_group`).length >= 2, "Phải có ≥ 2 nhóm"),
        },
        { trigger: `${ROOT} [data-hook="positions"]`, content: "Xem chức danh quản lý", run: "click" },
        {
            trigger: `${ROOT} .edu_hr_matrix_positions tbody tr`,
            content: "Danh sách 22 chức danh + Thư ký khoa",
            run: check(
                () => document.querySelectorAll(`${ROOT} .edu_hr_matrix_positions tbody tr`).length === 23,
                () => `Phải có 23 dòng, đang có ${document.querySelectorAll(`${ROOT} .edu_hr_matrix_positions tbody tr`).length}`,
            ),
        },
    ],
});

registry.category("web_tour.tours").add("edu_hr_role_matrix_paging", {
    steps: () => [
        { trigger: `${ROOT} [data-hook="query"]`, content: "Tìm theo tên", run: typeInto(`${ROOT} [data-hook="query"]`, "Trang B2") },
        { trigger: `${ROOT} [data-hook="total"]:contains("30 nhân sự")`, content: "30 người" },
        {
            trigger: `${ROOT} [data-hook="limit"]`,
            content: "25 dòng một trang",
            run: choose(`${ROOT} [data-hook="limit"]`, "25"),
        },
        { trigger: `${ROOT} [data-hook="total"]:contains("trang 1/2")`, content: "Hai trang" },
        {
            trigger: `${GRID} tbody:has(tr.edu_hr_matrix_row)`,
            content: "Trang 1 có 25 dòng",
            run: check(() => rows().length === 25, () => `Trang 1 phải có 25 dòng, đang có ${rows().length}`),
        },
        { trigger: `${ROOT} [data-hook="total"]:contains("trang 1/2")`, content: "Trang 1/2" },
        { trigger: `${ROOT} [data-hook="next"]:not(:disabled)`, content: "Sang trang sau", run: "click" },
        { trigger: `${ROOT} [data-hook="total"]:contains("trang 2/2")`, content: "Trang 2/2" },
        {
            trigger: `${GRID} tbody:has(tr.edu_hr_matrix_row)`,
            content: "Trang 2 có 5 dòng",
            run: check(() => rows().length === 5, () => `Trang 2 phải có 5 dòng, đang có ${rows().length}`),
        },
        { trigger: `${ROOT} [data-hook="next"]:disabled`, content: "Hết trang: nút Trang sau bị khóa" },
        { trigger: `${ROOT} [data-hook="prev"]:not(:disabled)`, content: "Quay lại", run: "click" },
        { trigger: `${ROOT} [data-hook="total"]:contains("trang 1/2")`, content: "Về trang 1" },
    ],
});

registry.category("web_tour.tours").add("edu_hr_role_matrix_denied", {
    steps: () => [
        { trigger: `${ROOT} .alert-danger`, content: "Người không phải Admin kiêm Phụ trách bị từ chối" },
        {
            trigger: `${ROOT}`,
            content: "Không có lưới",
            run: check(() => !document.querySelector(`${ROOT} [data-hook="grid"]`), "Không được hiện lưới"),
        },
    ],
});
