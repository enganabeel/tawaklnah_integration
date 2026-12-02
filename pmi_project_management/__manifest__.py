# -*- coding: utf-8 -*-
{
    'name': 'Project Management (PMI) - Full Project Life Cycle',
    'name_ar': 'إدارة المشاريع (PMI) - دورة حياة المشروع الكاملة',
    'summary': 'Portfolio, program and project management based on PMI / PMBOK: initiating, planning, executing, '
               'monitoring & controlling and closing - for Odoo 18 Community.',
    'description': """
Professional project management for Odoo 18 Community, built on top of the standard Project app and aligned with the
PMI (PMBOK) methodology:

* Portfolio > Program > Initiative > Project structure
* Initiating: project requests (business case), project charter, stakeholder register (power/interest), assumptions & constraints, objectives
* Procurement: RFI / RFQ / RFP, proposals evaluation, contracts, payment certificates
* Planning: requirements traceability, deliverables (WBS), milestones, performance baselines, cost plan, risk register (5x5), quality plan, communication plan, team
* Executing: tasks with WBS, issue log, change control (CCB), meetings & action items, actual costs
* Monitoring & controlling: RAG status reports, earned value management (PV, EV, AC, CPI, SPI, EAC...), phase gates, EVM history, risk matrix, dashboard, Gantt
* Closing: closure report with checklist, lessons learned
""",
    'category': 'Services/Project',
    'version': '18.0.1.0.0',
    'author': 'Claude',
    'license': 'LGPL-3',
    'depends': ['base', 'mail', 'hr', 'project'],
    'data': [
        'security/pmi_security.xml',
        'security/ir.model.access.csv',
        'security/pmi_rules.xml',
        'data/sequences.xml',
        'views/pmi_views.xml',
        'views/project_views.xml',
        'views/special_views.xml',
        'views/menus.xml',
        'report/pmi_reports.xml',
    ],
    'demo': ['demo/pmi_demo.xml'],
    'assets': {
        'web.assets_backend': [
            'pmi_project_management/static/src/dashboard/dashboard.js',
            'pmi_project_management/static/src/dashboard/dashboard.xml',
            'pmi_project_management/static/src/gantt/gantt.js',
            'pmi_project_management/static/src/gantt/gantt.xml',
            'pmi_project_management/static/src/pmi.scss',
        ],
    },
    'post_init_hook': 'post_init_hook',
    'application': True,
    'installable': True,
}
