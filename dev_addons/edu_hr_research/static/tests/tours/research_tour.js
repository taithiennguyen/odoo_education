/** Tour tab "Nghiên cứu khoa học" (GĐ2): nhân sự kê khai và gửi duyệt; Trưởng khoa duyệt trên Trang cá nhân. */
import { registry } from "@web/core/registry";

const PAGE = ".o_eduhr_personal.eh";
const TAB = `${PAGE} .o_eduhr_tab:contains('Nghiên cứu khoa học')`;
const RESEARCH = `${PAGE} .o_eduhr_research`;

registry.category("web_tour.tours").add("edu_hr_research_declare", {
    steps: () => [
        { trigger: TAB, content: "Tab NCKH có trên Trang cá nhân", run: "click" },
        { trigger: `${RESEARCH} .o_eduhr_research_year`, content: "Hiện danh sách theo năm học" },
        { trigger: `${RESEARCH} .o_eduhr_research_new`, content: "Kê khai mới", run: "click" },
        {
            trigger: `${RESEARCH} .o_eduhr_research_activity`,
            content: "Chọn loại hoạt động",
            run: "selectByLabel Bài báo thử tour",
        },
        { trigger: `${RESEARCH} .o_eduhr_research_name`, content: "Tên công trình", run: "edit Bài báo kiểm thử tour" },
        {
            trigger: `${RESEARCH} .o_eduhr_research_participants_form td:contains('Nhân sự kê khai tour')`,
            content: "Người kê khai đã là người tham gia vai chính",
        },
        { trigger: `${RESEARCH} .o_eduhr_research_save_submit`, content: "Lưu và gửi duyệt", run: "click" },
        {
            trigger: `${RESEARCH} .o_eduhr_card-title:contains('Bài báo kiểm thử tour') .eh-badge:contains('Chờ duyệt')`,
            content: "Bản ghi ở trạng thái Chờ duyệt",
        },
        {
            trigger: `${RESEARCH} .o_eduhr_research_participants td:contains('800')`,
            content: "Một mình một công trình: được toàn bộ 800 giờ",
        },
        { trigger: `${RESEARCH} .o_eduhr_research_back`, content: "Về danh sách", run: "click" },
        {
            trigger: `${RESEARCH} .o_eduhr_research_table tr:contains('Bài báo kiểm thử tour') .eh-badge:contains('Chờ duyệt')`,
            content: "Danh sách hiện bản ghi vừa gửi",
        },
    ],
});

registry.category("web_tour.tours").add("edu_hr_research_approve", {
    steps: () => [
        { trigger: TAB, content: "Tab NCKH có trên Trang cá nhân của Trưởng khoa", run: "click" },
        {
            trigger: `${RESEARCH} button[data-view='pending']:contains('Chờ tôi duyệt')`,
            content: "Trưởng khoa có danh sách chờ duyệt",
            run: "click",
        },
        {
            trigger: `${RESEARCH} .o_eduhr_research_open:contains('Bài báo chờ trưởng khoa duyệt')`,
            content: "Mở bản ghi chờ duyệt trong đơn vị",
            run: "click",
        },
        { trigger: `${RESEARCH} .o_eduhr_research_approve`, content: "Duyệt", run: "click" },
        {
            trigger: `${RESEARCH} .o_eduhr_card-title:contains('Bài báo chờ trưởng khoa duyệt') .eh-badge:contains('Đã duyệt')`,
            content: "Bản ghi đã duyệt",
        },
        {
            trigger: `${RESEARCH} .alert-success:contains('Đã duyệt bản ghi')`,
            content: "Có thông báo đã duyệt",
        },
    ],
});
