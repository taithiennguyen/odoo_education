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

registry.category("web_tour.tours").add("edu_hr_research_summary_card", {
    steps: () => [
        { trigger: TAB, content: "Tab NCKH có trên Trang cá nhân", run: "click" },
        {
            trigger: `${RESEARCH} .o_eduhr_research_summary:contains('Định mức thực tính'):contains('Hoàn thành')`,
            content: "Thẻ tổng hợp năm học của chính mình: định mức, kết quả, đánh giá",
        },
        {
            trigger: `${RESEARCH} .o_eduhr_research_summary:contains('500')`,
            content: "Định mức thực tính 500 giờ",
        },
        {
            trigger: `${RESEARCH}:not(:has(.o_eduhr_research_report_open))`,
            content: "Nhân sự thường không có nút Thống kê",
        },
    ],
});

registry.category("web_tour.tours").add("edu_hr_research_report", {
    steps: () => [
        { trigger: TAB, content: "Tab NCKH của Trưởng khoa", run: "click" },
        {
            trigger: `${RESEARCH} .o_eduhr_research_report_open`,
            content: "Trưởng khoa có nút Thống kê",
            run: "click",
        },
        {
            trigger: `${RESEARCH} .o_eduhr_report_units td:contains('Bộ môn tour')`,
            content: "Bảng theo đơn vị trong phạm vi quản lý",
        },
        {
            trigger: `${RESEARCH} .o_eduhr_report_hours:contains('800')`,
            content: "Tổng giờ đã duyệt của đơn vị",
        },
        {
            trigger: `${RESEARCH} .o_eduhr_report_rate:contains('100')`,
            content: "Tỷ lệ hoàn thành định mức",
        },
        {
            trigger: `${RESEARCH} .o_eduhr_report_people_table td:contains('Nhân sự kê khai tour')`,
            content: "Danh sách từng người trong đơn vị",
        },
        { trigger: `${RESEARCH} .o_eduhr_research_report_back`, content: "Về danh sách", run: "click" },
        { trigger: `${RESEARCH} .o_eduhr_research_new`, content: "Trở lại màn danh sách" },
    ],
});

registry.category("web_tour.tours").add("edu_hr_research_rector_report", {
    steps: () => [
        { trigger: TAB, content: "Tab NCKH của Hiệu trưởng", run: "click" },
        {
            trigger: `${RESEARCH} .o_eduhr_research_report_open`,
            content: "Hiệu trưởng có nút Thống kê",
            run: "click",
        },
        {
            trigger: `${RESEARCH} .o_eduhr_research_report:contains('chỉ số liệu tổng hợp')`,
            content: "Nhãn cho biết đây là số liệu tổng hợp",
        },
        {
            trigger: `${RESEARCH} .o_eduhr_report_units td:contains('Khoa tour')`,
            content: "Bảng theo Khoa/Viện",
        },
        {
            trigger: `${RESEARCH} .o_eduhr_report_hours:contains('800')`,
            content: "Tổng giờ đã duyệt toàn trường",
        },
        {
            trigger: `${RESEARCH} .o_eduhr_research_report:not(:has(.o_eduhr_report_people_table))`,
            content: "Không có danh sách từng người",
        },
        { trigger: `${RESEARCH} .o_eduhr_research_report_back`, content: "Về màn trước", run: "click" },
    ],
});
