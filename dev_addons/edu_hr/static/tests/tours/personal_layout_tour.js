/** Tour bố cục Trang cá nhân theo bề rộng khung (Đợt K, 11/12/2026): khung hẹp (<= 768px) thu menu trái thành thanh tab
 * ngang ở trên cùng, nội dung dùng gần hết bề rộng; khung rộng giữ nguyên cột menu trái 240px. Cùng một tour, điều kiện
 * chọn theo `window.innerWidth` (test Python đặt `browser_size`). */
import { registry } from "@web/core/registry";

const PAGE = ".o_eduhr_personal.eh";
const tabs = () => [...document.querySelectorAll(`${PAGE} .o_eduhr_tab`)];
const rect = (selector) => document.querySelector(`${PAGE} ${selector}`).getBoundingClientRect();
const narrow = () => window.innerWidth <= 768;

function check(condition, message) {
    return () => {
        if (!condition()) {
            throw new Error(message());
        }
    };
}

const layoutSteps = (label) => [
    {
        content: `${label}: bố cục đúng theo bề rộng`,
        trigger: `${PAGE} .o_eduhr_tab`,
        run: check(() => {
            const body = document.querySelector(`${PAGE} .o_eduhr_body`);
            const width = body.clientWidth; // bề rộng dùng được (đã trừ thanh cuộn dọc ~15px)
            const side = rect(".o_eduhr_side");
            const section = rect(".o_eduhr_body > section");
            const tops = new Set(tabs().map((tab) => Math.round(tab.getBoundingClientRect().top)));
            if (narrow()) {
                return (
                    side.width >= width - 4 && // thanh tab trải hết bề rộng
                    tops.size === 1 && // mọi tab nằm trên một hàng
                    section.width >= width - 4 && // nội dung dùng hết bề rộng (không còn ~130px)
                    getComputedStyle(document.querySelector(`${PAGE} .o_eduhr_role-card`)).display === "none" &&
                    body.scrollWidth <= width + 1 // trang không cuộn ngang
                );
            }
            return Math.round(side.width) === 240 && tops.size === tabs().length && section.width > width - 300;
        }, () => {
            const side = rect(".o_eduhr_side");
            const section = rect(".o_eduhr_body > section");
            const tops = [...new Set(tabs().map((tab) => Math.round(tab.getBoundingClientRect().top)))];
            const role = getComputedStyle(document.querySelector(`${PAGE} .o_eduhr_role-card`)).display;
            return `Bố cục sai ở khung ${window.innerWidth}px: menu ${Math.round(side.width)}px, nội dung ${Math.round(section.width)}px, tab trên ${tops.length} hàng, thẻ vai trò ${role}`;
        }),
    },
];

registry.category("web_tour.tours").add("edu_hr_personal_layout", {
    steps: () => [
        ...layoutSteps("Hồ sơ"),
        { content: "Mở tab Quá trình", trigger: `${PAGE} .o_eduhr_tab:contains('Quá trình')`, run: "click" },
        { content: "Tab Quá trình hiển thị", trigger: `${PAGE} .o_eduhr_block[data-block='work']` },
        ...layoutSteps("Quá trình"),
        {
            content: "Tab Quá trình có thể đọc: khối công tác rộng gần hết khung",
            trigger: `${PAGE} .o_eduhr_block[data-block='work']`,
            run: check(() => {
                const block = rect(".o_eduhr_block[data-block='work']");
                return narrow() ? block.width >= window.innerWidth - 40 : block.width > 400;
            }, () => "Khối quá trình quá hẹp"),
        },
        { content: "Về tab Hồ sơ", trigger: `${PAGE} .o_eduhr_tab:contains('Hồ sơ')`, run: "click" },
        { content: "Đang ở Hồ sơ", trigger: `${PAGE} .o_eduhr_tab.active:contains('Hồ sơ')` },
    ],
});
