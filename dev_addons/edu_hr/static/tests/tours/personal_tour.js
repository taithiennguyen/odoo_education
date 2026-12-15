/** Tour Trang cá nhân → tab Quá trình (Đợt U, sửa sau nghiệm thu): 9 khối riêng (Xếp bậc là khối thứ 9), số quyết định + trạng thái + tệp nằm
 * trong dòng của từng khối; hệ màu mới (nền trắng, thanh tiêu đề hồng đào, không còn mảng tím lớn). */
import { registry } from "@web/core/registry";

const PAGE = ".o_eduhr_personal.eh";
const BLOCKS = ["work", "salary", "personal", "training", "refresher", "appointment", "reward", "discipline", "grade"];
const TITLES = {
    work: "Quá trình công tác",
    salary: "Diễn biến lương",
    personal: "Lịch sử bản thân",
    training: "Đào tạo",
    refresher: "Bồi dưỡng",
    appointment: "Bổ nhiệm",
    reward: "Khen thưởng",
    discipline: "Kỷ luật",
    grade: "Xếp bậc",
};
const DMY = /^\d{2}\/\d{2}\/\d{4}$/;
const PURPLE = "rgb(69, 29, 63)";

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

const block = (name) => document.querySelector(`${PAGE} .o_eduhr_block[data-block="${name}"]`);
const rowsOf = (name) => [...block(name).querySelectorAll("tbody tr.o_eduhr_row")];
const countOf = (name) => Number(block(name).querySelector(".o_eduhr_card-title .o_eduhr_count").innerText.trim());
const cell = (row, label) => row.querySelector(`td[data-l="${label}"]`);
const rowWith = (name, text) => rowsOf(name).find((row) => row.innerText.includes(text));
const style = (element) => getComputedStyle(element);

function area(element) {
    const rect = element.getBoundingClientRect();
    return rect.width * rect.height;
}

registry.category("web_tour.tours").add("edu_hr_personal_processes", {
    steps: () => [
        { trigger: ".o_eduhr_tab:contains('Quá trình')", content: "Mở tab Quá trình", run: "click" },
        { trigger: `${PAGE} .o_eduhr_block[data-block="discipline"]`, content: "Trang đã dựng xong" },
        {
            trigger: PAGE,
            content: "Đúng 9 khối riêng (8 khối cũ theo thứ tự trước Đợt U, rồi Xếp bậc), mỗi khối có thanh tiêu đề riêng",
            run: check(() => {
                const names = [...document.querySelectorAll(`${PAGE} .o_eduhr_block`)].map((el) => el.dataset.block);
                if (JSON.stringify(names) !== JSON.stringify(BLOCKS)) {
                    return false;
                }
                return BLOCKS.every((name) => {
                    const title = block(name).querySelector(".o_eduhr_card-title");
                    return title && title.innerText.includes(TITLES[name]);
                });
            }, "Phải có đúng 9 khối: Quá trình công tác, Diễn biến lương, Lịch sử bản thân, Đào tạo, Bồi dưỡng, Bổ nhiệm, Khen thưởng, Kỷ luật, Xếp bậc"),
        },
        {
            trigger: PAGE,
            content: "Không còn bảng gộp Quyết định, chip lọc và nút đổi dạng",
            run: check(
                () =>
                    !document.querySelector(`${PAGE} .o_eduhr_decisions`) &&
                    !document.querySelector(`${PAGE} .eh-chip`) &&
                    !document.querySelector(`${PAGE} [data-view]`) &&
                    !document.querySelector(`${PAGE} .eh-timeline`),
                "Bảng gộp, chip lọc và nút Bảng/Dòng thời gian phải bỏ"
            ),
        },
        {
            trigger: PAGE,
            content: "Số bản ghi trên tiêu đề bằng số dòng hiển thị (mọi khối)",
            run: check(
                () => BLOCKS.every((name) => countOf(name) === rowsOf(name).length),
                "Số trên tiêu đề phải bằng số dòng dữ liệu của khối"
            ),
        },
        {
            trigger: PAGE,
            content: "Khối Khen thưởng: 2 dòng, mới nhất lên trên, số QĐ + trạng thái + tệp nằm trong dòng",
            run: () => {
                const rows = rowsOf("reward");
                const dump = JSON.stringify(rows.map((row) => row.innerText.replace(/\s+/g, " ")));
                const stamp = (text) => text.split("/").reverse().join("");
                const problems = [];
                if (rows.length !== 2) {
                    problems.push(`số dòng ${rows.length} (cần 2)`);
                }
                if (countOf("reward") !== 2) {
                    problems.push(`số trên tiêu đề ${countOf("reward")} (cần 2)`);
                }
                if (rows.length === 2) {
                    const dates = rows.map((row) => cell(row, "Ngày hiệu lực").innerText.trim());
                    if (!dates.every((text) => DMY.test(text))) {
                        problems.push(`ngày không dạng dd/mm/yyyy: ${dates}`);
                    } else if (!(stamp(dates[0]) > stamp(dates[1]))) {
                        problems.push(`không xếp mới nhất trước: ${dates}`);
                    }
                    if (cell(rows[0], "Số quyết định").innerText.trim() !== "UI-KT") {
                        problems.push("dòng đầu không có số QĐ UI-KT");
                    }
                    if (!cell(rows[0], "Trạng thái").querySelector(".eh-badge--ok")) {
                        problems.push("dòng đầu không có nhãn xanh");
                    }
                    if (!cell(rows[0], "Tệp").querySelector('a.eh-file[href^="/edu_hr/attachment/"]')) {
                        problems.push("dòng đầu không có link tệp");
                    }
                    if (cell(rows[1], "Số quyết định").innerText.trim() !== "UI-KT2") {
                        problems.push("dòng hai không có số QĐ UI-KT2");
                    }
                }
                if (problems.length) {
                    fail(`Khen thưởng: ${problems.join("; ")} | ${dump}`);
                }
            },
        },
        {
            trigger: `${PAGE} .o_eduhr_block[data-block="reward"] a.eh-file`,
            content: "Link tệp là biểu tượng + tên tệp, tải qua route F2",
            run: check(() => {
                const link = document.querySelector(`${PAGE} .o_eduhr_block[data-block="reward"] a.eh-file`);
                return link.querySelector("svg, i") && link.innerText.includes("qd-khen-thuong.pdf") &&
                    link.getAttribute("href").startsWith("/edu_hr/attachment/");
            }, "Tệp phải có biểu tượng và tên tệp, link /edu_hr/attachment/<id>"),
        },
        {
            trigger: PAGE,
            content: "Khối Kỷ luật: nhãn đỏ, số QĐ trong dòng",
            run: check(() => {
                const rows = rowsOf("discipline");
                return rows.length === 1 && countOf("discipline") === 1 &&
                    cell(rows[0], "Số quyết định").innerText.trim() === "UI-KL" &&
                    cell(rows[0], "Trạng thái").querySelector(".eh-badge--stop");
            }, "Kỷ luật phải có đúng 1 dòng, số QĐ UI-KL, nhãn đỏ"),
        },
        {
            trigger: PAGE,
            content: "Khối Xếp bậc (thứ 9): VTVL, bậc và số QĐ nằm trong dòng; chỉ đọc",
            run: check(() => {
                const rows = rowsOf("grade");
                const last = [...document.querySelectorAll(`${PAGE} .o_eduhr_block`)].pop();
                return rows.length === 1 && countOf("grade") === 1 && last.dataset.block === "grade" &&
                    /CM76/.test(rows[0].innerText) && /Bậc 4/.test(rows[0].innerText) && /UI-XB/.test(rows[0].innerText);
            }, "Xếp bậc phải là khối cuối, có đúng 1 dòng CM76, Bậc 4, QĐ UI-XB"),
        },
        {
            trigger: PAGE,
            content: "Khối Bổ nhiệm: số QĐ trong dòng, khoảng thời gian có 'nay'",
            run: check(() => {
                const rows = rowsOf("appointment");
                return rows.length === 1 && countOf("appointment") === 1 &&
                    cell(rows[0], "Số quyết định").innerText.trim() === "UI-BN" &&
                    /nay$/.test(cell(rows[0], "Ngày hiệu lực").innerText.trim()) &&
                    cell(rows[0], "Trạng thái").querySelector(".eh-badge--ok");
            }, "Bổ nhiệm phải có 1 dòng UI-BN, đang hiệu lực"),
        },
        {
            trigger: PAGE,
            content: "Khối Quá trình công tác: có kiêm nhiệm và điều chuyển đã xác nhận, mới nhất lên trên",
            run: check(() => {
                const rows = rowsOf("work");
                const concurrent = rowWith("work", "UI-KN");
                const transfer = rowWith("work", "DC-XN");
                if (!concurrent || !transfer || countOf("work") !== rows.length) {
                    return false;
                }
                const dates = rows.map((row) => cell(row, "Từ ngày").innerText.trim()).filter((t) => DMY.test(t));
                const stamp = (text) => text.split("/").reverse().join("");
                const sorted = [...dates].sort((a, b) => stamp(b).localeCompare(stamp(a)));
                return (
                    JSON.stringify(dates) === JSON.stringify(sorted) &&
                    cell(concurrent, "Giai đoạn").innerText.includes("Kiêm nhiệm") &&
                    cell(concurrent, "Trạng thái").querySelector(".eh-badge--ok") &&
                    cell(transfer, "Giai đoạn").innerText.includes("Điều chuyển") &&
                    cell(transfer, "Trạng thái").querySelector(".eh-badge--wait")
                );
            }, "Khối công tác phải có dòng Kiêm nhiệm UI-KN (xanh) và Điều chuyển DC-XN (hổ phách), xếp mới nhất trước"),
        },
        {
            trigger: PAGE,
            content: "Khối Diễn biến lương và Đào tạo có dữ liệu đúng số dòng",
            run: check(
                () =>
                    rowsOf("salary").length === 1 && countOf("salary") === 1 &&
                    rowsOf("training").length === 1 && countOf("training") === 1 &&
                    rowsOf("personal").length === 0 && rowsOf("refresher").length === 0 &&
                    block("personal").querySelector("tr.o_eduhr_empty") &&
                    /^\d{2}\/\d{2}\/\d{4}/.test(cell(rowsOf("salary")[0], "Thời gian").innerText.trim()),
                "Lương 1 dòng (ngày dd/mm/yyyy), Đào tạo 1 dòng, hai khối còn lại có dòng trống"
            ),
        },
        {
            trigger: `${PAGE} .o_eduhr_block[data-block="reward"] thead th:contains("Nội dung")`,
            content: "Cột Nội dung đủ rộng trên màn 1366px",
            run: check(() => {
                const th = [...document.querySelectorAll(`${PAGE} .o_eduhr_block[data-block="reward"] thead th`)]
                    .find((el) => el.innerText.trim() === "Nội dung");
                return th && th.offsetWidth >= 280;
            }, "Cột Nội dung phải rộng tối thiểu 280px"),
        },
        {
            trigger: PAGE,
            content: "Quyền: chủ hồ sơ không thấy Nghỉ việc; điều chuyển Nháp/Đã hủy không bao giờ hiện",
            run: check(() => {
                const text = document.querySelector(PAGE).innerText;
                return !/Nghỉ việc|Nghỉ hưu|UI-NV/.test(text) && !/DC-NHAP|DC-HUY/.test(text);
            }, "Không được thấy Nghỉ việc, điều chuyển Nháp hay Đã hủy"),
        },
        // ------------------------------------------------------------------ hệ màu mới
        {
            trigger: `${PAGE} .o_eduhr_header`,
            content: "Dải đầu hồ sơ: nền trắng, viền dưới mảnh, chữ tối",
            run: check(() => {
                const header = style(document.querySelector(`${PAGE} .o_eduhr_header`));
                const name = style(document.querySelector(`${PAGE} .o_eduhr_name`));
                return header.backgroundColor === "rgb(255, 255, 255)" && header.borderBottomWidth === "1px" &&
                    name.color === "rgb(26, 26, 26)";
            }, "Dải đầu hồ sơ phải nền trắng, viền dưới 1px, chữ #1a1a1a"),
        },
        {
            trigger: `${PAGE} .o_eduhr_block[data-block="work"] .o_eduhr_card-title`,
            content: "Thanh tiêu đề khối: hồng đào, chữ tím đậm, vạch cam 3px bên trái",
            run: check(() => {
                return BLOCKS.every((name) => {
                    const bar = style(block(name).querySelector(".o_eduhr_card-title"));
                    return bar.backgroundColor === "rgb(255, 244, 239)" && bar.color === PURPLE &&
                        bar.borderLeftWidth === "3px" && bar.borderLeftColor === "rgb(255, 79, 0)" &&
                        bar.borderTopColor === "rgb(243, 207, 195)";
                });
            }, "Mọi thanh tiêu đề khối: nền #FFF4EF, chữ #451d3f, vạch trái cam 3px, viền #F3CFC3"),
        },
        {
            trigger: PAGE,
            content: "Không còn mảng tím đậm lớn; nút Giảng viên/Chuyên viên là nút phụ viền tím",
            run: check(() => {
                const big = [...document.querySelectorAll(`${PAGE}, ${PAGE} *`)].filter(
                    (el) => style(el).backgroundColor === PURPLE && area(el) > 15000
                );
                if (big.length) {
                    return false;
                }
                return true;
            }, "Không phần tử lớn nào được nền #451d3f"),
        },
        {
            trigger: `${PAGE} .o_eduhr_mode:not(.active)`,
            content: "Nút chuyển vai chưa chọn: nền trắng, viền và chữ tím đậm (nút phụ)",
            run: check(() => {
                const css = style(document.querySelector(`${PAGE} .o_eduhr_mode:not(.active)`));
                return css.backgroundColor === "rgb(255, 255, 255)" && css.borderTopColor === PURPLE &&
                    css.borderTopWidth === "1px" && css.color === PURPLE;
            }, "Nút vai trò phụ phải nền trắng, viền và chữ #451d3f"),
        },
        {
            trigger: `${PAGE} .o_eduhr_mode.active`,
            content: "Nút chuyển vai đang chọn: viên tím chữ trắng",
            run: check(() => {
                const css = style(document.querySelector(`${PAGE} .o_eduhr_mode.active`));
                return css.backgroundColor === PURPLE && css.color === "rgb(255, 255, 255)";
            }, "Vai đang chọn phải nền #451d3f chữ trắng"),
        },
        {
            trigger: ".o_main_navbar",
            content: "Thanh menu: nền #FFEDE6, viền dưới #F3CFC3, bóng nhẹ, chữ tím đậm; không mảng tím",
            run: check(() => {
                const bar = style(document.querySelector(".o_main_navbar"));
                const purpleBig = [...document.querySelectorAll(".o_main_navbar, .o_main_navbar *")].filter(
                    (el) => style(el).backgroundColor === PURPLE && area(el) > 15000
                );
                return bar.backgroundColor === "rgb(255, 237, 230)" && bar.borderBottomColor === "rgb(243, 207, 195)" &&
                    bar.boxShadow !== "none" && purpleBig.length === 0;
            }, "Thanh menu phải hồng đào #FFEDE6 có viền và bóng, không có mảng tím lớn"),
        },
        {
            trigger: ".o_main_navbar .o_navbar_apps_menu .dropdown-toggle",
            content: "Mở menu ứng dụng: nút đang mở là viên tím chữ trắng",
            run: "click",
        },
        {
            trigger: ".o_main_navbar .dropdown-toggle.show, .o_main_navbar .dropdown-toggle[aria-expanded='true']",
            content: "Mục đang mở có viên nền #451d3f chữ trắng",
            run: check(() => {
                const toggle = document.querySelector(
                    ".o_main_navbar .dropdown-toggle.show, .o_main_navbar .dropdown-toggle[aria-expanded='true']"
                );
                const css = style(toggle);
                return css.backgroundColor === PURPLE && css.color === "rgb(255, 255, 255)";
            }, "Mục menu đang mở phải nền #451d3f chữ trắng"),
        },
    ],
});

registry.category("web_tour.tours").add("edu_hr_personal_processes_empty", {
    steps: () => [
        { trigger: ".o_eduhr_tab:contains('Quá trình')", run: "click" },
        { trigger: `${PAGE} .o_eduhr_block[data-block="discipline"]`, content: "Trang đã dựng xong" },
        {
            trigger: PAGE,
            content: "Hồ sơ trống: vẫn đủ 9 khối, số trên tiêu đề bằng số dòng, các khối quyết định có dòng trống",
            run: check(() => {
                const names = [...document.querySelectorAll(`${PAGE} .o_eduhr_block`)].map((el) => el.dataset.block);
                if (JSON.stringify(names) !== JSON.stringify(BLOCKS)) {
                    return false;
                }
                const emptyOnes = BLOCKS.filter((name) => name !== "work");
                return (
                    BLOCKS.every((name) => countOf(name) === rowsOf(name).length) &&
                    emptyOnes.every(
                        (name) => rowsOf(name).length === 0 && countOf(name) === 0 &&
                            block(name).querySelector("tr.o_eduhr_empty") &&
                            block(name).innerText.includes("Chưa có dữ liệu")
                    )
                );
            }, "Hồ sơ trống: 9 khối, số = số dòng, 8 khối quyết định/quá trình trống có dòng 'Chưa có dữ liệu'"),
        },
    ],
});
