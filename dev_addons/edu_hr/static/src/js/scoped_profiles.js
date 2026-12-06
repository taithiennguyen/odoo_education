import { Component, onWillStart, useState } from "@odoo/owl";
import { ConfirmationDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";
import { EduHrDashboard } from "./dashboard";

const PROFILE_FIELDS = [
    { name: "name", label: "Họ và tên", max: 200, required: true },
    { name: "staff_code", label: "Mã nhân sự", max: 64, required: true },
    { name: "alias_name", label: "Tên gọi khác", max: 120 },
    { name: "civil_servant_no", label: "Số hiệu công chức", max: 120 },
    { name: "work_email", label: "Email công việc", type: "email", max: 254 },
    { name: "work_phone", label: "Điện thoại cơ quan", type: "tel", max: 64 },
    { name: "is_lecturer", label: "Giảng viên", type: "checkbox" },
    { name: "is_staff", label: "Chuyên viên", type: "checkbox" },
];

const DATE = "date";
const TEXT = "text";
const AREA = "textarea";
const CHECK = "checkbox";
// Whitelist trường theo loại quá trình (khớp PROCESS_SPECS ở máy chủ; máy chủ kiểm lại từng lần gọi).
const NOTE = { name: "note", label: "Ghi chú", type: AREA, max: 4000 };
const PROCESS_FIELDS = {
    "edu.hr.personal.history": [
        { name: "date_from", label: "Từ ngày", type: DATE }, { name: "date_to", label: "Đến ngày", type: DATE },
        { name: "date_approx", label: "Ngày ước lượng", type: CHECK },
        { name: "content", label: "Nội dung", type: AREA, max: 4000 }, NOTE,
    ],
    "edu.hr.work.history": [
        { name: "date_from", label: "Từ ngày", type: DATE }, { name: "date_to", label: "Đến ngày", type: DATE },
        { name: "content", label: "Nội dung công tác", type: AREA, max: 4000 }, NOTE,
    ],
    "edu.hr.training": [
        { name: "date_start", label: "Ngày nhập học", type: DATE }, { name: "date_end", label: "Ngày tốt nghiệp", type: DATE },
        { name: "date_approx", label: "Ngày ước lượng", type: CHECK },
        { name: "training_level", label: "Trình độ", type: TEXT, max: 200 }, NOTE,
    ],
    "edu.hr.refresher": [
        { name: "date_from", label: "Từ ngày", type: DATE }, { name: "date_to", label: "Đến ngày", type: DATE },
        { name: "content", label: "Nội dung", type: TEXT, max: 500 }, { name: "place", label: "Nơi bồi dưỡng", type: TEXT, max: 500 },
        { name: "certificate", label: "Chứng chỉ", type: TEXT, max: 500 }, NOTE,
    ],
    "edu.hr.appointment": [
        { name: "decision_no", label: "Số quyết định", type: TEXT, max: 120, required: true },
        { name: "date", label: "Ngày quyết định", type: DATE },
        { name: "date_from", label: "Từ ngày", type: DATE }, { name: "date_to", label: "Đến ngày", type: DATE },
        { name: "department_id", label: "Đơn vị", type: "department" },
        { name: "position_id", label: "Chức vụ", type: "position" },
        { name: "allowance_coefficient", label: "Hệ số phụ cấp chức vụ", type: "number" },
        { name: "date_enjoyed", label: "Ngày hưởng", type: DATE }, NOTE,
    ],
    "edu.hr.reward": [
        { name: "decision_no", label: "Số quyết định", type: TEXT, max: 120, required: true },
        { name: "date", label: "Ngày quyết định", type: DATE },
        { name: "reward_type", label: "Hình thức", type: TEXT, max: 200 },
        { name: "reason", label: "Lý do", type: AREA, max: 4000 }, NOTE,
    ],
    "edu.hr.discipline": [
        { name: "decision_no", label: "Số quyết định", type: TEXT, max: 120, required: true },
        { name: "date", label: "Ngày quyết định", type: DATE },
        { name: "discipline_type", label: "Hình thức", type: TEXT, max: 200 },
        { name: "reason", label: "Lý do", type: AREA, max: 4000 }, NOTE,
    ],
};

class EduHrScopedProfiles extends Component {
    static template = "edu_hr.ScopedProfiles";
    static props = { ...standardActionServiceProps };
    static components = { EduHrDashboard };

    setup() {
        this.orm = useService("orm");
        this.dialog = useService("dialog");
        this.action = useService("action");
        this.state = useState({
            workspaces: [], workspace: null, dashboard: null, dashboardIds: [],
            search: "", draftSearch: "", offset: 0, hasNext: false, rows: [],
            profile: null, draft: null, creating: false, departmentId: "", busy: false,
            error: "", message: "",
            options: null, processModel: "", processList: null, processForm: null,
            statusForm: null,
        });
        onWillStart(() => this.run(async () => {
            this.state.workspaces = await this.call("get_workspace");
            // Chỉ vai có quyền xem dashboard (Phụ trách, Ban Giám hiệu, Trưởng/phó) mới có khung dashboard;
            // Thư ký chỉ có danh sách hồ sơ nên không mở dashboard (máy chủ vẫn từ chối nếu gọi).
            const entries = await this.orm.call("edu.hr.dashboard", "get_entries", []);
            this.state.dashboardIds = entries.map((entry) => entry.grant_id);
            await this.selectWorkspace(this.state.workspaces[0]);
        }));
    }

    get hasDashboard() {
        return this.state.dashboardIds.includes(this.state.workspace.id);
    }

    get formFields() {
        return PROFILE_FIELDS.filter(field => this.state.creating ||
            this.state.profile?.editable_fields.includes(field.name));
    }

    /** Phụ trách nhân sự: danh sách hồ sơ toàn trường mở ở màn quản trị sẵn có (cùng mục menu "Tất cả nhân sự"). */
    openProfiles() {
        return this.action.doAction("edu_hr.action_employee_profiles");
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
        if (workspace.scope === "manager") {
            // Nhóm Phụ trách chỉ có dashboard toàn trường; danh sách hồ sơ do màn hình quản trị của Odoo đảm nhiệm.
            return;
        }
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
        this.state.processModel = "";
        this.state.processList = null;
        this.state.processForm = null;
        this.state.statusForm = {
            date: new Date().toISOString().slice(0, 10), reason: "",
            target: profile.work_status === "active" ? "on_leave" : "active",
        };
    }

    get workspaceId() {
        return this.state.workspace.id;
    }

    get processFields() {
        return PROCESS_FIELDS[this.state.processModel] || [];
    }

    get statusTargetLabel() {
        return this.state.statusForm?.target === "on_leave" ? "Chuyển sang Tạm nghỉ" : "Chuyển sang Đang công tác";
    }

    get canChangeStatus() {
        const profile = this.state.profile;
        return Boolean(profile?.capabilities?.set_leave && ["active", "on_leave"].includes(profile.work_status));
    }

    async saveStatus() {
        await this.run(async () => {
            const { profile, statusForm } = this.state;
            const result = await this.call("set_work_status", [
                profile.id, statusForm.target, statusForm.date, statusForm.reason, this.workspaceId,
            ]);
            this.setProfile(result);
            this.state.message = "Đã cập nhật trạng thái công tác.";
        });
    }

    async openProcess(model) {
        await this.run(async () => {
            if (!this.state.options) {
                this.state.options = await this.call("get_process_options", [this.workspaceId]);
            }
            await this.loadProcess(model);
        });
    }

    async loadProcess(model) {
        const result = await this.call("list_processes", [this.state.profile.id, model, this.workspaceId]);
        this.state.processModel = model;
        this.state.processList = result;
        this.state.processForm = null;
    }

    newProcess() {
        const draft = {};
        for (const field of this.processFields) {
            draft[field.name] = field.type === CHECK ? false : "";
        }
        this.state.processForm = { id: null, draft };
    }

    editProcess(row) {
        const draft = {};
        for (const field of this.processFields) {
            const value = row.values[field.name];
            draft[field.name] = field.type === CHECK ? Boolean(value) : (value || "");
        }
        this.state.processForm = { id: row.id, draft };
    }

    cancelProcess() {
        this.state.processForm = null;
    }

    processValues() {
        const values = {};
        for (const field of this.processFields) {
            let value = this.state.processForm.draft[field.name];
            if (field.type === "department" || field.type === "position") {
                value = value === "" ? false : Number(value);
            } else if (field.type === "number") {
                value = value === "" ? 0 : Number(value);
            }
            values[field.name] = value;
        }
        return values;
    }

    async saveProcess() {
        await this.run(async () => {
            const { processModel, processForm, profile } = this.state;
            const values = this.processValues();
            if (processForm.id) {
                await this.call("update_process", [processModel, processForm.id, values, this.workspaceId]);
            } else {
                await this.call("create_process", [profile.id, processModel, values, this.workspaceId]);
            }
            await this.loadProcess(processModel);
            this.state.message = "Đã lưu.";
        });
    }

    deleteProcess(row) {
        this.dialog.add(ConfirmationDialog, {
            title: "Xóa bản ghi",
            body: "Chỉ xóa được bản ghi do chính bạn nhập. Thao tác được ghi nhật ký.",
            confirmLabel: "Xóa",
            cancelLabel: "Hủy",
            confirm: () => this.run(async () => {
                await this.call("delete_process", [this.state.processModel, row.id, this.workspaceId]);
                await this.loadProcess(this.state.processModel);
                this.state.message = "Đã xóa bản ghi.";
            }),
        });
    }

    async uploadFile(row, event) {
        const input = event.target;
        const file = input.files[0];
        input.value = "";
        if (!file) {
            return;
        }
        await this.run(async () => {
            if (file.size > 10 * 1024 * 1024) {
                throw { data: { message: "Tệp lớn hơn 10 MB." } };
            }
            // Máy chủ tự gắn tệp vào bản ghi: chỉ gửi loại bản ghi và mã bản ghi, kèm CSRF.
            const body = new FormData();
            body.append("csrf_token", odoo.csrf_token);
            body.append("model", this.state.processModel);
            body.append("record_id", String(row.id));
            body.append("grant_id", String(this.workspaceId));
            body.append("ufile", file, file.name);
            const response = await fetch("/edu_hr/attachment/upload", { method: "POST", body });
            if (!response.ok) {
                let message = "Không tải lên được tệp.";
                try {
                    message = (await response.json()).error || message;
                } catch {
                    // giữ thông báo chung
                }
                throw { data: { message } };
            }
            await this.loadProcess(this.state.processModel);
            this.state.message = "Đã tải lên tệp.";
        });
    }

    rowSummary(row) {
        const parts = [];
        for (const field of this.processFields) {
            if (field.type === CHECK || field.name === "note") {
                continue;
            }
            const display = row.display[field.name];
            const value = display || row.values[field.name];
            if (value) {
                parts.push(`${field.label}: ${value}`);
            }
        }
        return parts.join(" · ");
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
