# CreatorIQ architecture

## Milestones 1–3 implementation

Milestone 1 establishes the React app, FastAPI service, authentication, role checks, creator profile, and dashboard shell. Milestone 2 adds social connections, persisted analytics, and role-scoped collaboration. Milestone 3 adds private creator revenue, workspace notifications, scheduled CSV reports, and container health checks.

```mermaid
flowchart LR
    Browser[React + Vite] -->|JWT + selected workspace| API[FastAPI]
    API --> Auth[JWT auth and role checks]
    API --> OAuth[Provider OAuth]
    OAuth -->|read-only scope| YT[YouTube Data API v3]
    OAuth -->|analytics scope| YA[YouTube Analytics API]
    OAuth -->|bulk reach reports| YR[YouTube Reporting API]
    OAuth --> META[Meta Graph API: Instagram + Facebook]
    OAuth --> LI[LinkedIn OIDC / Posts API]
    YT -->|channel and upload metadata| API
    YA -->|daily, video, country, demographics reports| API
    YR -->|daily impressions and CTR CSV reports| API
    META -->|account and content counters| API
    LI -->|member profile; posts if permitted| API
    API -->|encrypted tokens and snapshots| DB[(SQLite locally / PostgreSQL in Compose)]
    API --> Analytics[Analytics aggregation and forecast]
    Analytics --> Browser
    API --> Revenue[Creator revenue records]
    API --> Notice[Workspace notifications]
    API --> Schedules[Report scheduler]
    Schedules --> Exports[Workspace-scoped CSV report history]
    Exports --> Browser
    Health[Readiness check] --> DB
```

YouTube integration lives in `backend/app/routers/integrations.py`; Meta and LinkedIn live in `backend/app/routers/multiplatform.py`. The data model is provider-neutral where practical; each social account and content item has an explicit platform and provider ID. `analytics_service.py` computes YouTube period summaries plus a separate latest-counter view for other providers.

## Data model and security

| Table | Role |
| --- | --- |
| `users`, `creator_profiles` | Sign-in, roles, and editable creator workspace profile |
| `workspaces`, `workspace_memberships` | Creator/agency/marketing workspaces and owner/manager/analyst memberships |
| `workspace_access_grants`, `workspace_invitations` | Explicit, revocable creator analytics/sync grants and one-time collaboration invitations |
| `social_accounts` | Platform channel identity, granted scopes, sync timestamp, encrypted access and refresh tokens |
| `oauth_states` | Single-use, expiring OAuth CSRF protection |
| `content_items` | Recent uploaded video metadata, URLs, duration, descriptions and API tags |
| `channel_metric_snapshots` | Daily period metrics or current profile counters, labeled by metric basis |
| `content_metric_snapshots` | Selected-period metrics or dated current counters per content item |
| `audience_breakdown_snapshots` | Country and demographic breakdowns, and daily per-video reach metrics |
| `sync_runs` | Per-channel import status, count and provider error summary |
| `revenue_records` | Creator-workspace income records and due/received dates |
| `notifications` | User-scoped read state for workspace alerts and report completion |
| `scheduled_reports` | Weekly/monthly workspace report configuration |
| `report_runs` | Generated CSV content, status, and workspace-scoped download history |

Passwords use Argon2 hashes and application sessions use signed JWT bearer tokens. Provider tokens use Fernet encryption derived from the application's private `SECRET_KEY`. The React app only receives channel labels and sync status, never provider tokens. SQLite foreign-key enforcement is enabled for local account deletion cascades; PostgreSQL enforces the same foreign keys.

The account role identifies a creator, agency, marketing user, or platform administrator. Workspace membership is separate, so one person can belong to several workspaces. Analytics and integration endpoints verify the active workspace from `X-Workspace-ID` against the signed-in user's memberships. Creators retain ownership of OAuth connections. An agency or marketing workspace can view only creator data explicitly shared with it; sync access is a separate permission, and platform administrator status does not bypass creator data grants.

## Analytics rules and provider limits

- Engagements and rates in the selected date range use YouTube period reports only; latest counters from other platforms are not added to that total.
- The follower-based rate is period engagements divided by the latest available subscriber count; a separate views-based rate uses period engagements divided by period views.
- The forecasting UI requires at least seven processed dates and labels the result a linear-trend estimate.
- The app uses real provider rows only. Empty provider responses remain empty, and unsupported metrics are marked unavailable.
- YouTube's Analytics API is commonly delayed 48–72 hours. Demographic/geographic data may be omitted below provider thresholds.
- The attempted YouTube Analytics `uniques` query returns `Unknown identifier (uniques)` for this integration, so unique-viewer counts are marked unavailable. Thumbnail impressions and click-through rate come from the YouTube Reporting API reach report. These impressions are exposure counts, not unique-person reach. The creator-studio audience-online chart and an exact full-watch completion count remain unavailable; average view percentage is shown as a distinct watch-depth metric.
- The under-three-minute content grouping is only a short-form candidate proxy because the YouTube API response does not include orientation.
- Metric basis distinguishes current platform counters from date-range totals. Disconnect deletes account-associated records.

## API surface

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/health` | Public | Service health |
| POST | `/api/auth/register` | Public | Create a creator, agency, or marketing account and its first workspace |
| POST | `/api/auth/login` | Public | Issue a bearer token |
| GET | `/api/auth/me` | Signed in | Read current account |
| GET | `/api/workspaces` | Signed in | List workspaces the user belongs to |
| POST | `/api/workspaces` | Signed in | Create a creator, agency, or marketing workspace |
| GET | `/api/workspaces/current/access` | Workspace member | Read team membership and creator sharing |
| GET | `/api/workspaces/current/invitation-targets?email=...` | Creator workspace owner | Find the invited user's agency/marketing workspaces to bind a creator share |
| POST | `/api/workspaces/current/invitations` | Workspace manager | Invite teammates, share analytics, or request creator access |
| POST | `/api/workspaces/invitations/accept` | Signed in | Accept a one-time invitation in the selected workspace |
| DELETE | `/api/workspaces/current/access/{id}` | Creator owner or recipient manager | Revoke a workspace data grant |
| DELETE | `/api/workspaces/current/members/{id}` | Workspace manager | Remove a workspace member |
| PATCH | `/api/workspaces/current/members/{id}/role` | Workspace manager/owner | Change a member's workspace role |
| GET/PATCH | `/api/users/me` | Signed in | Read or update profile |
| GET | `/api/dashboard/overview?days=30` | Signed in | Read the live analytics dashboard payload |
| GET | `/api/analytics/overview?days=30` | Signed in | Content, audience, hashtag, and growth data |
| GET | `/api/integrations/status` | Signed in | Read connected accounts and OAuth setup state |
| POST | `/api/integrations/youtube/connect-url` | Creator workspace manager | Create OAuth state and return Google consent URL |
| GET | `/api/integrations/youtube/callback` | OAuth callback | Validate state and store encrypted channel tokens |
| POST | `/api/integrations/youtube/{id}/sync?days=30` | Signed in | Import channel, content, daily, and audience reports |
| DELETE | `/api/integrations/youtube/{id}` | Signed in | Disconnect and delete synchronized account records |
| POST | `/api/integrations/meta/connect-url` | Signed in | Connect Facebook Pages and linked Instagram Professional accounts |
| POST | `/api/integrations/linkedin/connect-url` | Signed in | Begin LinkedIn OAuth/OpenID Connect |
| POST/DELETE | `/api/integrations/accounts/{id}/sync` or `/api/integrations/accounts/{id}` | Signed in | Sync or disconnect Meta and LinkedIn accounts |
| GET/POST/PATCH/DELETE | `/api/revenue` and `/api/revenue/{id}` | Creator or marketing workspace member/manager | Track own income; read creator revenue only with creator permission |
| GET/POST/PATCH | `/api/collaborations` and `/api/collaborations/{id}` | Shared agency/marketing and creator workspace managers | Propose sponsorships and move them through creator acceptance and delivery |
| POST | `/api/auth/forgot-password`, `/api/auth/reset-password` | Public, generic response | Email or locally log a short-lived reset link; reset tokens are hashed and single-use |
| GET/PATCH | `/api/notifications` and `/api/notifications/{id}/read` | Signed-in workspace member | Read and clear in-app alerts |
| GET/POST/PATCH/DELETE | `/api/reports/schedules` | Workspace member/manager | Schedule workspace-scoped CSV reports |
| POST/GET | `/api/reports/runs` and `/api/reports/runs/{id}/download` | Workspace member | Generate and download report files |
| GET | `/health/ready` | Public | Check database readiness |
| GET | `/api/admin/users` | Administrator | List CreatorIQ accounts |
| PATCH | `/api/admin/users/{id}/role` | Administrator | Change an account type |
| DELETE | `/api/admin/users/{id}` | Administrator | Delete an account and its owned data; blocks self-deletion and removing the last administrator |

## Local and deployment setup

- Local development uses Vite on port 5173 and FastAPI on port 8000. Compose serves the built React app from Nginx and proxies `/api` to FastAPI on the same origin.
- SQLite is the no-container local default; PostgreSQL 16 is used by Docker Compose.
- Alembic revisions 0002–0008 add analytics, workspace access, and campaign records; revision 0009 adds revenue, notifications, scheduled reports, and report history; revision 0010 adds sponsorships and password-reset tokens; revision 0011 adds creator-approved revenue sharing; revision 0012 removes KPI monitoring and its saved targets; revision 0013 enables revenue sharing on existing approved marketing links.
- Provider OAuth setup and Bash run commands are in the root [README](../README.md).
- Docker Compose health checks cover PostgreSQL, API database readiness, and the Nginx frontend.
- The report and payment-alert loop runs inside the API lifespan. Keep one API instance unless scheduling moves to a dedicated singleton worker.
- Generated CSVs are purged after 90 days and notification history after 180 days. Cloud hosting, TLS termination, backups, and external monitoring remain hosting-environment responsibilities.
