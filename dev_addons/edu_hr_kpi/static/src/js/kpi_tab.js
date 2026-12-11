/** Tab "KPIs" trên Trang cá nhân: tự đánh giá và gửi, đơn vị đánh giá theo phạm vi, báo cáo KPI. */
import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const SERVICE = "edu.hr.kpi.service";
const REPORT = "edu.hr.kpi.report";
const UNIT_FILTERS = [
    { key: "submitted", label: "Chờ đánh giá" },
    { key: "returned", label: "Đã trả lại" },
    { key: "in_progress", label: "Đang thực hiện" },
    { key: "evaluated", label: "Đã đánh giá" },
    { key: "locked", label: "Đã khóa" },
    { key: "", label: "Tất cả" },
];

export class EduHrKpiTab extends Component {
    static template = "edu_hr_kpi.KpiTab";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.state = useState({
            loading: true,
            busy: false,
            error: "",
            notice: "",
            overview: null,
            view: "mine", // mine | unit | report
            mode: "list", // list | detail
            unit: { filter: "submitted", rows: [], total: 0, page: 1, pageSize: 50 },
            report: null,
            dashboard: null,
            detail: null,
            values: {},
            comment: "",
            returning: false,
            returnReason: "",
        });
        this.unitFilters = UNIT_FILTERS;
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

    async loadOverview(periodId) {
        const overview = await this.call("get_overview", [periodId || false]);
        if (overview) {
            this.state.overview = overview;
        }
        return overview;
    }

    get periodId() {
        return this.state.overview?.period?.id || false;
    }

    async changePeriod(ev) {
        const periodId = parseInt(ev.target.value, 10);
        this.state.mode = "list";
        this.state.notice = "";
        if (await this.loadOverview(periodId)) {
            await this.refreshView();
        }
    }

    async refreshView() {
        if (this.state.view === "unit") {
            await this.loadUnit(1);
        } else if (this.state.view === "report") {
            await this.loadReport();
        } else if (this.state.view === "overview") {
            await this.loadDashboard();
        }
    }

    async setView(view) {
        this.state.view = view;
        this.state.mode = "list";
        this.state.notice = "";
        this.state.error = "";
        await this.refreshView();
    }

    // ---------------------------------------------------------------- danh sách đơn vị đánh giá
    async loadUnit(page) {
        const unit = this.state.unit;
        const result = await this.call("list_unit_sheets", [this.periodId, unit.filter || false, page]);
        if (result) {
            unit.rows = result.rows;
            unit.total = result.total;
            unit.page = result.page;
            unit.pageSize = result.page_size;
        }
    }

    async changeUnitFilter(key) {
        this.state.unit.filter = key;
        await this.loadUnit(1);
    }

    // ---------------------------------------------------------------- báo cáo
    async loadReport() {
        const report = await this.call("get_report", [this.periodId], REPORT);
        if (report) {
            this.state.report = report;
        }
    }

    async loadDashboard() {
        const dashboard = await this.call("get_dashboard", [this.periodId], REPORT);
        if (dashboard) {
            this.state.dashboard = dashboard;
        }
    }

    // ---------------------------------------------------------------- phiếu
    setDetail(detail) {
        this.state.detail = detail;
        const values = {};
        for (const line of detail.lines) {
            if (line.can_edit) {
                values[line.id] = this.valueText(line.self_value);
            } else if (line.can_confirm) {
                values[line.id] = this.valueText(line.unit_value ?? line.self_value);
            }
        }
        this.state.values = values;
        this.state.comment = detail.comment || "";
        this.state.returning = false;
        this.state.returnReason = "";
        this.state.mode = "detail";
    }

    async openSheet(sheetId) {
        const detail = await this.call("get_sheet", [sheetId]);
        if (detail) {
            this.state.notice = "";
            this.setDetail(detail);
        }
    }

    async backToList() {
        this.state.mode = "list";
        this.state.detail = null;
        await this.loadOverview(this.periodId);
        await this.refreshView();
    }

    setValue(lineId, value) {
        this.state.values[lineId] = value;
    }

    isPass(lineId) {
        return String(this.state.values[lineId]) === "1";
    }

    valueText(value) {
        return value === null || value === undefined ? "" : String(value);
    }

    /** Gom các ô nhập thành [{line_id, value}] theo cờ `can_edit` hoặc `can_confirm`; null nếu có ô không hợp lệ. */
    payload(flag) {
        const lines = [];
        for (const line of this.state.detail.lines.filter((item) => item[flag])) {
            const text = String(this.state.values[line.id] ?? "").trim().replace(",", ".");
            const value = text === "" ? NaN : Number(text);
            if (!Number.isFinite(value) || value < 0) {
                this.state.error = `Kết quả của tiêu chí "${line.name}" phải là một số không âm.`;
                return null;
            }
            lines.push({ line_id: line.id, value });
        }
        return lines;
    }

    async saveSelf(notice = "Đã lưu nháp kết quả tự đánh giá.") {
        const lines = this.payload("can_edit");
        if (!lines) {
            return false;
        }
        const detail = await this.call("save_self", [this.state.detail.id, lines]);
        if (detail) {
            this.setDetail(detail);
            this.state.notice = notice;
        }
        return !!detail;
    }

    async submitSheet() {
        if (!(await this.saveSelf(""))) {
            return;
        }
        const detail = await this.call("submit_sheet", [this.state.detail.id]);
        if (detail) {
            this.setDetail(detail);
            this.state.notice = "Đã gửi phiếu KPI để đơn vị đánh giá.";
        }
    }

    async evaluateSheet() {
        const lines = this.payload("can_confirm");
        if (!lines) {
            return;
        }
        const detail = await this.call("evaluate_sheet", [this.state.detail.id, lines, this.state.comment]);
        if (detail) {
            this.setDetail(detail);
            this.state.notice = "Đã xác nhận đánh giá phiếu KPI.";
        }
    }

    startReturn() {
        this.state.returning = true;
        this.state.returnReason = "";
    }

    async confirmReturn() {
        const reason = this.state.returnReason.trim();
        if (reason.length < 5) {
            this.state.error = "Lý do trả lại cần ít nhất 5 ký tự.";
            return;
        }
        const detail = await this.call("return_sheet", [this.state.detail.id, reason]);
        if (detail) {
            this.setDetail(detail);
            this.state.notice = "Đã trả lại phiếu cho nhân sự.";
        }
    }

    // ---------------------------------------------------------------- hiển thị
    get views() {
        const overview = this.state.overview;
        return [
            { key: "mine", label: "Phiếu của tôi" },
            ...(overview?.can_evaluate ? [{ key: "unit", label: "Đơn vị đánh giá" }] : []),
            ...(overview?.can_report ? [{ key: "overview", label: "Tổng quan" }, { key: "report", label: "Báo cáo" }] : []),
        ];
    }

    get unitPages() {
        const unit = this.state.unit;
        return { prev: unit.page > 1, next: unit.page * unit.pageSize < unit.total };
    }

    fmt(value) {
        return (Number(value) || 0).toLocaleString("vi-VN", { maximumFractionDigits: 2 });
    }

    rate(value) {
        return value === null || value === undefined ? "—" : `${this.fmt(value)}%`;
    }

    score(value) {
        return value === null || value === undefined ? "—" : this.fmt(value);
    }
}

registry.category("edu_hr.personal_tabs").add("kpi", { Component: EduHrKpiTab });
