# CreatorIQ data model

This design follows the architecture and scope in the project brief. Revisions 0001–0008 implement accounts, social analytics, workspace memberships, campaigns, and explicit creator sharing. Revision 0009 adds Milestone 3 revenue, notifications, scheduled reports, and generated exports. Revisions 0010–0011 add sponsorship/password-reset records and opt-in revenue sharing. Revision 0012 removes KPI monitoring and its saved targets.

## Milestone 1 relational schema

~~~mermaid
erDiagram
    USERS ||--o| CREATOR_PROFILES : owns
    USERS {
        int id PK
        string email UK
        string full_name
        string password_hash
        enum role
        bool is_active
        datetime created_at
        datetime updated_at
    }
    CREATOR_PROFILES {
        int id PK
        int user_id FK,UK
        string handle
        string niche
        text bio
        string timezone
    }
~~~

The users table stores authentication and an account type: creator, agency, marketing, or admin. Public registration can create the first three. Administrators are assigned by an administrator or the local backend CLI. Membership in workspaces is stored separately rather than inferred from this account type.

The creator_profiles table stores editable creator workspace information separately from the login identity. Its unique foreign key makes the relationship one user to zero or one creator profile. Deleting the user cascades to that profile.

Passwords are stored as Argon2 hashes. The database never stores submitted plaintext passwords.

## Workspace and collaboration records

| Entity | Relationship | Purpose | Example fields |
| --- | --- | --- | --- |
| workspaces | User 1 to many as owner | Creator, agency, and marketing data boundary | name, workspace type, owner |
| workspace_memberships | Workspace and user many to many | Team access and workspace-level permissions | owner, manager, analyst |
| workspace_access_grants | Creator workspace to recipient workspace | Explicit, revocable access to creator-owned analytics and optional finance data | view analytics, sync data, revenue permission, grantor |
| workspace_invitations | Workspace 1 to many | Hashed, one-time team/share/request codes with expiry | email, purpose, role, sync/revenue permissions, accepted time |

The creator workspace owns each connected social account. Agencies and marketing teams see an account only after a grant links its creator workspace to their workspace. Analytics-read, sync, and revenue permissions are distinct. Creators must explicitly enable revenue sharing; approved partner workspaces can read the creator records, but cannot edit them. A creator or recipient-workspace manager can revoke an accepted grant; the creator-owned account can only be disconnected from its creator workspace. A person can own a creator workspace and also join an organization workspace.

## Milestone 2 analytics records

These implemented tables form the Milestone 2 analytics data layer:

| Entity | Relationship | Purpose | Example fields |
| --- | --- | --- | --- |
| social_accounts | Workspace 1 to many; user records OAuth authorizer | Creator-owned platform identity and encrypted OAuth token references | workspace, user, platform, external account ID, scopes, token expiry, sync time |
| oauth_states | User and workspace 1 to many | Short-lived OAuth CSRF state tied to a creator workspace | random state, platform, workspace, expiry, consumed time |
| content_items | Social account 1 to many | A video, post, reel, or other content item | platform content ID, title, permalink, duration, hashtags/tags, publish time |
| content_metric_snapshots | Content item 1 to many | Period-labeled performance snapshots | range dates, views, likes, comments, shares, watch time, average watched percent |
| channel_metric_snapshots | Social account 1 to many | Dated channel-level time series | views, interactions, watch time, subscriber gains/losses and current count |
| audience_breakdown_snapshots | Social account 1 to many | Dated audience segments | country views or age/gender viewer percentage |
| sync_runs | Social account 1 to many | Traceable import status and errors | started/finished time, status, records imported, error summary |

The YouTube adapter stores 7- or 30-day per-video snapshots plus daily channel data for trends. Instagram and Facebook import available profile/content counters as dated current snapshots; LinkedIn profile data is imported, and member posts are conditional on restricted API access. `metric_basis` distinguishes `period` analytics from `counter` values so current lifetime counters do not get mistaken for a 30-day total. OAuth access and refresh tokens are encrypted with a key derived from the application secret and never sent to React. Provider-specific unsupported fields stay nullable or are shown as unavailable.

## Milestone 3 business records

| Entity | Relationship | Purpose | Example fields |
| --- | --- | --- | --- |
| revenue_records | Creator or marketing workspace 1 to many | Manually track expected and received income owned by that workspace | source, partner, campaign, amount, currency, due/received dates |
| notifications | User 1 to many; optionally scoped to a workspace | Private read/unread alerts | category, message, link, deduplication key, read time |
| scheduled_reports | Workspace 1 to many | Persist a weekly/monthly CSV schedule | report type, cadence, next/last run, active state |
| report_runs | Workspace 1 to many; optionally from a schedule | Store a generated CSV and its run state | file name, CSV content, report type, status, created time |
| sponsorship_deals | Partner workspace and creator workspace | Track a proposal and its shared status, deliverables, compensation, and target date | proposed, accepted, in progress, completed, declined, cancelled |
| password_reset_tokens | User 1 to many | Hashed, single-use reset tokens with a 30-minute expiry | token hash, expiry, used time |

Revenue records are readable in their owning workspace. Marketing workspaces with approved creator access also receive read-only creator revenue, grouped in the original currency; creators can revoke this from Team & access. Agency analytics grants do not expose revenue. Revision 0013 enables revenue sharing on existing approved creator–marketing links and pending marketing invitations. Sponsorship proposals can be created only for creator workspaces shared with the proposing agency or marketing workspace. Report source data is selected using the active workspace's existing access rules. Generated exports are removed after 90 days and notifications after 180 days. CSV output is stored in PostgreSQL/SQLite for download; it is not sent by email.

## Storage responsibilities in the brief's architecture

| Store | Intended responsibility | Milestone |
| --- | --- | --- |
| PostgreSQL | User, profile, permissions, social account metadata, content, analytics, revenue, notifications, schedules, and report history | Milestones 1–3 |
| MongoDB or a relational analytics store | Flexible content metadata and analytics snapshots | Later |
| Redis | Short-lived cache, job coordination, and real-time metric reads | Later |
| Object storage/data warehouse | Raw exports, reports, and aggregated historical analytics | Later |

For local runs, SQLite is the default and Alembic revisions 0001–0012 create the project schema. Revision 0004 backfills one workspace and owner membership per existing user, then attaches that user's existing social accounts and OAuth states; it preserves user and analytics records. Revision 0005 binds creator-share invitations to one organization workspace. Revision 0009 introduces the Milestone 3 tables; revision 0010 adds sponsorship collaborations and password-reset tokens; revision 0011 adds consent-based revenue sharing; revision 0012 drops saved KPI targets. Docker Compose uses PostgreSQL 16. Both use the same SQLAlchemy relational model.
