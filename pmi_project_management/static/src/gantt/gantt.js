/** @odoo-module **/
import { Component, onWillStart, onWillUnmount, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { _t } from "@web/core/l10n/translation";

const DAY = 86400000;
const ROW_H = 32;
const ZOOMS = { week: 16, month: 6, quarter: 2.5 };

const toDay = (s) => (s ? Math.floor(Date.parse(s + "T00:00:00Z") / DAY) : null);
const toStr = (d) => new Date(d * DAY).toISOString().slice(0, 10);

export class PmiGantt extends Component {
    static template = "pmi_project_management.Gantt";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.state = useState({ loading: true, rows: [], today: null, zoom: "month", projects: [], project_id: false });
        this.drag = null;
        this._onMove = this.onMove.bind(this);
        this._onUp = this.onUp.bind(this);
        onWillStart(async () => {
            this.state.projects = await this.orm.searchRead("project.project", [["pmi_phase", "!=", "closed"]], ["name"], { limit: 100 });
            await this.load();
        });
        onWillUnmount(() => this.stopDrag());
    }

    async load() {
        this.state.loading = true;
        const ids = this.state.project_id ? [this.state.project_id] : [];
        const res = await this.orm.call("pmi.dashboard", "get_gantt_data", [ids]);
        this.state.rows = res.rows.map((r) => ({ ...r, s: toDay(r.start), e: toDay(r.end), bs: toDay(r.base_start), be: toDay(r.base_end) }));
        this.state.today = toDay(res.today);
        this.state.loading = false;
    }

    onProject(ev) {
        this.state.project_id = ev.target.value ? parseInt(ev.target.value) : false;
        this.load();
    }

    setZoom(z) { this.state.zoom = z; }

    get px() { return ZOOMS[this.state.zoom]; }

    get range() {
        const vals = [];
        for (const r of this.state.rows) {
            for (const v of [r.s, r.e, r.bs, r.be]) { if (v) { vals.push(v); } }
        }
        vals.push(this.state.today);
        const min = Math.min(...vals) - 7;
        const max = Math.max(...vals) + 21;
        return { min, max, days: max - min };
    }

    get width() { return this.range.days * this.px; }

    x(day) { return (day - this.range.min) * this.px; }

    get monthTicks() {
        const { min, max } = this.range;
        const out = [];
        let d = new Date(min * DAY);
        d = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), 1));
        while (d.getTime() / DAY < max) {
            const day = d.getTime() / DAY;
            out.push({ left: this.x(day), label: d.toLocaleDateString(undefined, { month: "short", year: "numeric", timeZone: "UTC" }) });
            d = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1));
        }
        return out;
    }

    get weekTicks() {
        if (this.state.zoom === "quarter") { return []; }
        const { min, max } = this.range;
        const out = [];
        const step = this.state.zoom === "week" ? 1 : 7;
        const start = min - ((min + 4) % 7); // align on Mondays (1970-01-01 was Thursday)
        for (let d = start; d < max; d += step) {
            if (d < min) { continue; }
            const dt = new Date(d * DAY);
            out.push({ left: this.x(d), label: this.state.zoom === "week" ? String(dt.getUTCDate()) : `${dt.getUTCMonth() + 1}/${dt.getUTCDate()}` });
        }
        return out;
    }

    get todayX() { return this.x(this.state.today); }

    barStyle(r) {
        return `left:${this.x(r.s)}px;width:${Math.max((r.e - r.s + 1) * this.px, 6)}px`;
    }

    baseStyle(r) {
        return `left:${this.x(r.bs)}px;width:${Math.max((r.be - r.bs + 1) * this.px, 4)}px`;
    }

    get deps() {
        const idx = {};
        this.state.rows.forEach((r, i) => { idx[r.id] = i; });
        const lines = [];
        this.state.rows.forEach((r, i) => {
            for (const dep of r.deps || []) {
                const j = idx[dep];
                if (j === undefined) { continue; }
                const p = this.state.rows[j];
                if (!p.e || !r.s) { continue; }
                const x1 = this.x(p.e + 1), y1 = j * ROW_H + ROW_H / 2;
                const x2 = this.x(r.s), y2 = i * ROW_H + ROW_H / 2;
                const mx = Math.max(x1 + 8, x2 - 8);
                lines.push(`M${x1},${y1} L${mx},${y1} L${mx},${y2} L${x2},${y2}`);
            }
        });
        return lines;
    }

    get canvasHeight() { return this.state.rows.length * ROW_H; }

    openRow(r) {
        const model = r.type === "project" ? "project.project" : r.type === "milestone" ? "pmi.milestone" : "project.task";
        this.action.doAction({ type: "ir.actions.act_window", res_model: model, res_id: r.res_id, views: [[false, "form"]] });
    }

    // ---------------------------------------------------------------- drag & drop scheduling
    startDrag(ev, r, mode) {
        if (r.type !== "task" || r.closed || !r.s || !r.e) { return; }
        ev.preventDefault();
        ev.stopPropagation();
        this.drag = { r, mode, x0: ev.clientX, s0: r.s, e0: r.e };
        window.addEventListener("mousemove", this._onMove);
        window.addEventListener("mouseup", this._onUp);
    }

    onMove(ev) {
        const d = this.drag;
        if (!d) { return; }
        const delta = Math.round((ev.clientX - d.x0) / this.px);
        if (d.mode === "move") {
            d.r.s = d.s0 + delta;
            d.r.e = d.e0 + delta;
        } else {
            d.r.e = Math.max(d.s0, d.e0 + delta);
        }
    }

    async onUp() {
        const d = this.drag;
        this.stopDrag();
        if (!d || (d.r.s === d.s0 && d.r.e === d.e0)) { return; }
        try {
            await this.orm.write("project.task", [d.r.res_id], { pmi_start: toStr(d.r.s), pmi_end: toStr(d.r.e) });
            this.notification.add(_t("Task rescheduled"), { type: "success" });
        } catch (e) {
            d.r.s = d.s0;
            d.r.e = d.e0;
            throw e;
        }
    }

    stopDrag() {
        this.drag = null;
        window.removeEventListener("mousemove", this._onMove);
        window.removeEventListener("mouseup", this._onUp);
    }
}

registry.category("actions").add("pmi_gantt", PmiGantt);
