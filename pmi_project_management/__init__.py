from . import models


def post_init_hook(env):
    """Projects that existed before the module was installed are considered already running."""
    Project = env['project.project'].with_context(active_test=False)
    existing = Project.search([('pmi_gate_ids', '=', False)])
    if existing:
        existing.write({'pmi_phase': 'executing'})
        existing._pmi_create_gates()
        env['pmi.gate'].search([('project_id', 'in', existing.ids), ('phase', 'in', ('initiating', 'planning'))]).write(
            {'state': 'approved'})
