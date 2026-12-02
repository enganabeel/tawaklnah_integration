/** @odoo-module **/
import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";
import { formatFloat, formatMonetary } from "@web/views/fields/formatters";

const HEALTH_COLORS = { green: "#2e9e5b", amber: "#e0a100", red: "#d64545" };
const LEVEL_COLORS = { low: "#2e9e5b", medium: "#4f8fd6", high: "#e0a100", extreme: "#d64545" };

export class PmiDashboard extends Component {
    static template = "pmi_project_management.Dashboard";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            loading: true, data: null,
            filters: { portfolio_id: false, phase: false, only_open: true },
        });
        onWillStart(() => this.load());
    }

    async load() {
        this.state.loading = true;
        this.state.data = await this.orm.call("pmi.dashboard", "get_data", [this.state.filters]);
        this.state.loading = false;
    }

    async onFilter(ev, key) {
        const v = ev.target.value;
        this.state.filters[key] = v === "" ? false : (key === "portfolio_id" ? parseInt(v) : v);
        await this.load();
    }

    async toggleOpen(ev) {
        this.state.filters.only_open = ev.target.checked;
        await this.load();
    }

    get alertDefs() {
        return [
            ["overdue_tasks", _t("Overdue tasks"), "fa-clock-o"],
            ["overdue_milestones", _t("Overdue milestones"), "fa-flag"],
            ["open_issues", _t("Open issues"), "fa-bug"],
            ["overdue_issues", _t("Overdue issues"), "fa-exclamation-circle"],
            ["pending_changes", _t("Pending changes"), "fa-exchange"],
            ["pending_gates", _t("Gates awaiting decision"), "fa-road"],
            ["pending_requests", _t("Pending project requests"), "fa-inbox"],
        ];
    }

    get phaseRows() {
        const d = this.state.data.phases;
        const labels = {
            initiating: _t("Initiating"), planning: _t("Planning"), executing: _t("Executing"),
            monitoring: _t("Monitoring & Controlling"), closing: _t("Closing"), closed: _t("Closed"),
        };
        const max = Math.max(1, ...Object.values(d));
        return Object.keys(labels).map((k) => ({ key: k, label: labels[k], count: d[k] || 0, pct: ((d[k] || 0) / max) * 100 }));
    }

    get healthSlices() {
        const h = this.state.data.health;
        const total = Math.max(1, h.green + h.amber + h.red);
        let acc = 0;
        const stops = [];
        for (const k of ["green", "amber", "red"]) {
            const pct = (h[k] / total) * 100;
            stops.push(`${HEALTH_COLORS[k]} ${acc}% ${acc + pct}%`);
            acc += pct;
        }
        const empty = h.green + h.amber + h.red === 0;
        return {
            gradient: empty ? "#e5e7eb" : `conic-gradient(${stops.join(",")})`,
            items: [
                { key: "green", label: _t("On Track"), count: h.green, color: HEALTH_COLORS.green },
                { key: "amber", label: _t("Watch"), count: h.amber, color: HEALTH_COLORS.amber },
                { key: "red", label: _t("At Risk"), count: h.red, color: HEALTH_COLORS.red },
            ],
        };
    }

    get heatmap() {
        const m = this.state.data.risks.matrix;
        const rows = [];
        for (let p = 5; p >= 1; p--) {
            const cells = [];
            for (let i = 1; i <= 5; i++) {
                const score = p * i;
                const level = score >= 16 ? "extreme" : score >= 10 ? "high" : score >= 5 ? "medium" : "low";
                cells.push({ p, i, count: m[`${p}-${i}`] || 0, color: LEVEL_COLORS[level] });
            }
            rows.push({ p, cells });
        }
        return rows;
    }

    get trend() {
        const rows = this.state.data.cost_trend;
        const max = Math.max(1, ...rows.map((r) => r.value));
        const w = 420, h = 150, pad = 24, bw = (w - pad * 2) / rows.length;
        return {
            w, h,
            bars: rows.map((r, i) => {
                const bh = (r.value / max) * (h - 40);
                return { x: pad + i * bw + bw * 0.15, y: h - 20 - bh, w: bw * 0.7, h: bh, label: r.label.slice(2), value: r.value };
            }),
        };
    }

    get categoryRows() {
        const rows = this.state.data.cost_categories;
        const max = Math.max(1, ...rows.map((r) => r.value));
        return rows.map((r) => ({ ...r, pct: (r.value / max) * 100 }));
    }

    money(v) {
        const c = this.state.data.currency;
        const n = formatFloat(v || 0, { digits: [16, 0] });
        return c.position === "after" ? `${n} ${c.symbol}` : `${c.symbol} ${n}`;
    }

    healthColor(h) { return HEALTH_COLORS[h] || "#9aa0a6"; }

    perfClass(v) {
        if (!v) { return "text-muted"; }
        return v >= 0.95 ? "text-success" : v >= 0.8 ? "text-warning" : "text-danger";
    }

    open(model, name, domain = [], views = [[false, "list"], [false, "form"]]) {
        this.action.doAction({ type: "ir.actions.act_window", name, res_model: model, views, domain });
    }

    openProject(id) {
        this.action.doAction({ type: "ir.actions.act_window", res_model: "project.project", res_id: id, views: [[false, "form"]] });
    }

    openAlert(kind) {
        const today = new Date().toISOString().slice(0, 10);
        const map = {
            overdue_tasks: ["project.task", _t("Overdue Tasks"), [["is_closed", "=", false], ["pmi_end", "<", today]]],
            overdue_milestones: ["pmi.milestone", _t("Overdue Milestones"), [["state", "=", "planned"], ["date_planned", "<", today]]],
            open_issues: ["pmi.issue", _t("Open Issues"), [["state", "in", ["open", "inprogress", "escalated"]]]],
            overdue_issues: ["pmi.issue", _t("Overdue Issues"), [["state", "in", ["open", "inprogress", "escalated"]], ["date_due", "<", today]]],
            pending_changes: ["pmi.change", _t("Pending Change Requests"), [["state", "in", ["submitted", "analysis", "ccb"]]]],
            pending_gates: ["pmi.gate", _t("Gates Awaiting Decision"), [["state", "=", "review"]]],
            pending_requests: ["pmi.request", _t("Requests Awaiting Decision"), [["state", "in", ["submitted", "review"]]]],
            high_risks: ["pmi.risk", _t("High / Extreme Risks"), [["state", "!=", "closed"], ["kind", "=", "threat"], ["level", "in", ["high", "extreme"]]]],
        };
        const [model, name, domain] = map[kind];
        this.open(model, name, domain);
    }
}

registry.category("actions").add("pmi_dashboard", PmiDashboard);
