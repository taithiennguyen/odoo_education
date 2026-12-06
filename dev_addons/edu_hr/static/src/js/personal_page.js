/** Trang cá nhân (OWL client action): giao diện Giảng viên / Chuyên viên. */
import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";
import { formatDate, formatDatesIn } from "./edu_hr_format";

// Ba nhóm quá trình đã nằm trong bảng quyết định thống nhất (không hiện lặp ở các thẻ riêng).
const IN_DECISION_TABLE = ["Bổ nhiệm", "Khen thưởng", "Kỷ luật"];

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
            kind: "all",
            view: "table",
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
            this.state.kind = "all";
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
        return [
            { key: "profile", label: "Hồ sơ", icon: "fa fa-id-card" },
            { key: "history", label: "Quá trình", icon: "fa fa-history" },
            { key: "payslip", label: "Bảng lương", icon: "fa fa-money" },
        ];
    }

    /** Chip lọc: "Tất cả" + các loại thực sự có dòng. */
    get decisionChips() {
        const counts = {};
        const labels = {};
        for (const row of this.data.decisions) {
            counts[row.kind] = (counts[row.kind] || 0) + 1;
            labels[row.kind] = row.kind_label;
        }
        return [
            { key: "all", label: "Tất cả", count: this.data.decisions.length },
            ...Object.keys(counts).map((key) => ({ key, label: labels[key], count: counts[key] })),
        ];
    }

    get visibleDecisions() {
        const rows = this.data.decisions;
        return this.state.kind === "all" ? rows : rows.filter((row) => row.kind === this.state.kind);
    }

    get otherProcesses() {
        return this.data.processes.filter((proc) => !IN_DECISION_TABLE.includes(proc.title));
    }

    pickKind(kind) {
        this.state.kind = kind;
    }

    pickView(view) {
        this.state.view = view;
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
