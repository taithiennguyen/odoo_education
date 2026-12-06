/** Tour nút chính chuẩn của Odoo (khối BUTTONS của edu_hr_theme.css): một màn chuẩn không thuộc edu_hr. */
import { registry } from "@web/core/registry";

function fail(message) {
    throw new Error(message);
}

registry.category("web_tour.tours").add("edu_hr_odoo_primary_button", {
    steps: () => [
        { trigger: ".o_control_panel .btn.btn-primary", content: "Nút chính của một màn chuẩn Odoo (Danh bạ → Mới)" },
        {
            trigger: ".o_control_panel .btn.btn-primary",
            content: "Nút chính chuẩn của Odoo là cam #ff4f00, chữ tối #1a1a1a",
            run: () => {
                const css = getComputedStyle(document.querySelector(".o_control_panel .btn.btn-primary"));
                if (css.backgroundColor !== "rgb(255, 79, 0)" || css.color !== "rgb(26, 26, 26)") {
                    fail(`Nút chính chuẩn: nền ${css.backgroundColor}, chữ ${css.color}`);
                }
            },
        },
        {
            trigger: "body",
            content: "Nút phụ chuẩn của Odoo (ngoài edu_hr) không bị đổi màu",
            run: () => {
                const secondary = document.querySelector(".o_control_panel .btn.btn-secondary");
                if (secondary && getComputedStyle(secondary).backgroundColor === "rgb(255, 79, 0)") {
                    fail("Nút phụ chuẩn của Odoo không được thành cam");
                }
            },
        },
    ],
});
