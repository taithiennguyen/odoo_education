/** Tour điểm mở rộng tab của Trang cá nhân (G1, 10/12/2026): tab do module khác thêm hiện đúng, tải lại giữ nguyên tab,
 * tab thiếu Component bị bỏ, ba tab chính vẫn dùng được. Component dưới đây chỉ có trong bộ test. */
import { Component, xml } from "@odoo/owl";
import { registry } from "@web/core/registry";

class ProbeTab extends Component {
    static template = xml`
        <div class="o_eduhr_probe_tab">
            <span class="o_probe_text" t-out="props.data.text"/>
            <span class="o_probe_mode" t-out="props.mode"/>
            <button type="button" class="o_probe_reload btn btn-secondary" t-on-click="() => props.reload()">Tải lại</button>
        </div>`;
    static props = ["*"];
}
registry.category("edu_hr.personal_tabs").add("probe_tab", { Component: ProbeTab });

const PAGE = ".o_eduhr_personal.eh";
const ACTIVE_TAB = `${PAGE} .o_eduhr_tab.active`;

function check(condition, message) {
    return () => {
        if (!condition()) {
            throw new Error(message);
        }
    };
}

registry.category("web_tour.tours").add("edu_hr_personal_extension", {
    steps: () => [
        { trigger: `${PAGE} .o_eduhr_tab:contains('Hồ sơ')`, content: "Trang đã dựng xong" },
        {
            trigger: PAGE,
            content: "Ba tab chính rồi tab thử nghiệm; tab thiếu Component không hiện",
            run: check(() => {
                const labels = [...document.querySelectorAll(`${PAGE} .o_eduhr_tab`)].map((el) => el.innerText.trim());
                return JSON.stringify(labels) === JSON.stringify(["Hồ sơ", "Quá trình", "Bảng lương", "Tab thử nghiệm"]);
            }, "Thanh tab phải là: Hồ sơ, Quá trình, Bảng lương, Tab thử nghiệm"),
        },
        { trigger: `${PAGE} .o_eduhr_tab:contains('Tab thử nghiệm')`, content: "Mở tab mở rộng", run: "click" },
        {
            trigger: `${PAGE} .o_eduhr_probe_tab .o_probe_text`,
            content: "Component nhận dữ liệu và vai trò từ máy chủ",
            run: check(
                () =>
                    document.querySelector(`${PAGE} .o_probe_text`).innerText.trim() === "Lần 1" &&
                    document.querySelector(`${PAGE} .o_probe_mode`).innerText.trim() === "lecturer",
                "Tab mở rộng phải nhận data.text = Lần 1 và mode = lecturer"
            ),
        },
        { trigger: `${PAGE} .o_probe_reload`, content: "Tải lại từ tab mở rộng", run: "click" },
        {
            trigger: `${PAGE} .o_probe_text:contains('Lần 2')`,
            content: "Dữ liệu là của lần gọi máy chủ thứ hai",
        },
        {
            trigger: `${ACTIVE_TAB}:contains('Tab thử nghiệm')`,
            content: "Sau khi tải lại vẫn ở tab mở rộng, không bị đưa về tab Hồ sơ",
        },
        { trigger: `${PAGE} .o_eduhr_tab:contains('Quá trình')`, content: "Tab chính Quá trình vẫn dùng được", run: "click" },
        { trigger: `${PAGE} .o_eduhr_block[data-block='work']`, content: "Khối Quá trình công tác hiện" },
        {
            trigger: PAGE,
            content: "Nội dung tab mở rộng đã biến mất",
            run: check(() => !document.querySelector(`${PAGE} .o_eduhr_probe_tab`), "Tab mở rộng không được còn trên màn hình"),
        },
        { trigger: `${PAGE} .o_eduhr_tab:contains('Hồ sơ')`, content: "Về tab Hồ sơ", run: "click" },
        { trigger: `${PAGE} .o_eduhr_card-title:contains('Thông tin')`, content: "Tab Hồ sơ vẫn hiện thẻ thông tin" },
    ],
});
