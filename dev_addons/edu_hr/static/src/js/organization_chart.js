import { Component, onWillStart, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";

function searchKey(value) {
    return value.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").replaceAll("đ", "d").trim();
}

class EduHrOrganizationChart extends Component {
    static template = "edu_hr.OrganizationChart";
    static props = { ...standardActionServiceProps };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.viewport = useRef("viewport");
        this.state = useState({ branch: null, profile: null, filter: "", busy: false, error: "" });
        onWillStart(() => this.openBranch());
    }

    get unitGroups() {
        const branch = this.state.branch;
        const groups = branch.overview
            ? branch.overview.groups
            : [{ key: "children", label: "Đơn vị trực thuộc", units: branch.children }];
        const key = searchKey(this.state.filter);
        return groups.map((group) => ({
            ...group,
            units: group.units.filter(
                (unit) => !key || searchKey(`${unit.name} ${unit.code} ${unit.type}`).includes(key),
            ),
        })).filter((group) => group.units.length);
    }

    get leadership() {
        return ["head", "deputy"].map((rank) => ({
            rank,
            members: this.state.branch.members.filter((member) => member.group === rank),
        })).filter((level) => level.members.length);
    }

    get roster() {
        const memberGroups = [
            ["lecturer", "Giảng viên"], ["secretary", "Thư ký"], ["staff", "Nhân sự khác"],
        ];
        return memberGroups.map(([key, label]) => ({
            key, label, members: this.state.branch.members.filter((member) => member.group === key),
        })).filter((group) => group.members.length);
    }

    initials(name) {
        return name.trim().split(/\s+/u).slice(-2)
            .map((part) => Array.from(part)[0]).join("").toLocaleUpperCase("vi");
    }

    async load(method, args, key) {
        if (this.state.busy) {
            return;
        }
        this.state.busy = true;
        this.state.error = "";
        this.state.profile = null;
        try {
            this.state[key] = await this.orm.call("edu.hr.organization.chart", method, args);
            return true;
        } catch (error) {
            this.state.branch = null;
            this.state.error = error?.data?.message || "Không tải được sơ đồ.";
        } finally {
            this.state.busy = false;
        }
    }

    async openBranch(unitId = false) {
        const previous = this.state.branch?.unit?.id || false;
        if (await this.load("get_branch", [unitId], "branch")) {
            if (unitId !== previous) {
                this.state.filter = "";
            }
            if (this.viewport.el) {
                this.viewport.el.scrollTop = 0;
            }
        }
    }

    openRoot() {
        return this.openBranch();
    }

    async openMember(employeeId) {
        const unit = this.state.branch.unit;
        if (await this.load("get_member_profile", [unit.id, employeeId], "profile") && this.viewport.el) {
            this.viewport.el.scrollTop = 0;
        }
    }

    closeProfile() {
        return this.openBranch(this.state.branch.unit.id);
    }

    openManagementProfile() {
        return this.action.doAction(this.state.profile.management_action);
    }

    openAllStaff() {
        return this.action.doAction("edu_hr.action_employee_profiles");
    }

    openUnits() {
        return this.action.doAction("edu_hr.action_units");
    }
}

registry.category("actions").add("edu_hr_organization_chart", EduHrOrganizationChart);
