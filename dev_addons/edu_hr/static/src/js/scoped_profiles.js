import { Component, onWillStart, useState } from "@odoo/owl";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";

const PROFILE_FIELDS = [
    { name: "name", label: "Họ và tên", max: 200, required: true },
    { name: "staff_code", label: "Mã nhân sự", max: 64, required: true },
    { name: "alias_name", label: "Tên gọi khác", max: 120 },
    { name: "civil_servant_no", label: "Số hiệu công chức", max: 120 },
    { name: "position_title", label: "Chức vụ", max: 200 },
    { name: "work_email", label: "Email công việc", type: "email", max: 254 },
    { name: "work_phone", label: "Điện thoại cơ quan", type: "tel", max: 64 },
    { name: "is_lecturer", label: "Giảng viên", type: "checkbox" },
    { name: "is_staff", label: "Chuyên viên", type: "checkbox" },
];

class EduHrScopedProfiles extends Component {
    static template = "edu_hr.ScopedProfiles";
    static props = { ...standardActionServiceProps };

    setup() {
        this.orm = useService("orm");
        this.dialog = useService("dialog");
        this.state = useState({
            workspaces: [], workspace: null, dashboard: null,
            search: "", draftSearch: "", offset: 0, hasNext: false, rows: [],
            profile: null, draft: null, creating: false, departmentId: "", busy: false,
            error: "", message: "",
        });
        onWillStart(() => this.run(async () => {
            this.state.workspaces = await this.call("get_workspace");
            await this.selectWorkspace(this.state.workspaces[0]);
        }));
    }

    get formFields() {
        return PROFILE_FIELDS.filter(field => this.state.creating ||
            this.state.profile?.editable_fields.includes(field.name));
    }

    call(method, args = []) {
        return this.orm.call("edu.hr.scoped.profile", method, args);
    }

    async selectWorkspace(workspace) {
        this.state.workspace = workspace;
        this.state.draftSearch = "";
        this.state.search = "";
        this.state.rows = [];
        this.state.profile = null;
        this.state.draft = null;
        this.state.creating = false;
        this.state.offset = 0;
        this.state.hasNext = false;
        this.state.dashboard = null;
        this.state.dashboard = workspace.scope === "school"
            ? await this.call("school_dashboard", [workspace.id])
            : null;
        await this.fetchPage(0, "");
    }

    changeWorkspace(event) {
        const workspace = this.state.workspaces.find(item => item.id === Number(event.target.value));
        return this.run(() => this.selectWorkspace(workspace));
    }

    setProfile(profile) {
        this.state.creating = false;
        this.state.profile = profile;
        this.state.draft = this.newDraft(profile);
    }

    newDraft(profile = {}) {
        return Object.fromEntries(PROFILE_FIELDS.map(field => [
            field.name, profile[field.name] || (field.type === "checkbox" ? false : ""),
        ]));
    }

    create() {
        this.state.error = "";
        this.state.message = "";
        this.state.creating = true;
        this.state.profile = null;
        this.state.draft = this.newDraft();
        this.state.departmentId = String(this.state.workspace.department_id);
    }

    confirmRemoval(target) {
        const { id } = this.state.profile;
        const { id: grantId } = this.state.workspace;
        const archive = target.kind === "main";
        this.dialog.add(ConfirmationDialog, {
            title: archive ? "Lưu trữ hồ sơ" : "Kết thúc kiêm nhiệm",
            body: archive
                ? "Hồ sơ sẽ được lưu trữ và vẫn giữ lịch sử."
                : `Kết thúc phân công tại ${target.name} và giữ lịch sử phân công.`,
            confirmLabel: archive ? "Lưu trữ" : "Kết thúc kiêm nhiệm",
            cancelLabel: "Hủy",
            confirm: () => this.run(async () => {
                const result = await this.call("remove_profile", [id, target.id, grantId]);
                this.state.profile = null;
                this.state.draft = null;
                this.state.message = result === "archived"
                    ? "Đã lưu trữ hồ sơ."
                    : "Đã kết thúc kiêm nhiệm tại đơn vị.";
                await this.fetchPage(0, this.state.search);
            }),
        });
    }

    async run(action) {
        if (this.state.busy) {
            return;
        }
        this.state.busy = true;
        this.state.error = "";
        this.state.message = "";
        try {
            await action();
        } catch (error) {
            this.state.error = error?.data?.message || "Không thực hiện được yêu cầu.";
        } finally {
            this.state.busy = false;
        }
    }

    async fetchPage(offset, search) {
        const result = await this.call("list_profiles", [search, offset, this.state.workspace.id]);
        this.state.search = search;
        this.state.offset = offset;
        this.state.rows = result.rows;
        this.state.hasNext = result.has_next;
    }

    async loadPage(offset, search = this.state.search) {
        await this.run(async () => {
            await this.fetchPage(offset, search);
            this.state.profile = null;
            this.state.creating = false;
            this.state.draft = null;
        });
    }

    searchProfiles() {
        return this.loadPage(0, this.state.draftSearch.trim());
    }

    previous() {
        return this.loadPage(Math.max(0, this.state.offset - 25));
    }

    next() {
        return this.loadPage(this.state.offset + 25);
    }

    back() {
        return this.loadPage(this.state.offset);
    }

    async open(employeeId) {
        await this.run(async () => {
            const profile = await this.call("read_profile", [employeeId, this.state.workspace.id]);
            this.setProfile(profile);
        });
    }

    async save() {
        await this.run(async () => {
            const { creating, draft, profile, workspace, departmentId } = this.state;
            const original = this.newDraft(profile || {});
            const values = Object.fromEntries(this.formFields
                .filter(field => creating || draft[field.name] !== original[field.name])
                .map(field => [field.name, draft[field.name]]));
            if (!Object.keys(values).length) {
                return;
            }
            const result = creating
                ? await this.call("create_profile", [Number(departmentId), values, workspace.id])
                : await this.call("update_profile", [profile.id, values, workspace.id]);
            this.setProfile(result);
            this.state.message = creating ? "Đã thêm hồ sơ." : "Đã lưu hồ sơ.";
        });
    }
}

registry.category("actions").add("edu_hr_scoped_profiles", EduHrScopedProfiles);
