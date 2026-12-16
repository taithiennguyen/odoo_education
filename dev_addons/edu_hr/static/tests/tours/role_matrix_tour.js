/** Tour kiểm Dashboard ma trận phân quyền (B2) bằng trình duyệt thật. Chỉ nạp khi chạy test (bundle web.assets_tests). */
import { registry } from "@web/core/registry";

const ROOT = ".edu_hr_matrix";
const GRID = `${ROOT} [data-hook="grid"]`;

function fail(message) {
    throw new Error(message);
}

/** Kiểm có thời hạn (tối đa 8 giây): sau thao tác của người dùng, dữ liệu mới về sau một lượt gọi máy chủ. */
function check(condition, message) {
    return async () => {
        const deadline = Date.now() + 8000;
        while (!condition()) {
            if (Date.now() > deadline) {
                fail(typeof message === "function" ? message() : message);
            }
            await new Promise((resolve) => setTimeout(resolve, 50));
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
        // Chờ có thời hạn: bước trước chỉ đổi bộ lọc, dữ liệu đã lọc về sau một lượt gọi máy chủ.
        run: async () => {
            const deadline = Date.now() + 8000;
            while (JSON.stringify(names()) !== JSON.stringify(expected)) {
                if (Date.now() > deadline) {
                    fail(`${message}: đang là ${JSON.stringify(names())}`);
                }
                await new Promise((resolve) => setTimeout(resolve, 50));
            }
        },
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

const ROW = (name) => `${GRID} tr.edu_hr_matrix_row:has(th.edu_hr_matrix_name:contains("${name}"))`;
const DIALOG = `${ROOT} .edu_hr_matrix_dialog`;

function setValue(selector, value) {
    return () => {
        const input = document.querySelector(selector);
        if (!input) {
            fail(`Không thấy ${selector}`);
        }
        input.value = value;
        input.dispatchEvent(new Event("input", { bubbles: true }));
        input.dispatchEvent(new Event("change", { bubbles: true }));
    };
}

registry.category("web_tour.tours").add("edu_hr_role_matrix_tick", {
    steps: () => [
        { trigger: `${ROOT} [data-hook="query"]`, content: "Tìm theo tên", run: typeInto(`${ROOT} [data-hook="query"]`, "Tick B2") },
        { trigger: `${ROOT} [data-hook="total"]:contains("4 nhân sự")`, content: "4 người Tick B2" },
        // --- Trưởng đơn vị đã có người giữ (Tick B2 Cũ): tick người khác thì phải xác nhận thay thế ---
        {
            trigger: `${ROW("Tick B2 Mới")} [data-column="head_unit"] input[data-action="assign"]`,
            content: "Tick Trưởng đơn vị cho người mới",
            run: "click",
        },
        {
            trigger: `${DIALOG}[data-mode="assign"] [data-hook="title"]:contains("Trưởng khoa · QL31")`,
            content: "Form hiện chức danh kèm mã QL theo loại đơn vị",
        },
        { trigger: `${DIALOG} [data-hook="conflict"]:contains("Tick B2 Cũ")`, content: "Hiện người đang giữ" },
        {
            trigger: `${DIALOG} [data-hook="decision"]`,
            content: "Nhập số quyết định",
            run: setValue(`${DIALOG} [data-hook="decision"]`, "QĐ-TICK-1"),
        },
        { trigger: `${DIALOG} [data-hook="confirm"]:disabled`, content: "Chưa xác nhận thay thế thì chưa lưu được" },
        { trigger: `${DIALOG} [data-hook="replace"]`, content: "Xác nhận thay thế", run: "click" },
        { trigger: `${DIALOG} [data-hook="confirm"]:not(:disabled)`, content: "Lưu", run: "click" },
        {
            trigger: `${ROW("Tick B2 Mới")}.edu_hr_matrix_edited [data-column="head_unit"] .edu_hr_matrix_chip[data-state="effective"] strong:contains("Trưởng khoa · QL31")`,
            content: "Dòng tô vàng, chip hiệu lực ngay",
        },
        { trigger: `${ROOT} [data-hook="edited-note"]`, content: "Có dải thông báo dòng vừa sửa" },
        {
            trigger: `${ROW("Tick B2 Cũ")}.edu_hr_matrix_edited [data-column="head_unit"] .edu_hr_matrix_chip[data-state="ended"]`,
            content: "Người cũ được kết thúc (không xóa), dòng của họ cũng được làm mới",
        },
        // --- Phó đơn vị không giới hạn một người: cấp thẳng, không có xung đột ---
        {
            trigger: `${ROW("Tick B2 Thay")} [data-column="deputy_unit"] input[data-action="assign"]`,
            content: "Tick Phó đơn vị",
            run: "click",
        },
        {
            trigger: `${DIALOG}[data-mode="assign"] [data-hook="decision"]`,
            content: "Nhập số quyết định",
            run: setValue(`${DIALOG} [data-hook="decision"]`, "QĐ-TICK-2"),
        },
        {
            trigger: `${DIALOG} [data-hook="confirm"]:not(:disabled)`,
            content: "Không có xung đột, lưu ngay",
            run: check(() => !document.querySelector(`${DIALOG} [data-hook="conflict"]`), "Phó đơn vị không có xung đột"),
        },
        { trigger: `${DIALOG} [data-hook="confirm"]:not(:disabled)`, content: "Lưu", run: "click" },
        {
            trigger: `${ROW("Tick B2 Thay")}.edu_hr_matrix_edited [data-column="deputy_unit"] .edu_hr_matrix_chip[data-state="effective"]`,
            content: "Phó đơn vị hiệu lực",
        },
        // --- bỏ tick (kết thúc) vai Trưởng của người mới cấp ---
        {
            trigger: `${ROW("Tick B2 Mới")} [data-column="head_unit"] input[data-action="end"]`,
            content: "Bỏ tick vai Trưởng",
            run: "click",
        },
        {
            trigger: `${DIALOG}[data-mode="end"] [data-hook="end-decision"]`,
            content: "Form kết thúc hiện số QĐ miễn nhiệm",
            run: setValue(`${DIALOG} [data-hook="end-decision"]`, "QĐ-MIỄN-TICK"),
        },
        { trigger: `${DIALOG} [data-hook="confirm"]:not(:disabled)`, content: "Xác nhận kết thúc", run: "click" },
        {
            trigger: `${ROW("Tick B2 Mới")}.edu_hr_matrix_edited [data-column="head_unit"] .edu_hr_matrix_chip [data-hook="until"]`,
            content: "Vai đã có ngày kết thúc (không xóa)",
        },
        // --- hủy form không ghi gì ---
        {
            trigger: `${ROW("Tick B2 Cờ")} [data-column="deputy_unit"] input[data-action="assign"]`,
            content: "Mở form Phó đơn vị",
            run: "click",
        },
        { trigger: `${DIALOG}[data-mode="assign"]`, content: "Form hiện ra" },
        { trigger: `${DIALOG} [data-hook="cancel"]`, content: "Hủy", run: "click" },
        {
            trigger: `${ROW("Tick B2 Cờ")}:not(.edu_hr_matrix_edited)`,
            content: "Hủy thì dòng không đổi",
            run: check(() => !document.querySelector(DIALOG), "Form phải đóng"),
        },
        // --- Xong: bỏ tô vàng ---
        { trigger: `${ROOT} [data-hook="done"]`, content: "Bấm Xong", run: "click" },
        {
            trigger: `${GRID} tbody:has(tr.edu_hr_matrix_row)`,
            content: "Hết tô vàng",
            run: check(() => !document.querySelector(`${GRID} tr.edu_hr_matrix_edited`), "Không còn dòng tô vàng"),
        },
        {
            trigger: `${ROW("Tick B2 Cũ")} [data-column="head_unit"] .edu_hr_matrix_chip[data-state="ended"]`,
            content: "Sau khi tải lại, lịch sử người cũ vẫn còn",
        },
    ],
});

/** Dòng theo tên: `:contains`/`:has` chỉ chạy được trong bộ chọn của tour (jQuery), không dùng được với querySelector. */
function rowByName(name) {
    return [...document.querySelectorAll(`${GRID} tr.edu_hr_matrix_row`)].find(
        (tr) => tr.querySelector("th.edu_hr_matrix_name")?.textContent.includes(name));
}

registry.category("web_tour.tours").add("edu_hr_role_matrix_cancel", {
    steps: () => [
        { trigger: `${ROOT} [data-hook="query"]`, content: "Tìm theo tên", run: typeInto(`${ROOT} [data-hook="query"]`, "Hủy B2") },
        { trigger: `${ROOT} [data-hook="total"]:contains("2 nhân sự")`, content: "2 người Hủy B2" },
        {
            trigger: `${ROW("Hủy B2 Quá hạn")} [data-column="deputy_unit"] .edu_hr_matrix_chip`,
            content: "Vai đã quá 24 giờ",
            run: check(() => rowByName("Hủy B2 Quá hạn") && !rowByName("Hủy B2 Quá hạn").querySelector('[data-action="cancel"]'),
                       "Quá 24 giờ thì không có nút Hủy (nhập nhầm)"),
        },
        {
            trigger: `${ROW("Hủy B2 Mới")} [data-column="deputy_unit"] button[data-action="cancel"]`,
            content: "Vai mới cấp có nút Hủy (nhập nhầm)",
            run: "click",
        },
        { trigger: `${DIALOG}[data-mode="cancel"] [data-hook="cancel-hint"]:contains("24 giờ")`, content: "Form hủy nêu rõ quy tắc 24 giờ" },
        { trigger: `${DIALOG} [data-hook="confirm"]:disabled`, content: "Chưa có lý do thì chưa hủy được" },
        {
            trigger: `${DIALOG} [data-hook="cancel-reason"]`,
            content: "Nhập lý do",
            run: setValue(`${DIALOG} [data-hook="cancel-reason"]`, "Chọn nhầm người"),
        },
        { trigger: `${DIALOG} [data-hook="confirm"]:not(:disabled)`, content: "Hủy vai", run: "click" },
        {
            trigger: `${ROW("Hủy B2 Mới")}.edu_hr_matrix_edited`,
            content: "Dòng tô vàng, không còn chip vai",
            run: check(() => rowByName("Hủy B2 Mới") && !rowByName("Hủy B2 Mới").querySelector(".edu_hr_matrix_chip"),
                       "Vai đã hủy không còn hiển thị"),
        },
    ],
});

registry.category("web_tour.tours").add("edu_hr_role_matrix_one_per_unit", {
    steps: () => [
        { trigger: `${ROOT} [data-hook="query"]`, content: "Tìm theo tên", run: typeInto(`${ROOT} [data-hook="query"]`, "Một vai B2") },
        { trigger: `${ROOT} [data-hook="total"]:contains("1 nhân sự")`, content: "1 người Một vai B2" },
        {
            trigger: `${ROW("Một vai B2")} [data-column="head_unit"] input[data-action="assign"]`,
            content: "Tick Trưởng đơn vị cho người đang là Phó khoa cùng đơn vị",
            run: "click",
        },
        {
            trigger: `${DIALOG}[data-mode="assign"] [data-hook="revocations"] [data-hook="revocation"]:contains("Sẽ kết thúc: Phó Trưởng khoa · Khoa Một vai B2")`,
            content: "Form hiện trước vai sẽ bị thu hồi",
            run: check(() => !document.querySelector(`${DIALOG} [data-hook="revocations"] input`),
                       "Không có ô bỏ tick cho vai bị thu hồi"),
        },
        {
            trigger: `${DIALOG} [data-hook="decision"]`,
            content: "Nhập số quyết định (dùng chung cho vai bị thu hồi)",
            run: setValue(`${DIALOG} [data-hook="decision"]`, "QĐ-MỘT-VAI"),
        },
        { trigger: `${DIALOG} [data-hook="confirm"]:not(:disabled)`, content: "Lưu", run: "click" },
        {
            trigger: `${ROW("Một vai B2")}.edu_hr_matrix_edited [data-column="head_unit"] .edu_hr_matrix_chip[data-state="effective"]`,
            content: "Vai Trưởng có hiệu lực",
        },
        {
            trigger: `${ROW("Một vai B2")} [data-column="deputy_unit"] .edu_hr_matrix_chip[data-state="ended"]`,
            content: "Vai Phó cũ đã kết thúc (không xóa)",
        },
    ],
});

registry.category("web_tour.tours").add("edu_hr_role_matrix_capabilities", {
    steps: () => [
        { trigger: `${ROOT} [data-hook="capabilities"]`, content: "Mở bảng quyền theo vai", run: "click" },
        {
            trigger: `${ROOT} [data-hook="capabilities-table"] tr[data-row="delete_profile"]`,
            content: "Dòng Xóa mềm hồ sơ: Trưởng/Phó và Phụ trách được, còn lại không",
            run: check(() => {
                const cells = [...document.querySelectorAll(
                    `${ROOT} [data-hook="capabilities-table"] tr[data-row="delete_profile"] td`)];
                return cells.map((cell) => cell.dataset.allowed).join("") === "000101";
            }, "Xóa mềm: GV 0, CV 0, Hiệu trưởng 0, Trưởng/Phó 1, Thư ký khoa 0, Phụ trách 1"),
        },
        {
            trigger: `${ROOT} [data-hook="capabilities-table"] tr[data-row="edu.hr.discipline"]`,
            content: "Kỷ luật: chỉ Ban Giám hiệu và Phụ trách có quyền",
            run: check(() => {
                const cells = [...document.querySelectorAll(
                    `${ROOT} [data-hook="capabilities-table"] tr[data-row="edu.hr.discipline"] td`)];
                return cells.map((cell) => cell.dataset.allowed).join("") === "001001";
            }, "Kỷ luật: chỉ Hiệu trưởng và Phụ trách"),
        },
        { trigger: `${ROOT} [data-hook="capabilities-table"] tr[data-row="matrix"]:contains("Chỉ Admin kiêm Phụ trách")`, content: "Có dòng chức năng chỉ Admin" },
        { trigger: `${ROOT} [data-hook="capabilities"][aria-expanded="true"]`, content: "Nút ở trạng thái mở", run: "click" },
        {
            trigger: `${ROOT} [data-hook="capabilities"][aria-expanded="false"]`,
            content: "Đóng lại: bảng biến mất",
            run: check(() => !document.querySelector(`${ROOT} [data-hook="capabilities-table"]`), "Bảng đã ẩn"),
        },
    ],
});

registry.category("web_tour.tours").add("edu_hr_role_matrix_history", {
    steps: () => [
        { trigger: `${ROOT} [data-hook="query"]`, content: "Tìm theo tên", run: typeInto(`${ROOT} [data-hook="query"]`, "Lịch sử B4") },
        { trigger: `${ROOT} [data-hook="total"]:contains("1 nhân sự")`, content: "1 người Lịch sử B4" },
        { trigger: `${ROW("Lịch sử B4")} button[data-action="history"]`, content: "Mở lịch sử vai trò của dòng", run: "click" },
        {
            trigger: `${DIALOG}[data-mode="history"] [data-hook="history-list"] li[data-kind="assignment"]`,
            content: "Hộp lịch sử liệt kê vai",
            run: check(() => document.querySelectorAll(`${DIALOG} [data-hook="history-list"] > li`).length === 2,
                       "Có đúng 2 vai (đang giữ và bị thu hồi)"),
        },
        {
            trigger: `${DIALOG} li[data-outcome="revoked"]:contains("Phó Trưởng khoa") [data-hook="history-outcome"]:contains("thu hồi")`,
            content: "Vai Phó bị thu hồi, nêu rõ vai và lý do",
            run: check(() => document.querySelector(`${DIALOG} li[data-outcome="revoked"] [data-hook="history-reason"]`)?.textContent.includes("QĐ-B4-TRƯỞNG"),
                       "Lý do thu hồi nêu số quyết định"),
        },
        { trigger: `${DIALOG} li[data-outcome="running"]:contains("Trưởng khoa")`, content: "Vai Trưởng đang hiệu lực" },
        {
            trigger: `${DIALOG} [data-hook="cancel"]:contains("Đóng")`,
            content: "Hộp chỉ đọc: không có nút xác nhận, chỉ Đóng",
            run: check(() => !document.querySelector(`${DIALOG} [data-hook="confirm"]`), "Không có nút ghi"),
        },
        { trigger: `${DIALOG} [data-hook="cancel"]`, content: "Đóng", run: "click" },
        { trigger: `${ROOT}:not(:has(.edu_hr_matrix_dialog))`, content: "Hộp đã đóng" },
    ],
});

// Đợt 2.21 (P2): hai cột Giảng viên/Chuyên viên chỉ đọc. Không có ô tick; bấm vào ô không đổi gì; người có kiêm nhiệm đang chạy
// hiện chip "Chuyên viên (kiêm nhiệm tại X)". Loại nhân sự gốc sửa ở form hồ sơ hoặc nhập Excel.
const FLAG = (name, column) => `${ROW(name)} [data-column="${column}"] .edu_hr_matrix_flag_mark`;

registry.category("web_tour.tours").add("edu_hr_role_matrix_flags_readonly", {
    steps: () => [
        { trigger: `${ROOT} [data-hook="query"]`, content: "Tìm theo tên", run: typeInto(`${ROOT} [data-hook="query"]`, "Cờ B2") },
        { trigger: `${ROOT} [data-hook="total"]:contains("3 nhân sự")`, content: "3 người Cờ B2" },
        {
            trigger: `${GRID} tbody:has(tr.edu_hr_matrix_row)`,
            content: "Hai cột chỉ đọc: không có ô tick nào ở cột Giảng viên/Chuyên viên",
            run: check(() => rows().length === 3 && !document.querySelector(`${GRID} .edu_hr_matrix_flag input`)
                       && !document.querySelector(`${GRID} [data-action="flag"]`),
                       "Cột cờ không được còn ô tick"),
        },
        {
            trigger: `${FLAG("Cờ B2 Giảng viên", "lecturer")}[data-state="on"]`,
            content: "Giảng viên thuần: cờ Giảng viên bật",
        },
        {
            trigger: `${FLAG("Cờ B2 Giảng viên", "staff")}[data-state="off"]`,
            content: "Giảng viên thuần: cờ Chuyên viên tắt",
            run: check(() => !rowByName("Cờ B2 Giảng viên").querySelector('[data-column="staff"] .edu_hr_matrix_staff_post'),
                       "Không có kiêm nhiệm thì không có chip"),
        },
        {
            trigger: `${FLAG("Cờ B2 Chuyên viên", "staff")}[data-state="on"]`,
            content: "Chuyên viên thuần: cờ Chuyên viên bật",
        },
        { trigger: `${FLAG("Cờ B2 Chuyên viên", "lecturer")}[data-state="off"]`, content: "Chuyên viên thuần: cờ Giảng viên tắt" },
        {
            trigger: `${ROW("Cờ B2 Kiêm nhiệm")} [data-column="staff"] .edu_hr_matrix_staff_post[data-state="running"]`,
            content: "Giảng viên đang kiêm nhiệm: chip nêu đơn vị kiêm nhiệm",
            run: check(() => rowByName("Cờ B2 Kiêm nhiệm").querySelector('[data-column="staff"] .edu_hr_matrix_staff_post')
                       ?.textContent.includes("Chuyên viên (kiêm nhiệm tại Khoa Cờ B2 hai)"),
                       "Chip phải ghi \"Chuyên viên (kiêm nhiệm tại Khoa Cờ B2 hai)\""),
        },
        { trigger: `${FLAG("Cờ B2 Kiêm nhiệm", "staff")}[data-state="on"]`, content: "Cờ Chuyên viên bật theo kiêm nhiệm" },
        { trigger: `${FLAG("Cờ B2 Kiêm nhiệm", "lecturer")}[data-state="on"]`, content: "Vẫn là giảng viên" },
        {
            trigger: `${FLAG("Cờ B2 Giảng viên", "staff")}`,
            content: "Bấm vào ô cờ Chuyên viên: không đổi gì, không dòng nào tô vàng, không báo lỗi",
            run: "click",
        },
        {
            trigger: `${FLAG("Cờ B2 Giảng viên", "staff")}[data-state="off"]`,
            content: "Cờ vẫn tắt",
            run: check(() => !document.querySelector(`${GRID} tr.edu_hr_matrix_edited`)
                       && !document.querySelector(`${ROOT} .alert-danger`), "Không đổi gì, không lỗi"),
        },
    ],
});

// Cảnh báo (không chặn) ngay ở form xác nhận khi vai nhiều người (Phó) sẽ vượt mức khuyến nghị.
registry.category("web_tour.tours").add("edu_hr_role_matrix_many_warning", {
    steps: () => [
        { trigger: `${ROOT} [data-hook="query"]`, content: "Tìm theo tên", run: typeInto(`${ROOT} [data-hook="query"]`, "Người thứ ba B2") },
        { trigger: `${ROOT} [data-hook="total"]:contains("1 nhân sự")`, content: "1 người" },
        {
            trigger: `${ROW("Người thứ ba B2")} [data-column="deputy_unit"] input[data-action="assign"]`,
            content: "Tick Phó đơn vị cho người sẽ là Phó thứ ba của khoa",
            run: "click",
        },
        {
            trigger: `${DIALOG}[data-mode="assign"] [data-hook="many-warning"]:contains("3 người")`,
            content: "Form hiện cảnh báo trước khi lưu",
            run: check(() => {
                const confirm = document.querySelector(`${DIALOG} [data-hook="confirm"]`);
                return !!confirm; // nút Lưu vẫn có: cảnh báo không chặn (bật khi nhập số quyết định)
            }, "Cảnh báo không được thay nút Lưu"),
        },
        { trigger: `${DIALOG} [data-hook="cancel"]`, content: "Đóng", run: "click" },
        { trigger: `${ROOT}:not(:has(.edu_hr_matrix_dialog))`, content: "Hộp đã đóng" },
    ],
});
