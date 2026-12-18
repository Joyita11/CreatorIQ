# Milestone 3 — Revenue, alerts, reports, and operations

## Objective

Extend the Milestone 2 creator analytics product with basic financial tracking, timely in-app alerts, repeatable exports, and a more reliable local deployment. All new records follow the selected workspace and existing authorization rules.

## Delivered

### Revenue tracking

- Creator workspace owners and managers can record expected or received income from brand partnerships, platform ads, affiliate links, subscriptions, and other sources.
- A revenue record stores its description, partner/campaign label, amount, currency, due date, and received date. It does not store bank or payment-card data.
- The Revenue page provides received, expected, and overdue totals, six-month received-income chart, currency filter, record list, mark-as-received action, and CSV export.
- Revenue stays private unless the creator explicitly enables revenue sharing for a named partner workspace. Shared financial records are read-only on the marketing side.

### Notifications and alerts

- The workspace notification center shows unread/read state, a badge count, and links to the relevant Revenue or Reports page.
- A lightweight API background loop creates due-today and overdue payment alerts, and scheduled-report ready/failed notices.
- Notification rows are private to the recipient account and active workspace. Alerts are deduplicated, and old notification history is purged after 180 days.

### Reports and exports

- Members can export content performance; creator workspaces can export revenue; marketing workspaces can export campaign summaries.
- Exports are CSV files. Owners and managers can create weekly or monthly schedules, pause/resume or delete them, and run them early. Workspace members can download generated files from the history list.
- Scheduled outputs are retained for 90 days in workspace-scoped database rows. The application does not send reports by email.

### Deployment and health

- Docker Compose builds the React app once and serves the static bundle through Nginx, which proxies `/api` to FastAPI on the same origin.
- Docker health checks cover PostgreSQL, API database readiness, and the web server. `/health` is a liveness endpoint; `/health/ready` checks the API database connection.
- Alembic revision `0009_milestone_3` adds revenue, notification, scheduled-report, and report-run tables.
- The API lifespan runs scheduled report and revenue alert processing. Run a single API instance while this in-process scheduler is active.

## API additions

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET/POST | `/api/revenue` | Creator workspace member / owner or manager | Read and create income records |
| PATCH/DELETE | `/api/revenue/{id}` | Creator workspace owner or manager | Update or remove a record |
| GET | `/api/notifications` | Signed-in workspace member | Read current workspace notices |
| PATCH | `/api/notifications/{id}/read` | Notice recipient | Mark one notice as read |
| PATCH | `/api/notifications/read-all` | Signed-in workspace member | Mark visible notices as read |
| GET | `/api/reports/types`, `/api/reports/schedules`, `/api/reports/runs` | Workspace member | List allowed report types, schedules, and generated files |
| POST/PATCH/DELETE | `/api/reports/schedules` | Workspace owner or manager | Create and manage recurring exports |
| POST | `/api/reports/runs` | Workspace member | Generate a CSV immediately |
| GET | `/api/reports/runs/{id}/download` | Active workspace member | Download a generated CSV |
| PATCH | `/api/workspaces/current/access/{grant_id}` | Creator workspace owner | Enable/revoke a partner's revenue visibility |
| GET | `/health/ready` | Public | Check database readiness |

## Current boundaries

- Revenue records are manually entered; payment providers, invoices, tax calculation, and accounting reconciliation are not connected.
- Notification delivery is in-app only. Email, push, and SMS delivery are not configured.
- CSV is the supported export format. PDF and spreadsheet styling are not included.
- The Compose stack is a deployment-ready local container setup, not a cloud deployment. TLS termination, cloud secrets, external monitoring, backups, and distributed scheduler leadership must be supplied by a hosting environment.
- Numeric service-level objectives and a multi-instance load test remain future work.

## Acceptance checklist

- [x] Workspace-scoped creator revenue records and summary charts.
- [x] Due and overdue payment alerts plus report-completion notifications.
- [x] Read/unread notification center with role/workspace-aware navigation.
- [x] On-demand CSV exports and persistent weekly/monthly report schedules.
- [x] Workspace-scoped report history, downloads, and retention limits.
- [x] API liveness/readiness endpoints and Compose health checks.
- [x] Static frontend container and same-origin API proxy.
- [x] Versioned schema migration and updated local deployment notes.

## Additional workspace features

- Sponsorship proposals connect a creator workspace to an agency or marketing workspace only when the creator has already shared access. Creator owners/managers accept or decline; partner owners/managers move accepted work through active and completed states.
- Marketing workspaces can track their own revenue records and include them in revenue exports. Their records are isolated from creator workspace finances.
- Supported social connectors are YouTube, Meta (Instagram/Facebook), and LinkedIn. X/Twitter is not included because this project has no X API connector.
- Alembic revision `0012_remove_kpi_monitoring` removes KPI monitoring and its saved targets.
- Password reset uses an expiring, hashed, single-use token. SMTP can deliver the email; local development logs the link in the API terminal.
- Dashboard theme preference is stored per browser, and hashtag analysis is available as a searchable view using synced post data.
