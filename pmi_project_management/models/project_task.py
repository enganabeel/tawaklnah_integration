# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ProjectTask(models.Model):
    _inherit = 'project.task'

    pmi_wbs_code = fields.Char(string='WBS Code', copy=False)
    pmi_start = fields.Date(string='Planned Start', tracking=True)
    pmi_end = fields.Date(string='Planned Finish', tracking=True)
    pmi_base_start = fields.Date(string='Baseline Start', copy=False, readonly=True)
    pmi_base_end = fields.Date(string='Baseline Finish', copy=False, readonly=True)
    pmi_variance_days = fields.Integer(string='Finish Variance (days)', compute='_compute_pmi_variance')
    pmi_percent = fields.Float(string='% Complete', default=0.0, tracking=True)
    pmi_weight = fields.Float(string='Weight', default=1.0, help="Relative weight of the task when rolling progress up to the project.")
    pmi_total_weight = fields.Float(string='Total Weight', compute='_compute_pmi_progress', store=True, recursive=True)
    pmi_progress = fields.Float(string='Rolled-up Progress %', compute='_compute_pmi_progress', store=True, recursive=True)
    pmi_deliverable_ids = fields.One2many('pmi.deliverable', 'task_id', string='Deliverables')

    @api.depends('pmi_percent', 'pmi_weight', 'child_ids.pmi_progress', 'child_ids.pmi_total_weight')
    def _compute_pmi_progress(self):
        for task in self:
            children = task.child_ids
            if children:
                total = sum(children.mapped('pmi_total_weight'))
                task.pmi_total_weight = total
                task.pmi_progress = (sum(c.pmi_progress * c.pmi_total_weight for c in children) / total) if total else 0.0
            else:
                task.pmi_total_weight = max(task.pmi_weight, 0.0)
                task.pmi_progress = task.pmi_percent

    @api.depends('pmi_end', 'pmi_base_end')
    def _compute_pmi_variance(self):
        for task in self:
            task.pmi_variance_days = (task.pmi_end - task.pmi_base_end).days if task.pmi_end and task.pmi_base_end else 0

    @api.constrains('pmi_start', 'pmi_end')
    def _check_pmi_dates(self):
        for task in self:
            if task.pmi_start and task.pmi_end and task.pmi_end < task.pmi_start:
                raise ValidationError(_("The planned finish of a task cannot be before its planned start."))

    @api.constrains('pmi_percent')
    def _check_pmi_percent(self):
        for task in self:
            if not 0.0 <= task.pmi_percent <= 100.0:
                raise ValidationError(_("% Complete must be between 0 and 100."))

    def write(self, vals):
        if vals.get('state') == '1_done' and 'pmi_percent' not in vals:
            vals = dict(vals, pmi_percent=100.0)
        return super().write(vals)
