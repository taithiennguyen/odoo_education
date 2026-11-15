/** Trang cá nhân (OWL client action): giao diện Giảng viên / Chuyên viên. */
import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";

export class EduHrPersonalPage extends Component {
    static template = "edu_hr.PersonalPage";
    static props = { ...standardActionServiceProps };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.state = useState({
            loading: true,
            error: "",
            tab: "profile",
            data: null,
        });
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
        return [
            { key: "profile", label: "Hồ sơ", icon: "fa fa-id-card" },
            { key: "history", label: "Quá trình", icon: "fa fa-history" },
            { key: "payslip", label: "Bảng lương", icon: "fa fa-money" },
        ];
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

    async onChangePassword() {
        const recs = await this.orm.call(this.pageModel, "create", [{}]);
        const id = Array.isArray(recs) ? recs[0] : recs;
        const action = await this.orm.call(this.pageModel, "action_change_password", [[id]]);
        this.action.doAction(action);
    }
}

registry.category("actions").add("edu_hr_personal_page", EduHrPersonalPage);
