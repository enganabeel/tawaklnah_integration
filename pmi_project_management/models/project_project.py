# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.translate import LazyTranslate

_lt = LazyTranslate(__name__)

PHASES = [
    ('initiating', 'Initiating'), ('planning', 'Planning'), ('executing', 'Executing'),
    ('monitoring', 'Monitoring & Controlling'), ('closing', 'Closing'), ('closed', 'Closed'),
]
PHASE_ORDER = [p[0] for p in PHASES]

GATE_CRITERIA = {
    'initiating': [
        (_lt("Project charter approved by the sponsor"), True), (_lt("Project manager assigned"), True),
        (_lt("Stakeholder register created"), True), (_lt("High-level risks and assumptions recorded"), False),
    ],
    'planning': [
        (_lt("Scope statement and requirements baselined"), True), (_lt("Schedule and WBS developed"), True),
        (_lt("Budget approved"), True), (_lt("Risk register and response plans ready"), True),
        (_lt("Communication and quality plans ready"), False), (_lt("Performance baseline set"), True),
    ],
    'executing': [
        (_lt("Deliverables produced and verified"), True), (_lt("No critical open issues"), True),
        (_lt("Approved changes implemented"), False), (_lt("Status reports issued as planned"), False),
    ],
    'monitoring': [
        (_lt("Deliverables accepted by the customer"), True), (_lt("Final cost and schedule variances reviewed"), True),
        (_lt("All change requests closed"), False), (_lt("Contract payments settled"), False),
    ],
}


class ProjectProject(models.Model):
    _inherit = 'project.project'

    pmi_phase = fields.Selection(PHASES, string='PMI Phase', default='initiating', required=True, tracking=True, index=True, copy=False)
    pmi_priority = fields.Selection([('0', 'Low'), ('1', 'Medium'), ('2', 'High'), ('3', 'Critical')], string='Priority', default='1')
    portfolio_id = fields.Many2one('pmi.portfolio', string='Portfolio', index=True, tracking=True, ondelete='set null')
    program_id = fields.Many2one('pmi.program', string='Program', index=True, ondelete='set null')
    initiative_id = fields.Many2one('pmi.initiative', string='Initiative', index=True, ondelete='set null')
    pmi_scope_in = fields.Html(string='In Scope')
    pmi_scope_out = fields.Html(string='Out of Scope')

    pmi_baseline_start = fields.Date(string='Baseline Start', copy=False, readonly=True)
    pmi_baseline_end = fields.Date(string='Baseline Finish', copy=False, readonly=True)
    pmi_baseline_bac = fields.Monetary(string='Baseline Budget', currency_field='currency_id', copy=False, readonly=True)

    bac = fields.Monetary(string='Budget at Completion', currency_field='currency_id', compute='_compute_bac', store=True)
    actual_cost = fields.Monetary(string='Actual Cost', currency_field='currency_id', compute='_compute_actual_cost', store=True)
    pmi_progress = fields.Float(string='Progress %', compute='_compute_pmi_progress', store=True)
    pmi_planned_progress = fields.Float(string='Planned Progress %', compute='_compute_evm')
    pmi_pv = fields.Monetary(string='Planned Value (PV)', currency_field='currency_id', compute='_compute_evm')
    pmi_ev = fields.Monetary(string='Earned Value (EV)', currency_field='currency_id', compute='_compute_evm')
    pmi_cpi = fields.Float(string='CPI', compute='_compute_evm', digits=(16, 2))
    pmi_spi = fields.Float(string='SPI', compute='_compute_evm', digits=(16, 2))
    pmi_eac = fields.Monetary(string='Estimate at Completion (EAC)', currency_field='currency_id', compute='_compute_evm')
    pmi_vac = fields.Monetary(string='Variance at Completion (VAC)', currency_field='currency_id', compute='_compute_evm')
    pmi_health = fields.Selection([('green', 'On Track'), ('amber', 'Watch'), ('red', 'At Risk')], string='Health',
                                  compute='_compute_pmi_health', store=True)

    # ------------------------------------------------------------------ computes
    @api.depends('pmi_budget_ids.planned_amount', 'pmi_change_ids.state', 'pmi_change_ids.impact_cost', 'pmi_charter_ids.budget',
                 'pmi_charter_ids.state')
    def _compute_bac(self):
        for rec in self:
            lines = sum(rec.pmi_budget_ids.mapped('planned_amount'))
            if not lines:
                charters = rec.pmi_charter_ids.filtered(lambda c: c.state == 'approved') or rec.pmi_charter_ids
                lines = sum(charters.mapped('budget'))
            changes = sum(rec.pmi_change_ids.filtered(lambda c: c.state in ('approved', 'implemented')).mapped('impact_cost'))
            rec.bac = lines + changes

    @api.depends('pmi_cost_ids.amount', 'pmi_cost_ids.state')
    def _compute_actual_cost(self):
        for rec in self:
            rec.actual_cost = sum(rec.pmi_cost_ids.filtered(lambda c: c.state == 'confirmed').mapped('amount'))

    @api.depends('tasks.pmi_progress', 'tasks.pmi_total_weight', 'tasks.parent_id', 'tasks.active')
    def _compute_pmi_progress(self):
        for rec in self:
            roots = rec.tasks.filtered(lambda t: not t.parent_id)
            total = sum(roots.mapped('pmi_total_weight'))
            rec.pmi_progress = sum(t.pmi_progress * t.pmi_total_weight for t in roots) / total if total else 0.0

    def _planned_progress(self):
        self.ensure_one()
        start = self.pmi_baseline_start or self.date_start
        end = self.pmi_baseline_end or self.date
        if not start or not end or end <= start:
            return 0.0
        today = fields.Date.context_today(self)
        if today <= start:
            return 0.0
        if today >= end:
            return 100.0
        return 100.0 * (today - start).days / (end - start).days

    def _get_evm(self):
        """Earned value metrics of the project (PMBOK)."""
        self.ensure_one()
        bac, ac = self.bac, self.actual_cost
        planned = self._planned_progress()
        progress = self.pmi_progress
        pv = bac * planned / 100.0
        ev = bac * progress / 100.0
        cpi = ev / ac if ac else 0.0
        spi = ev / pv if pv else 0.0
        eac = bac / cpi if cpi else bac
        return {
            'bac': bac, 'pv': pv, 'ev': ev, 'ac': ac, 'cpi': cpi, 'spi': spi, 'eac': eac,
            'etc': eac - ac, 'vac': bac - eac, 'cv': ev - ac, 'sv': ev - pv,
            'tcpi': (bac - ev) / (bac - ac) if bac > ac else 0.0,
            'progress': progress, 'planned_progress': planned,
        }

    @api.depends('bac', 'actual_cost', 'pmi_progress', 'date', 'date_start', 'pmi_baseline_start', 'pmi_baseline_end', 'pmi_phase')
    def _compute_evm(self):
        for rec in self:
            evm = rec._get_evm()
            rec.pmi_planned_progress = evm['planned_progress']
            rec.pmi_pv, rec.pmi_ev = evm['pv'], evm['ev']
            rec.pmi_cpi, rec.pmi_spi = evm['cpi'], evm['spi']
            rec.pmi_eac, rec.pmi_vac = evm['eac'], evm['vac']

    @api.depends('actual_cost', 'bac', 'pmi_progress', 'pmi_phase', 'pmi_risk_ids.level', 'pmi_risk_ids.state',
                 'pmi_milestone_ids.state', 'pmi_milestone_ids.date_planned', 'pmi_issue_ids.state', 'pmi_issue_ids.priority')
    def _compute_pmi_health(self):
        today = fields.Date.context_today(self)
        for rec in self:
            if rec.pmi_phase in ('initiating', 'closed'):
                rec.pmi_health = 'green'
                continue
            evm = rec._get_evm()
            score = 0   # 0 green, 1 amber, 2 red
            if evm['ac'] and evm['cpi']:
                score = max(score, 2 if evm['cpi'] < 0.8 else 1 if evm['cpi'] < 0.95 else 0)
            if evm['pv'] and evm['spi']:
                score = max(score, 2 if evm['spi'] < 0.8 else 1 if evm['spi'] < 0.95 else 0)
            risks = rec.pmi_risk_ids.filtered(lambda r: r.state not in ('closed',) and r.kind == 'threat')
            if any(r.level == 'extreme' for r in risks):
                score = max(score, 2)
            elif any(r.level == 'high' for r in risks):
                score = max(score, 1)
            if any(m.state == 'planned' and m.date_planned and m.date_planned < today for m in rec.pmi_milestone_ids):
                score = max(score, 1)
            if any(i.state in ('open', 'inprogress', 'escalated') and i.priority == '3' for i in rec.pmi_issue_ids):
                score = max(score, 1)
            rec.pmi_health = ('green', 'amber', 'red')[score]

    # ------------------------------------------------------------------ life cycle
    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._pmi_create_gates()
        return records

    def _pmi_create_gates(self):
        Gate = self.env['pmi.gate']
        for rec in self:
            if rec.pmi_gate_ids:
                continue
            for phase, criteria in GATE_CRITERIA.items():
                label = dict(PHASES)[phase]
                Gate.create({
                    'name': _("%s Gate", label),
                    'project_id': rec.id,
                    'phase': phase,
                    'line_ids': [(0, 0, {'name': str(name), 'required': req}) for name, req in criteria],
                })

    # ------------------------------------------------------------------ actions
    def action_pmi_next_phase(self):
        self.ensure_one()
        phase = self.pmi_phase
        if phase in ('closing', 'closed'):
            raise UserError(_("Use the closure report to close the project."))
        if phase == 'initiating':
            charter = self.pmi_charter_ids.filtered(lambda c: c.state == 'approved')
            if not charter:
                raise UserError(_("An approved project charter is required before leaving the initiating phase."))
        gate = self.pmi_gate_ids.filtered(lambda g: g.phase == phase)
        if gate and not gate.filtered(lambda g: g.state in ('approved', 'conditional')):
            raise UserError(_("The %s phase gate must be approved before moving to the next phase.", dict(PHASES)[phase]))
        nxt = PHASE_ORDER[PHASE_ORDER.index(phase) + 1]
        self.pmi_phase = nxt
        self.message_post(body=_("Project moved to the %s phase.", dict(PHASES)[nxt]))
        return True

    def action_pmi_set_baseline(self):
        self.ensure_one()
        tasks = self.tasks
        for t in tasks:
            t.write({'pmi_base_start': t.pmi_start, 'pmi_base_end': t.pmi_end})
        for m in self.pmi_milestone_ids:
            m.date_baseline = m.date_planned
        starts = [t.pmi_start for t in tasks if t.pmi_start] or ([self.date_start] if self.date_start else [])
        ends = [t.pmi_end for t in tasks if t.pmi_end] or ([self.date] if self.date else [])
        start, end = (min(starts) if starts else False), (max(ends) if ends else False)
        number = len(self.pmi_baseline_ids) + 1
        self.env['pmi.baseline'].create({
            'name': _("Baseline v%s - %s", number, self.name),
            'project_id': self.id, 'planned_start': start, 'planned_end': end, 'bac': self.bac,
            'task_count': len(tasks), 'milestone_count': len(self.pmi_milestone_ids),
        })
        self.write({'pmi_baseline_start': start, 'pmi_baseline_end': end, 'pmi_baseline_bac': self.bac})
        self.message_post(body=_("Performance baseline v%s set.", number))
        return True

    def action_pmi_snapshot(self):
        for rec in self:
            rec._pmi_take_snapshot()
        return True

    def _pmi_take_snapshot(self):
        self.ensure_one()
        evm = self._get_evm()
        Snapshot = self.env['pmi.snapshot']
        today = fields.Date.context_today(self)
        vals = {'project_id': self.id, 'date': today, 'bac': evm['bac'], 'pv': evm['pv'], 'ev': evm['ev'], 'ac': evm['ac'],
                'cpi': evm['cpi'], 'spi': evm['spi'], 'eac': evm['eac'], 'progress': evm['progress']}
        existing = Snapshot.search([('project_id', '=', self.id), ('date', '=', today)], limit=1)
        if existing:
            existing.write(vals)
            return existing
        return Snapshot.create(vals)

    @api.model
    def _cron_pmi_daily(self):
        projects = self.search([('pmi_phase', 'in', ('planning', 'executing', 'monitoring', 'closing'))])
        projects._compute_pmi_health()
        for rec in projects.filtered(lambda p: p.pmi_phase in ('executing', 'monitoring')):
            rec._pmi_take_snapshot()
        # overdue reminders
        today = fields.Date.context_today(self)
        for action in self.env['pmi.action'].search([('state', 'in', ('open', 'inprogress')), ('due_date', '<', today), ('owner_id', '!=', False)]):
            action.activity_schedule('mail.mail_activity_data_todo', user_id=action.owner_id.id,
                                     note=_("Action item overdue: %s", action.name))
        return True
