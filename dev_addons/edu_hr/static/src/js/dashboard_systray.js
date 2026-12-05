/** Mục "Dashboard nhân sự" trên thanh trên: chỉ hiện khi máy chủ báo người dùng có ít nhất một dashboard. */
import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class EduHrDashboardSystray extends Component {
    static template = "edu_hr.DashboardSystray";
    static props = {};

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ ready: false, entries: [] });
        onWillStart(async () => {
            try {
                this.state.entries = await this.orm.call("edu.hr.dashboard", "get_entries", []);
            } catch {
                this.state.entries = [];
            }
            this.state.ready = true;
        });
    }

    open() {
        // Trang "Không gian nhân sự" (client action sẵn có) hiện dashboard theo vai của người dùng.
        return this.action.doAction("edu_hr.action_scoped_profiles");
    }
}

registry.category("systray").add("edu_hr.DashboardSystray", { Component: EduHrDashboardSystray }, { sequence: 20 });
