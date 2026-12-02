# Project Management (PMI) — إدارة المشاريع وفق منهجية PMI  (Odoo 18 Community)

A complete project-management add-on built on top of the standard **Project** app and aligned with **PMI / PMBOK**.
إضافة متكاملة لإدارة دورة حياة المشروع بالكامل فوق تطبيق المشاريع القياسي، متوافقة مع منهجية PMI.

## Install / التثبيت
1. Copy the `pmi_project_management` folder into your Odoo 18 addons path (or upload it to your custom addons).
2. Restart Odoo, activate developer mode, **Apps ▸ Update Apps List**.
3. Install **Project Management (PMI)**. Dependencies: `base`, `mail`, `hr`, `project` (all Community).
4. For the Arabic UI activate the Arabic language (translations ship in `i18n/ar.po`).
5. Add users to *Project Management (PMI)* groups: **Team Member**, **Project Manager**, **PMO / Portfolio Manager** (approvals).

Existing projects are kept: they are marked as *Executing* automatically on installation.

## What is included
| Process group | Models / features |
|---|---|
| Strategy | Portfolio, Program, Initiative |
| 1. Initiating | Project request (business case) → project, Charter, Stakeholder register (power/interest), Assumptions & constraints, Objectives |
| Procurement | RFI / RFQ / RFP, proposal scoring, award → contract, Contracts, Payment certificates (retention + tax) |
| 2. Planning | Requirements traceability, Deliverables (acceptance), Milestones, Performance baselines, Cost plan, Risk register (5×5), Quality checks, Communication plan, Team & resources, WBS & schedule on tasks |
| 3. Executing | Tasks (WBS roll-up), Issue log, Change control (CCB), Meetings & action items, Actual costs |
| 4. Monitoring & controlling | RAG status reports (PDF), Earned value (PV, EV, AC, CPI, SPI, EAC, ETC, VAC, TCPI), EVM history, Phase gates with checklists, Risk matrix, Dashboard, Gantt timeline (drag to reschedule) |
| 5. Closing | Closure report with checklist (closes the project), Lessons learned |

Business rules: a project cannot leave *Initiating* without an approved charter; each phase needs its gate approved; gate approval needs all
required criteria; closure needs its checklist; approvals (request, charter, gate, change, contract, payment, closure) are reserved to the PMO group;
approved changes raise the budget (BAC); approved payment certificates create confirmed cost entries.

A daily scheduled action refreshes project health and stores EVM snapshots.
