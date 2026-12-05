/** Dashboard nhân sự (OWL). Chỉ xem trên màn hình: không có nút xuất file. Biểu đồ là thanh CSS thuần. */
import { Component, onWillStart, useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

const MODEL = "edu.hr.dashboard";
const PERIODS = [
    { key: "last30", label: "30 ngày gần nhất" },
    { key: "month", label: "Theo tháng" },
    { key: "quarter", label: "Theo quý" },
    { key: "year", label: "Theo năm" },
    { key: "custom", label: "Tùy chọn" },
];
const KINDS = [
    ["new_profile", "Hồ sơ mới tạo (ngày nhập hồ sơ)"], ["transfer_unit", "Chuyển đơn vị"],
    ["promotion", "Lên chức vụ"], ["resigned", "Nghỉ việc"], ["retired", "Nghỉ hưu"],
    ["on_leave", "Tạm nghỉ"], ["returned", "Trở lại công tác"],
];
const TYPES = [["lecturer", "Giảng viên"], ["staff", "Chuyên viên"], ["both", "Cả hai"], ["none", "Chưa có loại"]];
const STATUSES = [
    ["active", "Đang công tác"], ["on_leave", "Tạm nghỉ"], ["resigned", "Đã nghỉ việc"], ["retired", "Đã nghỉ hưu"],
];

function iso(date) {
    const pad = (n) => String(n).padStart(2, "0");
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export class EduHrDashboard extends Component {
    static template = "edu_hr.Dashboard";
    static props = { grantId: { type: Number, optional: true } };
    static defaultProps = { grantId: 0 };

    setup() {
        this.orm = useService("orm");
        this.periods = PERIODS;
        this.kinds = KINDS;
        const now = new Date();
        const from = new Date(now);
        from.setDate(from.getDate() - 29);
        this.state = useState({
            loading: true, busy: false, error: "", data: null,
            periodKind: "last30", month: iso(now).slice(0, 7), quarterYear: String(now.getFullYear()),
            quarter: String(Math.floor(now.getMonth() / 3) + 1), year: String(now.getFullYear()),
            from: iso(from), to: iso(now),
            movements: null, movementKind: "", movementOffset: 0,
            rewards: null, discipline: null, unit: "", search: "", disciplineSearch: "",
        });
        onWillStart(() => this.load());
    }

    get gid() {
        return this.props.grantId || false;
    }

    get period() {
        const s = this.state;
        switch (s.periodKind) {
            case "month":
                return { kind: "month", value: s.month };
            case "quarter":
                return { kind: "quarter", value: `${s.quarterYear}-Q${s.quarter}` };
            case "year":
                return { kind: "year", value: String(s.year) };
            case "custom":
                return { kind: "custom", from: s.from, to: s.to };
            default:
                return { kind: "last30" };
        }
    }

    get typeRows() {
        return TYPES.map(([key, label]) => ({ key, label, count: this.state.data.by_type[key] || 0 }));
    }

    get statusRows() {
        return STATUSES.map(([key, label]) => ({ key, label, count: this.state.data.by_status[key] || 0 }));
    }

    get maxUnit() {
        return Math.max(1, ...this.state.data.units.filter((row) => row.depth === 0).map((row) => row.total));
    }

    pct(count, total) {
        return total ? Math.round((100 * count) / total) : 0;
    }

    call(method, args) {
        return this.orm.call(MODEL, method, args);
    }

    async run(action) {
        if (this.state.busy) {
            return;
        }
        this.state.busy = true;
        this.state.error = "";
        try {
            await action();
        } catch (error) {
            this.state.error = error?.data?.message || "Không tải được dữ liệu dashboard.";
        } finally {
            this.state.busy = false;
            this.state.loading = false;
        }
    }

    load() {
        return this.run(async () => {
            const data = await this.call("get_dashboard", [this.period, this.gid]);
            this.state.data = data;
            this.state.movements = {
                rows: data.movements.rows, total: data.movements.total, has_next: data.movements.has_next,
            };
            this.state.movementKind = "";
            this.state.movementOffset = 0;
            this.state.unit = "";
            this.state.search = "";
            this.state.disciplineSearch = "";
            this.state.rewards = await this.call("list_decisions", ["reward", this.period, false, "", 0, this.gid]);
            this.state.discipline = data.scope.show_discipline
                ? await this.call("list_decisions", ["discipline", this.period, false, "", 0, this.gid])
                : null;
        });
    }

    applyPeriod() {
        return this.load();
    }

    loadMovements(offset) {
        return this.run(async () => {
            this.state.movements = await this.call("list_movements", [
                this.period, offset, this.state.movementKind || false, this.gid,
            ]);
            this.state.movementOffset = offset;
        });
    }

    changeMovementKind() {
        return this.loadMovements(0);
    }

    loadRewards(offset) {
        return this.run(async () => {
            this.state.rewards = await this.call("list_decisions", [
                "reward", this.period, this.state.unit ? Number(this.state.unit) : false,
                this.state.search.trim(), offset, this.gid,
            ]);
            this.state.rewards.offset = offset;
        });
    }

    loadDiscipline(offset) {
        return this.run(async () => {
            this.state.discipline = await this.call("list_decisions", [
                "discipline", this.period, this.state.unit ? Number(this.state.unit) : false,
                this.state.disciplineSearch.trim(), offset, this.gid,
            ]);
            this.state.discipline.offset = offset;
        });
    }
}
