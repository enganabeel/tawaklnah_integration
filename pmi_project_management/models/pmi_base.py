# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import AccessError

PMO_GROUP = 'pmi_project_management.group_pmi_pmo'


class PmiBase(models.AbstractModel):
    _name = 'pmi.base'
    _description = 'PMI Base'

    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, index=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', string='Currency', readonly=True)

    @api.depends(lambda self: ((self._rec_name,) if self._rec_name else ()) + (('code',) if 'code' in self._fields else ()))
    def _compute_display_name(self):
        for rec in self:
            value = rec[self._rec_name] if self._rec_name else False
            if isinstance(value, models.BaseModel):
                value = value.display_name
            name = value or ''
            code = rec.code if 'code' in rec._fields else False
            if code and code != 'New':
                name = '[%s] %s' % (code, name) if name else code
            rec.display_name = name

    def _pmi_check_pmo(self):
        """Approval actions are reserved for the PMO / portfolio managers."""
        if self.env.su:
            return
        if not self.env.user.has_group(PMO_GROUP):
            raise AccessError(_("Only members of the PMO group can perform this approval action."))
