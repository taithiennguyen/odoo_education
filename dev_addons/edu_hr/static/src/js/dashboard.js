/** Dashboard nhân sự (OWL). Chỉ xem trên màn hình: không có nút xuất file. Biểu đồ là thanh CSS thuần.
 * Đợt U: thẻ số liệu + kỳ tự cập nhật + 4 tab (Tổng quan | Biến động | Khen thưởng & Kỷ luật | Danh sách nhân sự).
 * Bản Trưởng/phó không có kỷ luật: giao diện suy ra từ `scope.kind` (máy chủ không còn gửi cờ riêng). */
import { Component, onMounted, onWillDestroy, onWillStart, useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { formatDate } from "./edu_hr_format";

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
// Màu nhãn biến động: xanh = thay đổi có hiệu lực, hổ phách = tạm nghỉ, xám = hồ sơ mới / thôi việc.
const KIND_BADGE = {
    new_profile: "gone", transfer_unit: "ok", promotion: "ok", resigned: "gone", retired: "gone",
    on_leave: "wait", returned: "ok",
};
const TYPES = [["lecturer", "Giảng viên"], ["staff", "Chuyên viên"], ["both", "Cả hai"], ["none", "Chưa có loại"]];
const STATUSES = [
    ["active", "Đang công tác"], ["on_leave", "Tạm nghỉ"], ["resigned", "Đã nghỉ việc"], ["retired", "Đã nghỉ hưu"],
];
// Trạng thái dòng so với tỷ lệ bậc (báo cáo A4): đỏ = vượt chỉ tiêu, xanh = đạt, hổ phách = thiếu căn cứ, xám = thực trạng.
const QUOTA_STATUS = {
    actual: { label: "Thực trạng", badge: "gone" }, ok: { label: "Đạt", badge: "ok" },
    over: { label: "VƯỢT CHỈ TIÊU", badge: "stop" }, no_headcount: { label: "Chưa có biên chế", badge: "wait" },
    ungraded: { label: "Chưa gán bậc", badge: "wait" },
};
const ENTER_MS = 1400;       // sau thời gian này gỡ lớp hoạt ảnh vào trang (đổi kỳ không phát lại)

function iso(date) {
    const pad = (n) => String(n).padStart(2, "0");
    return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export class EduHrDashboard extends Component {
    static template = "edu_hr.Dashboard";
    static props = { grantId: { type: Number, optional: true }, slots: { type: Object, optional: true } };
    static defaultProps = { grantId: 0 };

    setup() {
        this.orm = useService("orm");
        this.periods = PERIODS;
        this.kinds = KINDS;
        this.formatDate = formatDate;
        const now = new Date();
        const from = new Date(now);
        from.setDate(from.getDate() - 29);
        this.state = useState({
            loading: true, busy: false, refreshing: false, entering: true, error: "", data: null,
            tab: "overview", decisionKind: "reward",
            periodKind: "last30", month: iso(now).slice(0, 7), quarterYear: String(now.getFullYear()),
            quarter: String(Math.floor(now.getMonth() / 3) + 1), year: String(now.getFullYear()),
            from: iso(from), to: iso(now),
            movements: null, movementKind: "", movementOffset: 0,
            rewards: null, discipline: null, unit: "", search: "", disciplineUnit: "", disciplineSearch: "",
            vtvl: null, vtvlFilters: null, vtvlYear: "", vtvlUnit: "", vtvlCode: "",
        });
        onWillStart(() => this.load());
        onMounted(() => {
            this.enterTimer = setTimeout(() => (this.state.entering = false), ENTER_MS);
        });
        onWillDestroy(() => clearTimeout(this.enterTimer));
    }

    get gid() {
        return this.props.grantId || false;
    }

    get isSchool() {
        return this.state.data?.scope.kind === "school";
    }

    get tabs() {
        const tabs = [
            { key: "overview", label: "Tổng quan" },
            { key: "movements", label: "Biến động" },
            { key: "decisions", label: this.isSchool ? "Khen thưởng & Kỷ luật" : "Khen thưởng" },
            { key: "people", label: "Danh sách nhân sự" },
        ];
        if (this.state.data?.scope.manager) {
            tabs.push({ key: "vtvl", label: "VTVL và bậc" });
        }
        return tabs;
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

    /** Kỳ đang nhập đã đủ hợp lệ để gọi máy chủ chưa (tránh gọi khi đang gõ dở). */
    get periodReady() {
        const s = this.state;
        const year = (value) => /^\d{4}$/.test(String(value)) && +value >= 1900 && +value <= 2100;
        switch (s.periodKind) {
            case "month":
                return /^\d{4}-(0[1-9]|1[0-2])$/.test(s.month) && year(s.month.slice(0, 4));
            case "quarter":
                return year(s.quarterYear);
            case "year":
                return year(s.year);
            case "custom":
                return Boolean(s.from && s.to && s.from <= s.to);
            default:
                return true;
        }
    }

    get typeRows() {
        return TYPES.map(([key, label]) => ({ key, label, count: this.state.data.by_type[key] || 0 }));
    }

    get statusRows() {
        const data = this.state.data;
        const total = data.by_status.active + data.by_status.on_leave + data.by_status.resigned + data.by_status.retired;
        return STATUSES.map(([key, label]) => ({
            key, label, count: data.by_status[key] || 0, width: this.pct(data.by_status[key] || 0, total),
        }));
    }

    get unitRows() {
        const max = this.maxUnit;
        return this.state.data.units.map((row) => ({ ...row, width: this.pct(row.total, max) }));
    }

    get maxUnit() {
        return Math.max(1, ...this.state.data.units.filter((row) => row.depth === 0).map((row) => row.total));
    }

    get movementChips() {
        const counts = this.state.data.movements.counts;
        return KINDS.filter(([key]) => counts[key] || this.state.movementKind === key).map(([key, label]) => ({
            key, label, count: counts[key] || 0,
        }));
    }

    kindBadge(kind) {
        return KIND_BADGE[kind] || "gone";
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
            this.state.refreshing = false;
        }
    }

    selectTab(key) {
        this.state.tab = key;
        if (key === "vtvl" && !this.state.vtvl) {
            return this.loadVtvl();
        }
    }

    /** Thống kê VTVL và bậc (chỉ Admin kiêm Phụ trách; máy chủ kiểm lại). Bộ lọc nạp một lần. */
    loadVtvl() {
        return this.run(async () => {
            const model = "edu.hr.vtvl.stats";
            if (!this.state.vtvlFilters) {
                this.state.vtvlFilters = await this.orm.call(model, "get_filters", []);
                this.state.vtvlYear = String(this.state.vtvlFilters.default_year);
            }
            this.state.vtvl = await this.orm.call(model, "get_stats", [
                Number(this.state.vtvlYear), this.state.vtvlUnit ? Number(this.state.vtvlUnit) : false,
                this.state.vtvlCode ? Number(this.state.vtvlCode) : false,
            ]);
        });
    }

    quotaStatus(status) {
        return QUOTA_STATUS[status] || { label: status, badge: "gone" };
    }

    groupLabel(code) {
        return { QL: "Quản lý", CM: "Chuyên môn, nghiệp vụ", HT: "Hỗ trợ" }[code] || code;
    }

    selectDecisionKind(kind) {
        this.state.decisionKind = kind;
    }

    load() {
        return this.run(async () => {
            this.state.refreshing = Boolean(this.state.data);
            const data = await this.call("get_dashboard", [this.period, this.gid]);
            this.state.data = data;
            this.state.movements = {
                rows: data.movements.rows, total: data.movements.total, has_next: data.movements.has_next,
            };
            this.state.movementKind = "";
            this.state.movementOffset = 0;
            this.state.unit = "";
            this.state.search = "";
            this.state.disciplineUnit = "";
            this.state.disciplineSearch = "";
            this.state.rewards = await this.call("list_decisions", ["reward", this.period, false, "", 0, this.gid]);
            this.state.discipline = data.scope.kind === "school"
                ? await this.call("list_decisions", ["discipline", this.period, false, "", 0, this.gid])
                : null;
            if (!this.isSchool) {
                this.state.decisionKind = "reward";
            }
        });
    }

    setPeriod(field, value) {
        this.state[field] = value;
        return this.onPeriodChange();
    }

    pickUnit(which, value) {
        if (which === "rewards") {
            this.state.unit = value;
            return this.loadRewards(0);
        }
        this.state.disciplineUnit = value;
        return this.loadDiscipline(0);
    }

    /** Đổi bất kỳ ô nào của kỳ → tự cập nhật (chỉ khi kỳ đã hợp lệ). */
    onPeriodChange() {
        if (this.periodReady) {
            return this.load();
        }
    }

    loadMovements(offset) {
        return this.run(async () => {
            this.state.movements = await this.call("list_movements", [
                this.period, offset, this.state.movementKind || false, this.gid,
            ]);
            this.state.movementOffset = offset;
        });
    }

    pickMovementKind(kind) {
        this.state.movementKind = kind;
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
                "discipline", this.period, this.state.disciplineUnit ? Number(this.state.disciplineUnit) : false,
                this.state.disciplineSearch.trim(), offset, this.gid,
            ]);
            this.state.discipline.offset = offset;
        });
    }
}
