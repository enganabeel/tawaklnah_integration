# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import api, fields, models


class PmiDashboard(models.AbstractModel):
    _name = 'pmi.dashboard'
    _description = 'PMI Dashboard Data Provider'

    @api.model
    def _project_domain(self, filters):
        domain = [('pmi_phase', '!=', False)]
        if filters.get('portfolio_id'):
            domain.append(('portfolio_id', '=', filters['portfolio_id']))
        if filters.get('phase'):
            domain.append(('pmi_phase', '=', filters['phase']))
        if filters.get('only_open', True):
            domain.append(('pmi_phase', '!=', 'closed'))
        return domain

    @api.model
    def get_data(self, filters=None):
        filters = filters or {}
        Project = self.env['project.project']
        projects = Project.search(self._project_domain(filters))
        all_projects = Project.search(self._project_domain(dict(filters, only_open=False, phase=False)))
        currency = self.env.company.currency_id
        pids = projects.ids
        Risk, Issue, Change = self.env['pmi.risk'], self.env['pmi.issue'], self.env['pmi.change']
        today = fields.Date.context_today(self)

        phases = {'initiating': 0, 'planning': 0, 'executing': 0, 'monitoring': 0, 'closing': 0, 'closed': 0}
        for p in all_projects:
            phases[p.pmi_phase] = phases.get(p.pmi_phase, 0) + 1
        health = {'green': 0, 'amber': 0, 'red': 0}
        for p in projects:
            health[p.pmi_health or 'green'] += 1

        bac = sum(projects.mapped('bac'))
        ac = sum(projects.mapped('actual_cost'))
        ev = sum(projects.mapped('pmi_ev'))
        pv = sum(projects.mapped('pmi_pv'))

        open_risks = Risk.search([('project_id', 'in', pids), ('state', 'not in', ('closed',)), ('kind', '=', 'threat')])
        levels = {'low': 0, 'medium': 0, 'high': 0, 'extreme': 0}
        matrix = {}
        for r in open_risks:
            levels[r.level] += 1
            key = '%s-%s' % (r.probability, r.impact)
            matrix[key] = matrix.get(key, 0) + 1
        open_issues = Issue.search_count([('project_id', 'in', pids), ('state', 'in', ('open', 'inprogress', 'escalated'))])
        overdue_issues = Issue.search_count([('project_id', 'in', pids), ('state', 'in', ('open', 'inprogress', 'escalated')), ('date_due', '<', today)])
        pending_changes = Change.search_count([('project_id', 'in', pids), ('state', 'in', ('submitted', 'analysis', 'ccb'))])
        overdue_milestones = self.env['pmi.milestone'].search_count(
            [('project_id', 'in', pids), ('state', '=', 'planned'), ('date_planned', '<', today)])
        pending_gates = self.env['pmi.gate'].search_count([('project_id', 'in', pids), ('state', '=', 'review')])
        pending_requests = self.env['pmi.request'].search_count([('state', 'in', ('submitted', 'review'))])
        overdue_tasks = self.env['project.task'].search_count(
            [('project_id', 'in', pids), ('is_closed', '=', False), ('pmi_end', '<', today)])

        rows = []
        for p in projects.sorted(lambda r: (-(['green', 'amber', 'red'].index(r.pmi_health or 'green')), r.name))[:12]:
            rows.append({
                'id': p.id, 'name': p.name, 'manager': p.user_id.name or '', 'phase': p.pmi_phase,
                'phase_label': dict(p._fields['pmi_phase']._description_selection(self.env)).get(p.pmi_phase), 'health': p.pmi_health,
                'progress': round(p.pmi_progress, 1), 'planned': round(p.pmi_planned_progress, 1),
                'bac': p.bac, 'ac': p.actual_cost, 'cpi': round(p.pmi_cpi, 2), 'spi': round(p.pmi_spi, 2),
            })

        # monthly cost trend (confirmed costs, last 6 months)
        trend = []
        start = today.replace(day=1)
        months = []
        for i in range(5, -1, -1):
            y, m = start.year, start.month - i
            while m <= 0:
                m += 12
                y -= 1
            months.append((y, m))
        costs = self.env['pmi.cost'].search([('project_id', 'in', pids), ('state', '=', 'confirmed')])
        for (y, m) in months:
            total = sum(c.amount for c in costs if c.date and c.date.year == y and c.date.month == m)
            trend.append({'label': '%04d-%02d' % (y, m), 'value': total})

        categories = {}
        for c in costs:
            categories[c.category] = categories.get(c.category, 0.0) + c.amount
        cat_labels = dict(self.env['pmi.cost']._fields['category']._description_selection(self.env))
        cat_rows = [{'key': k, 'label': cat_labels.get(k, k), 'value': v} for k, v in sorted(categories.items(), key=lambda kv: -kv[1])]

        return {
            'currency': {'symbol': currency.symbol, 'position': currency.position},
            'counts': {
                'projects': len(projects), 'portfolios': self.env['pmi.portfolio'].search_count([]),
                'programs': self.env['pmi.program'].search_count([]),
            },
            'phases': phases, 'health': health,
            'finance': {
                'bac': bac, 'ac': ac, 'ev': ev, 'pv': pv,
                'cpi': round(ev / ac, 2) if ac else 0.0, 'spi': round(ev / pv, 2) if pv else 0.0,
                'eac': round(bac / (ev / ac), 2) if ac and ev else bac,
            },
            'risks': {'levels': levels, 'matrix': matrix, 'open': len(open_risks)},
            'alerts': {
                'open_issues': open_issues, 'overdue_issues': overdue_issues, 'pending_changes': pending_changes,
                'overdue_milestones': overdue_milestones, 'pending_gates': pending_gates,
                'pending_requests': pending_requests, 'overdue_tasks': overdue_tasks,
            },
            'projects': rows, 'cost_trend': trend, 'cost_categories': cat_rows,
            'portfolios': [{'id': p.id, 'name': p.name} for p in self.env['pmi.portfolio'].search([])],
        }

    @api.model
    def get_gantt_data(self, project_ids=None):
        domain = [('project_id', '!=', False)]
        if project_ids:
            domain.append(('project_id', 'in', project_ids))
        else:
            domain.append(('project_id.pmi_phase', '!=', 'closed'))
        projects = self.env['project.project'].search(
            [('pmi_phase', '!=', 'closed')] + ([('id', 'in', project_ids)] if project_ids else []), limit=60)
        tasks = self.env['project.task'].search(domain + [('project_id', 'in', projects.ids)], order='project_id, parent_id, sequence, id', limit=1200)
        dated = set(tasks.filtered('pmi_start').mapped('project_id').ids)
        projects = projects.sorted(lambda p: (0 if p.id in dated else 1, p.name))
        today = fields.Date.context_today(self)
        out = []
        for p in projects:
            ptasks = tasks.filtered(lambda t: t.project_id == p)
            starts = [t.pmi_start for t in ptasks if t.pmi_start] + ([p.date_start] if p.date_start else [])
            ends = [t.pmi_end for t in ptasks if t.pmi_end] + ([p.date] if p.date else [])
            out.append({
                'type': 'project', 'id': 'p%d' % p.id, 'res_id': p.id, 'name': p.name, 'level': 0,
                'start': fields.Date.to_string(min(starts)) if starts else False,
                'end': fields.Date.to_string(max(ends)) if ends else False,
                'progress': p.pmi_progress, 'health': p.pmi_health,
            })

            def add(parent, level):
                for t in ptasks.filtered(lambda x: x.parent_id == parent).sorted(lambda x: (x.sequence, x.id)):
                    out.append({
                        'type': 'task', 'id': 't%d' % t.id, 'res_id': t.id, 'name': t.name, 'level': level,
                        'start': fields.Date.to_string(t.pmi_start) if t.pmi_start else False,
                        'end': fields.Date.to_string(t.pmi_end) if t.pmi_end else False,
                        'base_start': fields.Date.to_string(t.pmi_base_start) if t.pmi_base_start else False,
                        'base_end': fields.Date.to_string(t.pmi_base_end) if t.pmi_base_end else False,
                        'progress': t.pmi_progress, 'closed': t.is_closed,
                        'late': bool(t.pmi_end and t.pmi_end < today and not t.is_closed),
                        'users': ', '.join(t.user_ids.mapped('name')),
                        'deps': ['t%d' % d.id for d in t.depend_on_ids],
                    })
                    add(t, level + 1)
            add(self.env['project.task'], 1)
            for m in p.pmi_milestone_ids:
                out.append({'type': 'milestone', 'id': 'm%d' % m.id, 'res_id': m.id, 'name': m.name, 'level': 1,
                            'start': fields.Date.to_string(m.date_planned), 'end': fields.Date.to_string(m.date_planned),
                            'state': m.state})
        return {'rows': out, 'today': fields.Date.to_string(today)}
