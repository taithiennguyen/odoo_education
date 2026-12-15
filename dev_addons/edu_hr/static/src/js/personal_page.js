/** Trang cá nhân (OWL client action): giao diện Giảng viên / Chuyên viên. */
import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";
import { formatDate, formatDatesIn } from "./edu_hr_format";

// 9 khối của tab Quá trình (Xếp bậc là khối thứ 9, A5), 8 khối đầu đúng thứ tự trước Đợt U. Mỗi khối có thanh tiêu đề riêng; số trên tiêu đề = số dòng hiển thị.
const PROCESS_BLOCKS = [
    { key: "salary", title: "Diễn biến lương" },
    { key: "personal", title: "Lịch sử bản thân" },
    { key: "training", title: "Đào tạo" },
    { key: "refresher", title: "Bồi dưỡng" },
];
// Khối quyết định lấy dòng từ `decisions` (có số quyết định, trạng thái, tệp). Bổ nhiệm hiện cả ngày kết thúc.
const DECISION_BLOCKS = [
    { key: "appointment", title: "Bổ nhiệm", kind: "appointment", range: true },
    { key: "reward", title: "Khen thưởng", kind: "reward", range: false },
    { key: "discipline", title: "Kỷ luật", kind: "discipline", range: false },
];

// Điểm mở rộng tab: module khác đăng ký `registry.category("edu_hr.personal_tabs").add(key, { Component })`.
// Tab chỉ hiện khi máy chủ trả đúng `key` trong `extra_tabs` (máy chủ quyết định ai thấy tab nào) và có Component.
export const personalTabsRegistry = registry.category("edu_hr.personal_tabs");
const CORE_TABS = [
    { key: "profile", label: "Hồ sơ", icon: "fa fa-id-card" },
    { key: "history", label: "Quá trình", icon: "fa fa-history" },
    { key: "payslip", label: "Bảng lương", icon: "fa fa-money" },
];

export class EduHrPersonalPage extends Component {
    static template = "edu_hr.PersonalPage";
    static props = { ...standardActionServiceProps };

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.state = useState({
            loading: true,
            error: "",
            tab: "profile",
            data: null,
        });
        this.formatDate = formatDate;
        this.formatDatesIn = formatDatesIn;
        this.pageModel = "edu.hr.personal.view";
        onWillStart(() => this.load(this.props.action?.context?.edu_hr_view_mode || null));
    }

    async load(viewMode) {
        this.state.loading = true;
        this.state.error = "";
        try {
            this.state.data = await this.orm.call(
                this.pageModel,
                "get_personal_page",
                [viewMode || false]
            );
            this.state.tab = "profile";
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || "Lỗi không xác định";
        } finally {
            this.state.loading = false;
        }
    }

    get data() {
        return this.state.data;
    }

    get tabs() {
        return [...CORE_TABS, ...this.extraTabs.map(({ key, label, icon }) => ({ key, label, icon }))];
    }

    /** Tab do module khác thêm: máy chủ đã lọc và sắp xếp; bỏ tab chưa có Component đăng ký, bỏ khóa trùng tab chính. */
    get extraTabs() {
        const coreKeys = CORE_TABS.map((tab) => tab.key);
        return (this.data?.extra_tabs || []).filter(
            (tab) => !coreKeys.includes(tab.key) && personalTabsRegistry.contains(tab.key)
        );
    }

    /** Tab mở rộng đang chọn kèm Component để `t-component` dựng; null nếu đang ở tab chính. */
    get currentExtraTab() {
        const tab = this.extraTabs.find((item) => item.key === this.state.tab);
        return tab ? { ...tab, Component: personalTabsRegistry.get(tab.key).Component } : null;
    }

    /** Tải lại dữ liệu mà không đóng tab và không hiện màn hình chờ (tab mở rộng gọi sau khi lưu). */
    async refresh() {
        const tab = this.state.tab;
        this.state.data = await this.orm.call(this.pageModel, "get_personal_page", [this.data?.mode || false]);
        this.state.tab = tab;
    }

    /** Dòng của khối Quá trình công tác: giai đoạn trước/tại trường (hr.version) + kiêm nhiệm + điều chuyển; mới nhất trước. */
    get workRows() {
        const rows = [];
        for (const row of this.data.decisions) {
            if (row.kind === "concurrent" || row.kind === "transfer") {
                rows.push({
                    date: row.date, date_to: row.date_to, stage: row.kind_label, content: row.content,
                    decision_no: row.decision_no, state: row.state, state_label: row.state_label, files: row.files,
                });
            }
        }
        for (const row of this.data.work_timeline) {
            if (row.type === "concurrent") {
                continue; // đã có ở trên, kèm số quyết định, trạng thái và tệp
            }
            const open = row.type === "main" && !row.date_to;
            rows.push({
                date: row.date_from, date_to: row.date_to, stage: row.label,
                content: [row.department, row.job].filter(Boolean).join(" – "), decision_no: "",
                state: open ? "ok" : "gone", state_label: open ? "Hiện tại" : "Đã kết thúc", files: [],
            });
        }
        return rows.sort((a, b) => (b.date || "").localeCompare(a.date || ""));
    }

    /** Chín khối theo thứ tự cố định; mỗi khối: { key, title, type, rows }. */
    get blocks() {
        const data = this.data;
        const blocks = [{ key: "work", title: "Quá trình công tác", type: "work", rows: this.workRows }];
        for (const spec of PROCESS_BLOCKS) {
            const proc = data.processes.find((item) => item.title === spec.title);
            blocks.push({ key: spec.key, title: spec.title, type: "process", rows: proc ? proc.rows : [] });
        }
        for (const spec of DECISION_BLOCKS) {
            blocks.push({
                key: spec.key, title: spec.title, type: "decision",
                rows: data.decisions.filter((row) => row.kind === spec.kind),
                period: (row) =>
                    spec.range
                        ? `${formatDate(row.date) || "…"} – ${formatDate(row.date_to) || "nay"}`
                        : formatDate(row.date) || "—",
            });
        }
        const grade = data.processes.find((item) => item.title === "Xếp bậc");
        blocks.push({ key: "grade", title: "Xếp bậc", type: "process", rows: grade ? grade.rows : [] });
        return blocks;
    }

    async switchMode(mode) {
        if (!this.data || this.data.mode === mode) {
            return;
        }
        try {
            await this.orm.call(this.pageModel, "switch_view_mode", [mode]);
            await this.load(mode);
            this.notification.add(
                `Đã chuyển sang giao diện ${mode === "lecturer" ? "Giảng viên" : "Chuyên viên"}`,
                { type: "success" }
            );
        } catch (error) {
            this.notification.add(error?.data?.message || error?.message, { type: "danger" });
        }
    }

    selectTab(tab) {
        this.state.tab = tab;
    }
}

registry.category("actions").add("edu_hr_personal_page", EduHrPersonalPage);
