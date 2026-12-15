import { Component, onWillStart, onWillUnmount, useState } from "@odoo/owl";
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
const SOURCE_LABELS = { matrix: "Ma trận", transfer: "Điều chuyển", grant: "Cấp tay" };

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
        });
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
            this.state.error = error?.data?.message || "Không tải được ma trận vai trò.";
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
