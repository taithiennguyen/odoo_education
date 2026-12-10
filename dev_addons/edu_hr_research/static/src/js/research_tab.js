/** Tab "Nghiên cứu khoa học" trên Trang cá nhân: kê khai, gửi duyệt, duyệt/trả lại, điều chỉnh giờ. */
import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const SERVICE = "edu.hr.research.service";
const REPORT = "edu.hr.research.report";
const RESULT_BADGE = { done: "ok", not_done: "stop", no_quota: "gone" };
const RESULT_LABEL = { done: "Hoàn thành", not_done: "Không hoàn thành", no_quota: "Chưa nhập định mức" };
const VIEWS = [
    { key: "mine", label: "Của tôi" },
    { key: "pending", label: "Chờ tôi duyệt", approver: true },
    { key: "unit", label: "Trong đơn vị", approver: true },
];

function blankForm(overview) {
    return {
        id: false,
        year_id: overview.year_id,
        activity_id: "",
        name: "",
        quantity: 1,
        total_people: 1,
        hcmute_affiliated: true,
        publication_info: "",
        declarant: overview.me ? { id: overview.me.id, name: overview.me.name } : null,
        participants: overview.me ? [{ employee_id: overview.me.id, name: overview.me.name, role: "main" }] : [],
    };
}

export class EduHrResearchTab extends Component {
    static template = "edu_hr_research.ResearchTab";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.state = useState({
            loading: true,
            busy: false,
            error: "",
            notice: "",
            overview: null,
            view: "mine",
            rows: [],
            hasNext: false,
            offset: 0,
            mode: "list", // list | detail | form | report
            report: null,
            detail: null,
            form: null,
            options: [],
            returning: false,
            returnReason: "",
            adjust: {},
            search: { term: "", results: [], target: "participant" },
        });
        this.views = VIEWS;
        onWillStart(() => this.start());
    }

    // ---------------------------------------------------------------- gọi máy chủ
    async call(method, args = [], model = SERVICE) {
        this.state.busy = true;
        this.state.error = "";
        try {
            return await this.orm.call(model, method, args);
        } catch (error) {
            this.state.error = error?.data?.message || error?.message || "Lỗi không xác định";
            return null;
        } finally {
            this.state.busy = false;
        }
    }

    async start() {
        await this.loadOverview(false);
        this.state.loading = false;
    }

    async loadOverview(yearId) {
        const overview = await this.call("get_overview", [yearId || false]);
        if (overview) {
            this.state.overview = overview;
            await this.loadRows(0);
        }
    }

    async loadRows(offset) {
        const overview = this.state.overview;
        if (!overview?.year_id) {
            this.state.rows = [];
            this.state.hasNext = false;
            return;
        }
        const page = await this.call("list_records", [overview.year_id, this.state.view, offset]);
        if (page) {
            this.state.offset = offset;
            this.state.rows = page.rows;
            this.state.hasNext = page.has_next;
        }
    }

    get availableViews() {
        return this.views.filter((view) => !view.approver || this.state.overview?.is_approver);
    }

    async changeYear(ev) {
        const yearId = parseInt(ev.target.value, 10);
        if (this.state.mode === "report") {
            await this.loadReport(yearId);
            return;
        }
        this.state.mode = "list";
        await this.loadOverview(yearId);
    }

    // ---------------------------------------------------------------- thống kê (Admin, người giữ quyền đơn vị)
    async loadReport(yearId) {
        const report = await this.call("get_report", [yearId || false], REPORT);
        if (report) {
            this.state.report = report;
            this.state.mode = "report";
            this.state.notice = "";
        }
    }

    openReport() {
        return this.loadReport(this.state.overview.year_id);
    }

    async closeReport() {
        this.state.mode = "list";
        this.state.report = null;
        await this.loadOverview(this.state.overview.year_id);
    }

    resultLabel(result) {
        return RESULT_LABEL[result] || "";
    }

    resultBadge(result) {
        return RESULT_BADGE[result] || "gone";
    }

    rate(value) {
        return value === null || value === undefined ? "—" : `${this.fmt(value)}%`;
    }

    async changeView(key) {
        this.state.view = key;
        this.state.mode = "list";
        await this.loadRows(0);
    }

    async refreshList() {
        await this.loadOverview(this.state.overview.year_id);
    }

    // ---------------------------------------------------------------- chi tiết
    async openDetail(id) {
        const detail = await this.call("get_record", [id]);
        if (detail) {
            this.state.detail = detail;
            this.state.mode = "detail";
            this.state.returning = false;
            this.state.returnReason = "";
            this.state.notice = "";
            this.state.adjust = {};
            for (const part of detail.participants) {
                this.state.adjust[part.id] = {
                    hours: part.adjusted_hours === false ? "" : String(part.adjusted_hours),
                    reason: part.adjust_reason || "",
                };
            }
        }
    }

    async backToList() {
        this.state.mode = "list";
        this.state.detail = null;
        this.state.notice = "";
        await this.refreshList();
    }

    async act(method, args, notice) {
        const detail = await this.call(method, args);
        if (detail) {
            this.state.notice = notice;
            if (detail === true) {
                await this.backToList();
                this.state.notice = notice;
                return;
            }
            await this.openDetail(detail.id);
            this.state.notice = notice;
        }
    }

    submitRecord() {
        return this.act("submit_record", [this.state.detail.id], "Đã gửi duyệt.");
    }

    approveRecord() {
        return this.act("approve_record", [this.state.detail.id], "Đã duyệt bản ghi.");
    }

    async deleteRecord() {
        if (!window.confirm("Xóa bản ghi NCKH này?")) {
            return;
        }
        await this.act("delete_record", [this.state.detail.id], "Đã xóa bản ghi.");
    }

    startReturn() {
        this.state.returning = true;
    }

    confirmReturn() {
        return this.act("return_record", [this.state.detail.id, this.state.returnReason], "Đã trả lại bản ghi.");
    }

    async saveAdjustments() {
        const items = [];
        for (const part of this.state.detail.participants) {
            const item = this.state.adjust[part.id] || { hours: "", reason: "" };
            const hours = String(item.hours).trim();
            const reason = item.reason.trim();
            const before = part.adjusted_hours === false ? "" : String(part.adjusted_hours);
            if (hours === before && reason === (part.adjust_reason || "")) {
                continue;
            }
            items.push({
                participant_id: part.id,
                hours: hours === "" ? null : Number(hours.replace(",", ".")),
                reason,
            });
        }
        if (!items.length) {
            this.state.notice = "Chưa có thay đổi giờ.";
            return;
        }
        await this.act("adjust_hours", [this.state.detail.id, items], "Đã lưu điều chỉnh giờ.");
    }

    // ---------------------------------------------------------------- biểu mẫu
    async loadOptions(yearId) {
        const options = await this.call("get_options", [yearId]);
        if (options) {
            this.state.options = options;
        }
    }

    async newRecord() {
        await this.loadOptions(this.state.overview.year_id);
        this.state.form = blankForm(this.state.overview);
        this.state.search = { term: "", results: [], target: "participant" };
        this.state.mode = "form";
        this.state.notice = "";
        this.state.error = "";
    }

    async editRecord() {
        const detail = this.state.detail;
        await this.loadOptions(detail.year_id);
        this.state.form = {
            id: detail.id,
            year_id: detail.year_id,
            activity_id: detail.activity_id,
            name: detail.name,
            quantity: detail.quantity,
            total_people: detail.total_people,
            hcmute_affiliated: detail.hcmute_affiliated,
            publication_info: detail.publication_info,
            declarant: detail.declarant,
            participants: detail.participants.map((part) => ({
                employee_id: part.employee_id,
                name: part.name,
                role: part.role,
            })),
        };
        this.state.search = { term: "", results: [], target: "participant" };
        this.state.mode = "form";
        this.state.notice = "";
    }

    get selectedActivity() {
        const id = this.state.form?.activity_id;
        for (const group of this.state.options) {
            const found = group.activities.find((activity) => activity.id === id);
            if (found) {
                return found;
            }
        }
        return null;
    }

    roleLabel(role, activity) {
        activity = activity || this.selectedActivity;
        if (role === "main") {
            return activity?.main_label || "Vai chính";
        }
        return activity?.member_label || "Thành viên";
    }

    formPayload() {
        const form = this.state.form;
        const payload = {
            year_id: form.year_id,
            activity_id: form.activity_id,
            name: form.name,
            quantity: Number(String(form.quantity).replace(",", ".")),
            total_people: Number(form.total_people),
            hcmute_affiliated: !!form.hcmute_affiliated,
            publication_info: form.publication_info || "",
            participants: form.participants.map((part) => ({ employee_id: part.employee_id, role: part.role })),
        };
        if (!form.id && form.declarant) {
            payload.declarant_id = form.declarant.id;
        }
        return payload;
    }

    async saveForm(thenSubmit) {
        const form = this.state.form;
        if (!form.activity_id) {
            this.state.error = "Chọn loại hoạt động.";
            return;
        }
        const detail = await this.call("save_record", [this.formPayload(), form.id || false]);
        if (!detail) {
            return;
        }
        if (thenSubmit) {
            const submitted = await this.call("submit_record", [detail.id]);
            if (!submitted) {
                // Đã lưu nháp nhưng chưa gửi được: mở bản ghi để người dùng xem lý do ở phần cảnh báo.
                await this.openDetail(detail.id);
                return;
            }
        }
        await this.openDetail(detail.id);
        this.state.notice = thenSubmit ? "Đã lưu và gửi duyệt." : "Đã lưu nháp.";
        await this.refreshListQuietly();
    }

    async refreshListQuietly() {
        const overview = await this.call("get_overview", [this.state.overview.year_id]);
        if (overview) {
            this.state.overview = overview;
        }
    }

    cancelForm() {
        this.state.error = "";
        if (this.state.form.id) {
            this.state.mode = "detail";
        } else {
            this.state.mode = "list";
        }
    }

    // ---------------------------------------------------------------- tìm nhân sự
    onSearchInput(ev, target) {
        const term = ev.target.value;
        this.state.search.term = term;
        this.state.search.target = target;
        clearTimeout(this._searchTimer);
        if (term.trim().length < 2) {
            this.state.search.results = [];
            return;
        }
        this._searchTimer = setTimeout(async () => {
            const results = await this.call("search_employees", [term, target === "declarant"]);
            if (results && this.state.search.term === term) {
                this.state.search.results = results;
            }
        }, 300);
    }

    onSearchKeydown(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
        }
    }

    pickEmployee(employee) {
        const form = this.state.form;
        if (this.state.search.target === "declarant") {
            form.declarant = { id: employee.id, name: employee.name };
            if (!form.participants.some((part) => part.employee_id === employee.id)) {
                form.participants.push({ employee_id: employee.id, name: employee.name, role: "main" });
            }
        } else if (!form.participants.some((part) => part.employee_id === employee.id)) {
            form.participants.push({ employee_id: employee.id, name: employee.name, role: "member" });
            form.total_people = Math.max(Number(form.total_people) || 1, form.participants.length);
        }
        this.state.search.term = "";
        this.state.search.results = [];
    }

    removeParticipant(index) {
        this.state.form.participants.splice(index, 1);
    }

    // ---------------------------------------------------------------- hiển thị
    fmt(value) {
        return (Number(value) || 0).toLocaleString("vi-VN", { maximumFractionDigits: 2 });
    }
}

registry.category("edu_hr.personal_tabs").add("research", { Component: EduHrResearchTab });
