# ProFix Froid — Product brief v0.1

## Product boundary

ProFix Froid is an operations platform for a small professional refrigeration-maintenance operator. It supports the commercial service; it does not itself perform technical work, certify regulated inspections, or claim 24/7 coverage.

## Initial customer segment

- Butchers and meat retailers.
- Restaurants and fast-food operators.
- Bakeries and pastry shops.
- Grocery stores and small supermarkets.

The initial geography is one operating zone selected only after technician availability and prospect interviews are verified.

## Personas

| Persona | Goal | Access |
|---|---|---|
| Administrator | Own the account, users, configuration and oversight | Full API access |
| Operations manager | Manage customers, assets, contracts and work orders | Operational management |
| Technician partner | View assigned work, record diagnosis and close service reports | Assigned interventions and own technical report |

## Core workflows

1. Manager registers a customer.
2. Manager records the refrigeration assets at the customer site.
3. Manager creates a maintenance contract with a fee, date range and visit frequency.
4. Manager receives an intervention request and assigns a technician.
5. Technician progresses the work order through requested → scheduled → in progress → completed.
6. A completed work order requires diagnosis and work-performed notes. The system stores the status transition history.

## Business rules implemented

- A work order's equipment must belong to the same customer as the work order.
- Only active users with the technician role can receive an assignment.
- A technician sees only work orders assigned to their account.
- A technician may only edit diagnosis, work performed and amount on their assigned work order.
- A work order cannot skip an allowed status transition.
- Completed status requires a diagnosis and a work-performed report.
- On completion, the linked equipment's last-maintenance timestamp is updated.
- Contract end date cannot precede contract start date.
- Customer and equipment records are not hard-deleted through the API; customer deactivation is supported.

## Commercial assumptions — not validated

- Monthly subscription revenue is the core recurring revenue source.
- Repair labor and replacement parts are quoted and billed separately.
- The first pilot should focus on a dense local area with two qualified technical partners.
- The exact offer price, response windows, included visits and guarantees must be set from local technician quotes and paid pilot behavior, not assumed from the example prices in the market study.

## Out of scope for v0.1

Customer portal, WhatsApp/SMS/email provider integration, payments, online invoice compliance workflow, PDF work reports, technician GPS, inventory/purchasing, recurring scheduled jobs, contract-asset mapping, multi-branch SaaS tenancy, AI-based failure prediction and mobile application.
