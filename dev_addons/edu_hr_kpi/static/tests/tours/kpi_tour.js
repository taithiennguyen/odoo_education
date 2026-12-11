/** Tour tab "KPIs" (GĐ6a): nhân sự tự đánh giá và gửi; Trưởng khoa đánh giá/trả lại và xem báo cáo; Hiệu trưởng chỉ xem tổng hợp. */
import { registry } from "@web/core/registry";

const PAGE = ".o_eduhr_personal.eh";
const TAB = `${PAGE} .o_eduhr_tab:contains('KPIs')`;
const KPI = `${PAGE} .o_eduhr_kpi`;
const VALUE = (code) => `${KPI} .o_eduhr_kpi_value[data-code='${code}']`;

registry.category("web_tour.tours").add("edu_hr_kpi_self_submit", {
    steps: () => [
        { trigger: TAB, content: "Tab KPIs có trên Trang cá nhân", run: "click" },
        { trigger: `${KPI} .o_eduhr_kpi_mine .eh-badge:contains('Đang thực hiện')`, content: "Phiếu của tôi đang thực hiện" },
        { trigger: `${KPI} .o_eduhr_kpi_open`, content: "Mở phiếu", run: "click" },
        { trigger: `${KPI} .o_eduhr_kpi_lines`, content: "Hiện bảng tiêu chí" },
        { trigger: VALUE("GD"), content: "Nhập số đề tài hướng dẫn", run: "edit 2" },
        { trigger: VALUE("KL"), content: "Chấp hành quy chế: Đạt", run: "select 1" },
        { trigger: `${KPI} .o_eduhr_kpi_save`, content: "Lưu nháp", run: "click" },
        { trigger: `${KPI} .alert-success:contains('Đã lưu nháp')`, content: "Có thông báo đã lưu" },
        { trigger: `${KPI} .o_eduhr_kpi_self_score:contains('100')`, content: "Điểm tự đánh giá 100" },
        { trigger: `${KPI} .o_eduhr_kpi_submit`, content: "Gửi đánh giá", run: "click" },
        { trigger: `${KPI} .alert-success:contains('Đã gửi phiếu KPI')`, content: "Có thông báo đã gửi" },
        { trigger: `${KPI} .o_eduhr_card-title .eh-badge:contains('Đã gửi')`, content: "Phiếu ở trạng thái Đã gửi" },
        { trigger: `${KPI}:not(:has(.o_eduhr_kpi_submit))`, content: "Hết nút gửi sau khi đã gửi" },
        { trigger: `${KPI}:not(:has(.o_eduhr_kpi_final_score))`, content: "Chủ phiếu chưa thấy điểm của đơn vị" },
    ],
});

registry.category("web_tour.tours").add("edu_hr_kpi_unit_evaluate", {
    steps: () => [
        { trigger: TAB, content: "Tab KPIs của Trưởng khoa", run: "click" },
        {
            trigger: `${KPI} .o_eduhr_kpi_view[data-view='unit']:contains('Đơn vị đánh giá')`,
            content: "Có mục Đơn vị đánh giá",
            run: "click",
        },
        {
            trigger: `${KPI} .o_eduhr_kpi_unit tr:contains('Nhân sự khác KPI')`,
            content: "Thấy phiếu đã gửi của nhân sự trong khoa",
        },
        {
            trigger: `${KPI} .o_eduhr_kpi_unit tr:contains('Nhân sự khác KPI') .o_eduhr_kpi_open`,
            content: "Mở phiếu cần trả lại",
            run: "click",
        },
        { trigger: `${KPI} .o_eduhr_kpi_return`, content: "Trả lại", run: "click" },
        {
            trigger: `${KPI} .o_eduhr_kpi_return_reason`,
            content: "Nhập lý do trả lại",
            run: "edit Thiếu minh chứng hướng dẫn đề tài",
        },
        { trigger: `${KPI} .o_eduhr_kpi_return_confirm`, content: "Xác nhận trả lại", run: "click" },
        { trigger: `${KPI} .alert-success:contains('Đã trả lại phiếu')`, content: "Có thông báo đã trả lại" },
        { trigger: `${KPI} .o_eduhr_kpi_back`, content: "Về danh sách", run: "click" },
        {
            trigger: `${KPI} .o_eduhr_kpi_unit tr:contains('Nhân sự KPI tour') .o_eduhr_kpi_open`,
            content: "Mở phiếu cần đánh giá",
            run: "click",
        },
        { trigger: `${KPI} .o_eduhr_kpi_comment`, content: "Nhận xét của đơn vị", run: "edit Hoàn thành tốt" },
        { trigger: `${KPI} .o_eduhr_kpi_evaluate`, content: "Xác nhận đánh giá", run: "click" },
        { trigger: `${KPI} .alert-success:contains('Đã xác nhận đánh giá')`, content: "Có thông báo đã đánh giá" },
        { trigger: `${KPI} .o_eduhr_kpi_final_score:contains('100')`, content: "Điểm cuối 100" },
        { trigger: `${KPI} .o_eduhr_kpi_rating:contains('Xuất sắc')`, content: "Xếp loại Xuất sắc" },
    ],
});

registry.category("web_tour.tours").add("edu_hr_kpi_unit_report", {
    steps: () => [
        { trigger: TAB, content: "Tab KPIs của Trưởng khoa", run: "click" },
        {
            trigger: `${KPI} .o_eduhr_kpi_view[data-view='report']:contains('Báo cáo')`,
            content: "Có mục Báo cáo",
            run: "click",
        },
        { trigger: `${KPI} .o_eduhr_report_sheets`, content: "Hiện tổng số phiếu" },
        { trigger: `${KPI} .o_eduhr_report_evaluated:contains('1')`, content: "Một phiếu đã được đánh giá" },
        { trigger: `${KPI} .o_eduhr_report_ratings td:contains('Xuất sắc')`, content: "Phân bố xếp loại có Xuất sắc" },
        { trigger: `${KPI} .o_eduhr_report_units td:contains('Khoa tour KPI')`, content: "Bảng theo đơn vị trong khoa" },
        {
            trigger: `${KPI} .o_eduhr_report_admin_only:contains('1 phiếu do Admin đánh giá')`,
            content: "Ghi chú phiếu do Admin đánh giá (phiếu của chính Trưởng khoa)",
        },
        {
            trigger: `${KPI} .o_eduhr_report_people_table td:contains('Nhân sự KPI tour')`,
            content: "Trưởng khoa thấy từng người trong khoa",
        },
    ],
});

registry.category("web_tour.tours").add("edu_hr_kpi_rector_report", {
    steps: () => [
        { trigger: TAB, content: "Tab KPIs của Hiệu trưởng", run: "click" },
        {
            trigger: `${KPI} .o_eduhr_kpi_view[data-view='report']:contains('Báo cáo')`,
            content: "Có mục Báo cáo",
            run: "click",
        },
        { trigger: `${KPI} .o_eduhr_report_sheets`, content: "Hiện số liệu tổng hợp" },
        { trigger: `${KPI} .o_eduhr_report_units td:contains('Khoa tour KPI')`, content: "Theo Khoa/Viện" },
        {
            trigger: `${KPI}:contains('chỉ số liệu tổng hợp'):not(:has(.o_eduhr_report_people_table))`,
            content: "Không có danh sách từng người",
        },
        { trigger: `${KPI}:not(:has(.o_eduhr_report_admin_only))`, content: "Không có ghi chú về danh sách" },
        {
            trigger: `${KPI}:not(:contains('Nhân sự KPI tour'))`,
            content: "Không có tên nhân sự nào",
        },
        {
            trigger: `${KPI}:not(:has(.o_eduhr_kpi_view[data-view='unit']))`,
            content: "Hiệu trưởng không có màn Đơn vị đánh giá",
        },
    ],
});

registry.category("web_tour.tours").add("edu_hr_kpi_unit_dashboard", {
    steps: () => [
        { trigger: TAB, content: "Tab KPIs của Trưởng khoa", run: "click" },
        {
            trigger: `${KPI} .o_eduhr_kpi_view[data-view='overview']:contains('Tổng quan')`,
            content: "Có mục Tổng quan",
            run: "click",
        },
        { trigger: `${KPI} .o_eduhr_dash_done:contains('1 / 3')`, content: "Một trên hai phiếu đã được đánh giá" },
        { trigger: `${KPI} .o_eduhr_dash_progress td:contains('Khoa tour KPI')`, content: "Tiến độ theo đơn vị" },
        { trigger: `${KPI} .o_eduhr_dash_progress .o_eduhr_kpi_stack`, content: "Thanh tiến độ xếp chồng" },
        { trigger: `${KPI} .o_eduhr_dash_research .eh-empty`, content: "Chưa có tiêu chí giờ NCKH nên bảng đạt chỉ tiêu trống" },
        { trigger: `${KPI} .o_eduhr_dash_ratings td:contains('Xuất sắc')`, content: "Phân bố xếp loại" },
        { trigger: `${KPI} .o_eduhr_dash_self_overdue`, content: "Số phiếu quá hạn tự đánh giá" },
    ],
});

registry.category("web_tour.tours").add("edu_hr_kpi_rector_dashboard", {
    steps: () => [
        { trigger: TAB, content: "Tab KPIs của Hiệu trưởng", run: "click" },
        {
            trigger: `${KPI} .o_eduhr_kpi_view[data-view='overview']:contains('Tổng quan')`,
            content: "Có mục Tổng quan",
            run: "click",
        },
        { trigger: `${KPI} .o_eduhr_dash_progress td:contains('Khoa tour KPI')`, content: "Tiến độ theo Khoa/Viện" },
        {
            trigger: `${KPI}:contains('chỉ số liệu tổng hợp'):not(:contains('Nhân sự KPI tour')):not(:has(.o_eduhr_report_people_table))`,
            content: "Chỉ số liệu tổng hợp, không có tên nhân sự",
        },
    ],
});
