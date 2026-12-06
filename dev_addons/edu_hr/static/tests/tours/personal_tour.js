/** Tour Trang cá nhân → tab Quá trình (Đợt U, U2): bảng thống nhất, chip lọc, nhãn màu, tệp, dạng dòng thời gian. */
import { registry } from "@web/core/registry";

const BOX = ".o_eduhr_decisions";
const DMY = /^\d{2}\/\d{2}\/\d{4}$/;

function fail(message) {
    throw new Error(message);
}

function check(condition, message) {
    return () => {
        if (!condition()) {
            fail(message);
        }
    };
}

const rows = () => [...document.querySelectorAll(`${BOX} tbody tr.o_eduhr_decision_row`)];
const kinds = () => rows().map((row) => row.dataset.kind);

registry.category("web_tour.tours").add("edu_hr_personal_processes", {
    steps: () => [
        { trigger: ".o_eduhr_tab:contains('Quá trình')", content: "Mở tab Quá trình", run: "click" },
        { trigger: `.o_eduhr_personal.eh ${BOX} table`, content: "Bảng quyết định thống nhất, trong gốc mang lớp riêng của edu_hr" },
        {
            trigger: `${BOX} tbody tr.o_eduhr_decision_row`,
            content: "Mới nhất lên trên, ngày dd/mm/yyyy",
            run: check(() => {
                const dates = rows().map((row) => row.querySelector("td").innerText.trim());
                if (!dates.length || !dates.every((text) => DMY.test(text))) {
                    return false;
                }
                const stamp = (text) => text.split("/").reverse().join("");
                const sorted = [...dates].sort((a, b) => stamp(b).localeCompare(stamp(a)));
                return JSON.stringify(dates) === JSON.stringify(sorted);
            }, "Ngày phải dạng dd/mm/yyyy và xếp mới nhất trước"),
        },
        {
            trigger: `${BOX} .eh-badge`,
            content: "Nhãn trạng thái có màu theo nghĩa",
            run: check(
                () =>
                    [...document.querySelectorAll(`${BOX} .eh-badge`)].every((badge) =>
                        /eh-badge--(ok|wait|stop|gone)/.test(badge.className)
                    ) && document.querySelector(`${BOX} .eh-badge--stop`) && document.querySelector(`${BOX} .eh-badge--ok`),
                "Mỗi nhãn phải mang một trong bốn màu trạng thái, có cả xanh và đỏ"
            ),
        },
        {
            trigger: `${BOX} a.eh-file[href^="/edu_hr/attachment/"]`,
            content: "Biểu tượng tệp, tải qua route F2",
            run: check(() => document.querySelector(`${BOX} a.eh-file svg, ${BOX} a.eh-file i`), "Tệp phải có biểu tượng"),
        },
        {
            trigger: `${BOX} thead th:contains("Nội dung")`,
            content: "Cột Nội dung đủ rộng trên màn 1366px",
            run: check(
                () => document.querySelector(`${BOX} thead th:nth-child(3)`).offsetWidth >= 280,
                "Cột Nội dung phải rộng tối thiểu 280px"
            ),
        },
        {
            trigger: BOX,
            content: "Chủ hồ sơ không thấy Nghỉ việc",
            run: check(
                () =>
                    !kinds().includes("departure") &&
                    !/Nghỉ việc|Nghỉ hưu/.test(document.querySelector(BOX).innerText) &&
                    !document.querySelector(`${BOX} .eh-chip[data-kind="departure"]`),
                "Chủ hồ sơ không được thấy dòng hay chip Nghỉ việc"
            ),
        },
        {
            trigger: BOX,
            content: "Điều chuyển Nháp/Đã hủy không bao giờ hiện",
            run: check(
                () => !/DC-NHAP|DC-HUY/.test(document.querySelector(BOX).innerText),
                "Điều chuyển Nháp/Đã hủy không được hiện cho chủ hồ sơ"
            ),
        },
        { trigger: `${BOX} .eh-chip[data-kind="reward"]`, content: "Lọc theo loại bằng chip", run: "click" },
        {
            trigger: `${BOX} .eh-chip[data-kind="reward"][aria-pressed="true"]`,
            run: check(() => kinds().length > 0 && kinds().every((kind) => kind === "reward"), "Chip Khen thưởng chỉ còn dòng khen thưởng"),
        },
        { trigger: `${BOX} .eh-chip[data-kind="all"]`, run: "click" },
        { trigger: `${BOX} .eh-chip[data-kind="all"][aria-pressed="true"]` },
        { trigger: `${BOX} [data-view="timeline"]`, content: "Chế độ dòng thời gian", run: "click" },
        { trigger: `${BOX} .eh-timeline li`, content: "Dòng thời gian" },
        { trigger: `${BOX} [data-view="table"]`, run: "click" },
        { trigger: `${BOX} table tbody tr.o_eduhr_decision_row` },
    ],
});

registry.category("web_tour.tours").add("edu_hr_personal_processes_empty", {
    steps: () => [
        { trigger: ".o_eduhr_tab:contains('Quá trình')", run: "click" },
        { trigger: `${BOX} .eh-empty:contains("Chưa có quá trình nào")`, content: "Trạng thái trống có chữ hướng dẫn" },
        {
            trigger: BOX,
            run: check(() => rows().length === 0, "Không có dòng nào khi chưa có quyết định"),
        },
    ],
});
