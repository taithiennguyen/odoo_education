import { Component, onWillStart, onWillUnmount, useEffect, useRef, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";

const MODEL = "edu.hr.role.matrix";
const STATE_LABELS = {
    pending: "Chờ hiệu lực",
    waiting: "Chờ tài khoản",
    suspended: "Tạm treo",
    effective: "Đang hiệu lực",
    ended: "Đã kết thúc",
};
const SOURCE_LABELS = { matrix: "Ma trận phân quyền", transfer: "Điều chuyển", grant: "Cấp tay" };

class EduHrRoleMatrix extends Component {
    static template = "edu_hr.RoleMatrix";
    static props = { ...standardActionServiceProps };

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            config: null,
            data: { rows: [], total: 0, page: 1, pages: 1, limit: 50, group_by_unit: false },
            filters: { query: "", unit_id: false, role: "", state: "", group_by_unit: false },
            limit: 50,
            busy: false,
            error: "",
            positions: null,
            positionsOpen: false,
            capabilities: null,
            capabilitiesOpen: false,
            edited: [],
            dialog: null,
        });
        this.dialogRef = useRef("dialog");
        useEffect(
            () => {
                const root = this.dialogRef.el;
                if (root) {
                    root.querySelector("select, input:not([disabled])")?.focus();
                }
            },
            () => [this.state.dialog?.mode, this.state.dialog?.data?.employee?.id],
        );
        this.timer = null;
        this.requestId = 0;
        onWillStart(async () => {
            if (await this.call("get_config", [], "config")) {
                await this.load(1);
            }
        });
        onWillUnmount(() => clearTimeout(this.timer));
    }

    // ---------- gọi máy chủ ----------
    async call(method, args, key) {
        try {
            const result = await this.orm.call(MODEL, method, args);
            if (key) {
                this.state[key] = result;
            }
            this.state.error = "";
            return result || true;
        } catch (error) {
            this.state.error = error?.data?.message || "Không tải được ma trận phân quyền.";
            return false;
        }
    }

    async load(page = this.state.data.page) {
        const ticket = ++this.requestId;
        this.state.busy = true;
        try {
            const filters = { ...this.state.filters, unit_id: this.state.filters.unit_id || null };
            const data = await this.orm.call(MODEL, "search_rows", [filters, page, this.state.limit]);
            if (ticket === this.requestId) {
                this.state.data = data;
                this.state.error = "";
            }
        } catch (error) {
            if (ticket === this.requestId) {
                this.state.error = error?.data?.message || "Không tải được danh sách nhân sự.";
            }
        } finally {
            if (ticket === this.requestId) {
                this.state.busy = false;
            }
        }
    }

    // ---------- bộ lọc ----------
    onQueryInput(ev) {
        this.state.filters.query = ev.target.value;
        clearTimeout(this.timer);
        this.timer = setTimeout(() => this.load(1), 300);
    }

    onFilterChange() {
        clearTimeout(this.timer);
        return this.load(1);
    }

    onUnitChange(ev) {
        this.state.filters.unit_id = ev.target.value ? parseInt(ev.target.value, 10) : false;
        return this.onFilterChange();
    }

    onLimitChange(ev) {
        this.state.limit = parseInt(ev.target.value, 10);
        return this.load(1);
    }

    resetFilters() {
        Object.assign(this.state.filters, { query: "", unit_id: false, role: "", state: "", group_by_unit: false });
        return this.load(1);
    }

    get hasFilters() {
        const f = this.state.filters;
        return Boolean(f.query || f.unit_id || f.role || f.state || f.group_by_unit);
    }

    // ---------- trang ----------
    get canPrev() {
        return this.state.data.page > 1 && !this.state.busy;
    }

    get canNext() {
        return this.state.data.page < this.state.data.pages && !this.state.busy;
    }

    prevPage() {
        return this.canPrev && this.load(this.state.data.page - 1);
    }

    nextPage() {
        return this.canNext && this.load(this.state.data.page + 1);
    }

    // ---------- hiển thị ----------
    get managerColumns() {
        return this.state.config.columns.filter((col) => col.kind === "role");
    }

    get flagColumns() {
        return this.state.config.columns.filter((col) => col.kind === "flag");
    }

    chipsFor(row, column) {
        return row.chips.filter((chip) => chip.column === column);
    }

    flagValue(row, column) {
        return column === "lecturer" ? row.is_lecturer : row.is_staff;
    }

    stateLabel(key) {
        return STATE_LABELS[key] || key;
    }

    sourceLabel(key) {
        return SOURCE_LABELS[key] || key;
    }

    chipTooltip(chip) {
        const parts = [chip.title];
        if (chip.unit) {
            parts.push(chip.unit);
        }
        parts.push(this.stateLabel(chip.state));
        parts.push(`từ ${chip.date_from}` + (chip.date_to ? ` đến ${chip.date_to}` : ""));
        if (chip.decision_no) {
            parts.push(`QĐ ${chip.decision_no}`);
        }
        parts.push(this.sourceLabel(chip.source));
        if (chip.warning) {
            parts.push(chip.warning);
        }
        return parts.join(" · ");
    }

    /** Hàng kèm tiêu đề nhóm đơn vị (chỉ khi bật "Nhóm theo đơn vị"). */
    get displayRows() {
        const rows = this.state.data.rows;
        if (!this.state.data.group_by_unit) {
            return rows.map((row) => ({ row }));
        }
        const out = [];
        let previous = null;
        for (const row of rows) {
            const key = row.unit_id || 0;
            if (key !== previous) {
                const count = rows.filter((item) => (item.unit_id || 0) === key).length;
                out.push({ group: row.unit || "Chưa có đơn vị", count, key });
                previous = key;
            }
            out.push({ row });
        }
        return out;
    }

    get totalColumns() {
        return 5 + this.state.config.columns.length;
    }

    // ---------- 22 chức danh ----------
    async togglePositions() {
        if (!this.state.positionsOpen && !this.state.positions) {
            const ok = await this.call("get_positions", [], "positions");
            if (!ok) {
                return;
            }
        }
        this.state.positionsOpen = !this.state.positionsOpen;
    }

    // ---------- bảng quyền theo vai ----------
    /** Các phân nhóm của bảng quyền, mỗi phân nhóm kèm các dòng của nó (thứ tự do máy chủ quyết định). */
    get capabilityGroups() {
        const table = this.state.capabilities;
        if (!table) {
            return [];
        }
        const sections = Object.fromEntries(table.sections.map((section) => [section.key, section.label]));
        return table.subgroups.map((group) => ({
            key: group.key,
            label: group.label,
            sectionLabel: sections[group.section],
            rows: table.rows.filter((row) => row.subgroup === group.key),
        }));
    }

    async toggleCapabilities() {
        if (!this.state.capabilitiesOpen && !this.state.capabilities) {
            const ok = await this.call("get_capabilities", [], "capabilities");
            if (!ok) {
                return;
            }
        }
        this.state.capabilitiesOpen = !this.state.capabilitiesOpen;
    }

    // ---------- sửa tại chỗ ----------
    isEdited(row) {
        return this.state.edited.includes(row.id);
    }

    replaceRow(row) {
        const rows = this.state.data.rows;
        const index = rows.findIndex((item) => item.id === row.id);
        if (index < 0) {
            return;
        }
        rows[index] = row;
        if (!this.state.edited.includes(row.id)) {
            this.state.edited.push(row.id);
        }
    }

    async finishEditing() {
        this.state.edited = [];
        await this.load(this.state.data.page);
    }

    activeChips(row, column) {
        return this.chipsFor(row, column).filter((chip) => chip.kind === "assignment" && chip.state !== "ended");
    }

    async toggleFlag(row, column) {
        if (this.state.busy) {
            return;
        }
        const value = !this.flagValue(row, column);
        this.state.busy = true;
        try {
            const result = await this.orm.call(MODEL, "set_flag", [row.id, column, value]);
            this.replaceRow(result.row);
            this.state.error = "";
        } catch (error) {
            this.state.error = error?.data?.message || "Không đổi được cờ.";
        } finally {
            this.state.busy = false;
        }
    }

    emptyForm(data) {
        return {
            unit_id: data.unit_id || "",
            decision_no: "",
            date_from: data.date_from,
            date_to: "",
            end_decision_no: "",
            replace: false,
            replace_end_decision_no: "",
        };
    }

    async openAssign(row, column) {
        if (this.state.busy) {
            return;
        }
        try {
            const data = await this.orm.call(MODEL, "prepare_assign", [row.id, column, null]);
            this.state.dialog = { mode: "assign", data, form: this.emptyForm(data), error: "", busy: false };
            this.state.error = "";
        } catch (error) {
            this.state.error = error?.data?.message || "Không mở được form cấp vai.";
        }
    }

    async onDialogUnit(ev) {
        const dialog = this.state.dialog;
        dialog.form.unit_id = ev.target.value ? parseInt(ev.target.value, 10) : "";
        dialog.form.replace = false;
        await this.refreshAssign("Đơn vị không hợp lệ.");
    }

    async onDialogDate(ev) {
        // Ngày hiệu lực đổi thì danh sách vai sẽ bị thu hồi có thể đổi theo: hỏi lại máy chủ.
        const dialog = this.state.dialog;
        dialog.form.date_from = ev.target.value;
        if (dialog.form.date_from) {
            await this.refreshAssign("Ngày hiệu lực không hợp lệ.");
        }
    }

    async refreshAssign(fallback) {
        const dialog = this.state.dialog;
        try {
            const data = await this.orm.call(MODEL, "prepare_assign", [
                dialog.data.employee.id, dialog.data.column, dialog.form.unit_id || null,
                dialog.form.date_from || null,
            ]);
            delete data.date_from;      // ngày đang nhập là của người dùng, không ghi đè
            Object.assign(dialog.data, data);
            dialog.error = "";
        } catch (error) {
            dialog.error = error?.data?.message || fallback;
        }
    }

    get assignInvalid() {
        const dialog = this.state.dialog;
        if (!dialog || dialog.mode !== "assign") {
            return false;
        }
        const form = dialog.form;
        if (dialog.data.needs_unit && !form.unit_id) {
            return true;
        }
        if (!form.decision_no.trim() || !form.date_from) {
            return true;
        }
        if (Boolean(form.date_to) !== Boolean(form.end_decision_no.trim())) {
            return true;
        }
        return dialog.data.holders.length > 0 && !form.replace;
    }

    get endInvalid() {
        const dialog = this.state.dialog;
        return !dialog || dialog.mode !== "end" || !dialog.form.date_to || !dialog.form.end_decision_no.trim();
    }

    async submitAssign() {
        const dialog = this.state.dialog;
        if (this.assignInvalid || dialog.busy) {
            return;
        }
        const form = dialog.form;
        const values = {
            employee_id: dialog.data.employee.id,
            column: dialog.data.column,
            decision_no: form.decision_no,
            date_from: form.date_from,
            date_to: form.date_to || null,
            end_decision_no: form.end_decision_no || null,
            replace: Boolean(form.replace),
            replace_end_decision_no: form.replace_end_decision_no || null,
        };
        if (dialog.data.needs_unit) {
            values.unit_id = form.unit_id;
        }
        dialog.busy = true;
        try {
            const result = await this.orm.call(MODEL, "confirm_assign", [values]);
            if (result.status === "conflict") {
                dialog.data.holders = result.holders;
                dialog.error = "Đã có người giữ chức vụ này. Tick xác nhận thay thế rồi lưu lại.";
                form.replace = false;
                return;
            }
            this.replaceRow(result.row);
            for (const other of result.other_rows || []) {
                this.replaceRow(other);
            }
            this.state.dialog = null;
            const revoked = (result.revoked || []).map((item) => `${item.text} (${item.source_label})`);
            const notes = [];
            if (revoked.length) {
                notes.push(`Đã kết thúc: ${revoked.join("; ")}.`);
            }
            if (result.warning) {
                notes.push(result.warning);
            }
            this.state.error = notes.join(" ");
        } catch (error) {
            dialog.error = error?.data?.message || "Không ghi được vai trò.";
        } finally {
            dialog.busy = false;
        }
    }

    async openEnd(row, chip) {
        if (this.state.busy) {
            return;
        }
        try {
            const data = await this.orm.call(MODEL, "prepare_end", [chip.id]);
            this.state.dialog = {
                mode: "end", data, error: "", busy: false,
                form: { date_to: data.date_to, end_decision_no: "" },
            };
            this.state.error = "";
        } catch (error) {
            this.state.error = error?.data?.message || "Không mở được form kết thúc vai.";
        }
    }

    async submitEnd() {
        const dialog = this.state.dialog;
        if (this.endInvalid || dialog.busy) {
            return;
        }
        dialog.busy = true;
        try {
            const result = await this.orm.call(MODEL, "confirm_end", [
                dialog.data.assignment.id, dialog.form.date_to, dialog.form.end_decision_no,
            ]);
            this.replaceRow(result.row);
            this.state.dialog = null;
            this.state.error = "";
        } catch (error) {
            dialog.error = error?.data?.message || "Không kết thúc được vai trò.";
        } finally {
            dialog.busy = false;
        }
    }

    get cancelInvalid() {
        const dialog = this.state.dialog;
        return !dialog || dialog.mode !== "cancel" || !dialog.form.reason.trim();
    }

    async openHistory(row) {
        if (this.state.busy) {
            return;
        }
        try {
            const data = await this.orm.call(MODEL, "get_history", [row.id]);
            this.state.dialog = { mode: "history", data, error: "", busy: false, form: {} };
            this.state.error = "";
        } catch (error) {
            this.state.error = error?.data?.message || "Không mở được lịch sử vai trò.";
        }
    }

    historyOutcome(item) {
        switch (item.outcome) {
            case "cancelled":
                return "Đã hủy (nhập nhầm, lưu trữ)";
            case "revoked":
                return "Bị thu hồi khi cấp vai quản lý mới cùng đơn vị";
            case "ended":
                return item.state === "ended" ? `Đã kết thúc (đến ${item.date_to})` : `Kết thúc đến hết ngày ${item.date_to}`;
            default:
                return this.stateLabel(item.state);
        }
    }

    async openCancel(row, chip) {
        if (this.state.busy) {
            return;
        }
        try {
            const data = await this.orm.call(MODEL, "prepare_cancel", [chip.id]);
            this.state.dialog = { mode: "cancel", data, error: "", busy: false, form: { reason: "" } };
            this.state.error = "";
        } catch (error) {
            this.state.error = error?.data?.message || "Không mở được form hủy vai.";
        }
    }

    async submitCancel() {
        const dialog = this.state.dialog;
        if (this.cancelInvalid || dialog.busy) {
            return;
        }
        dialog.busy = true;
        try {
            const result = await this.orm.call(MODEL, "confirm_cancel", [dialog.data.assignment.id, dialog.form.reason]);
            this.replaceRow(result.row);
            this.state.dialog = null;
            this.state.error = "";
        } catch (error) {
            dialog.error = error?.data?.message || "Không hủy được vai trò.";
        } finally {
            dialog.busy = false;
        }
    }

    closeDialog() {
        this.state.dialog = null;
    }

    onDialogKey(ev) {
        if (ev.key === "Escape") {
            this.closeDialog();
        }
    }

    openRoleAssignments() {
        return this.action.doAction("edu_hr.action_role_assignment");
    }

    openProfile(row) {
        return this.action.doAction({
            type: "ir.actions.act_window", res_model: "hr.employee", res_id: row.id,
            views: [[false, "form"]], target: "current",
        });
    }
}

registry.category("actions").add("edu_hr_role_matrix", EduHrRoleMatrix);
