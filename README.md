# CreatorIQ

CreatorIQ is a React and FastAPI creator analytics project. This workspace covers implementation through **Milestone 3**: authentication, creator/agency/marketing workspaces, role-scoped collaboration, social analytics, creator revenue tracking, notifications, scheduled CSV reports, and container deployment readiness.

The page in frontend/index.html is Vite's small HTML host. The application interface is implemented in React components under frontend/src/; frontend/src/styles.css provides their styling. Analytics use synced provider data; empty workspace states explain how to connect or share channels.

## Project paths

~~~text
Infosys Project/
├── .env                         Local settings and secret
├── requirements.txt             Root shortcut to backend/requirements.txt
├── backend/
│   ├── requirements.txt         Python API dependencies
│   ├── app/                      FastAPI app, routes, models, security
│   └── migrations/               Versioned Alembic database migrations
├── frontend/
│   ├── package.json              React/Vite dependencies and commands
│   ├── index.html                Vite host page (not the app UI)
│   └── src/                      React pages, components, styles
└── docs/                         Architecture, data model, and wireframes
~~~

The Python requirements are kept in backend/requirements.txt. The root requirements.txt includes that file so pip install -r requirements.txt also works when run from the project root.

## Run in Git Bash

Open the project folder in VS Code, then open two integrated **Git Bash** terminals. The commands below assume Windows Git Bash, as in the project screenshots.

### One-time setup

In the first terminal, go to the project root:

~~~bash
cd "/c/Users/Joyita Mukherjee/OneDrive/MyDoc/ChatGPT/Infosys Project"
~~~

The .env file is already present in this workspace. Keep its existing SECRET_KEY; do not replace it every time you run the app. If setting up a fresh copy, make .env from .env.example and replace the SECRET_KEY placeholder with a private value.

Create the root Python environment and install dependencies if setting up a fresh copy:

~~~bash
if [ ! -f .venv/Scripts/python.exe ]; then python -m venv .venv; fi
./.venv/Scripts/python.exe -m pip install -r requirements.txt
~~~

Install frontend packages from the frontend folder:

~~~bash
cd frontend
npm install
~~~

### Start the backend

In Terminal 1:

~~~bash
cd "/c/Users/Joyita Mukherjee/OneDrive/MyDoc/ChatGPT/Infosys Project/backend"
../.venv/Scripts/python.exe -m alembic upgrade head
../.venv/Scripts/python.exe -m uvicorn app.main:app --host localhost --port 8000 --reload
~~~

Keep Terminal 1 open while using the app.

### Start the frontend

In Terminal 2:

~~~bash
cd "/c/Users/Joyita Mukherjee/OneDrive/MyDoc/ChatGPT/Infosys Project/frontend"
npm run dev -- --host 127.0.0.1
~~~

Keep Terminal 2 open. Visit http://127.0.0.1:5173/login. Sign in with an account you registered earlier, or choose **Create an account**. API health is at http://localhost:8000/health; interactive API documentation is at http://localhost:8000/docs. The Vite dev server forwards `/api` requests to the backend at localhost:8000.

Each later run only needs the two **Start** command blocks. Stop either server with Ctrl+C in its terminal.

### If your .venv is inside backend/ instead

Use that existing environment rather than creating a second one:

~~~bash
cd "/c/Users/Joyita Mukherjee/OneDrive/MyDoc/ChatGPT/Infosys Project/backend"
./.venv/Scripts/python.exe -m pip install -r requirements.txt
./.venv/Scripts/python.exe -m alembic upgrade head
./.venv/Scripts/python.exe -m uvicorn app.main:app --host localhost --port 8000 --reload
~~~

If the install command says it cannot find the requirements file, check pwd and run it from the project root (-r requirements.txt) or from backend/ (-r requirements.txt). The file is not in frontend/.

## Run with Docker Compose

From the project root, with a valid .env file:

~~~bash
docker compose up --build
~~~

Compose runs PostgreSQL, applies the migration, and starts the API and frontend. Set a unique database password in `.env` before starting the stack. To inspect the Compose database in pgAdmin, connect to `127.0.0.1:5433` and open the database named by `POSTGRES_DB` (default `creatoriq`). This container database is separate from any PostgreSQL server already registered in pgAdmin.

## Connect social channels for live data

The project starts without social API credentials. Add a provider's credentials to the ignored root `.env` file to enable its **Connect** action in Settings. Never put OAuth secrets in `frontend/.env` or a `VITE_` variable.

1. In Google Cloud Console, create a project and enable **YouTube Data API v3**, **YouTube Analytics API**, and **YouTube Reporting API**. The Reporting API supplies the daily video-reach report used for thumbnail impressions and click-through rate.
2. Configure the OAuth consent screen as an External app. While the app is in Testing, add every Google account that needs to connect under **Google Auth Platform → Audience → Test users**. Testing permits up to 100 listed users and Google expires test authorizations after seven days.
3. Create an OAuth 2.0 Client ID with application type **Web application**.
4. Add this exact authorized redirect URI: `http://localhost:8000/api/integrations/youtube/callback`.
5. Put the client ID and secret in the project root `.env`:

~~~dotenv
YOUTUBE_CLIENT_ID=your-client-id.apps.googleusercontent.com
YOUTUBE_CLIENT_SECRET=your-client-secret
YOUTUBE_REDIRECT_URI=http://localhost:8000/api/integrations/youtube/callback
FRONTEND_URL=http://127.0.0.1:5173
VITE_API_BASE_URL=/api
~~~

Restart the FastAPI server, sign in, open **Settings → Connected channels**, connect the account, then choose **Sync now**. Each provider has a different developer-app setup and approval process; use the exact callback URI shown in Settings and in `.env.example`.

For accounts outside the test-user list, publish the OAuth app to **In production** in Google Auth Platform → Audience. Because CreatorIQ requests YouTube Analytics read access, Google may require OAuth verification before broad public use. An unverified published app can show a warning and is subject to Google's user cap. CreatorIQ does not contain a fixed testing channel ID. Each creator authorizes the Google account that owns the channel they want to connect.

The app requests read-only scopes. The existing YouTube Analytics read-only scope also authorizes the Reporting API, so enabling the service does not require a new OAuth scope. Its first reach report can take up to 48 hours after the first sync. Creator analytics require OAuth consent; there is no universal 32-character API key. OAuth access and refresh tokens are encrypted before storage. Keep `SECRET_KEY` stable after accounts have connected, because it also protects stored provider tokens. Disconnecting an account deletes its associated synchronized data.

Provider settings in `.env`:

- **YouTube:** `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, and `YOUTUBE_REDIRECT_URI`. Enable YouTube Data API v3, YouTube Analytics API, and YouTube Reporting API in Google Cloud. CreatorIQ supports 7-day, 30-day, 1-year, 2-year, and 5-year YouTube Analytics windows. Targeted analytics can lag by 48–72 hours; the first daily reach report can take up to 48 hours after its reporting job is created. Sync at least once every 30 days to keep long-range history available; inactive YouTube analytics are cleared after that window.
- **Instagram + Facebook Pages:** `META_APP_ID`, `META_APP_SECRET`, `META_REDIRECT_URI`, and optionally `META_GRAPH_VERSION`. The current connection discovers Facebook Pages you manage and linked Instagram Professional accounts. Enable the Meta permissions requested by the app; Meta App Review/Advanced Access may be required.
- **LinkedIn:** `LINKEDIN_CLIENT_ID`, `LINKEDIN_CLIENT_SECRET`, `LINKEDIN_REDIRECT_URI`, and optionally `LINKEDIN_API_VERSION`. OIDC provides member profile data; reading member posts requires LinkedIn's restricted Community Management permission. Set `LINKEDIN_READ_POSTS=true` only if LinkedIn has approved `r_member_social`. Lifetime member-post impressions, members reached, reactions, comments, and reshares also require approval for `r_member_postAnalytics`; only then set `LINKEDIN_READ_POST_ANALYTICS=true`. Reconnect the LinkedIn account after changing either permission so the new scope is granted. The integration leaves metrics blank when LinkedIn does not return them; profile sign-in alone cannot provide connections or post analytics.

LinkedIn, Instagram, and Facebook return current profile/post counters where their APIs allow. CreatorIQ stores those as dated counter snapshots and displays them separately from YouTube's date-range analytics; a single current counter is not represented as historical 30-day performance.

## Milestone 2 pages and data

- **Overview:** views, engagements, subscriber count, engagement rate, daily trend, video mix, and top videos.
- **Content analytics:** likes, comments, shares, watch time, average view percentage, observed video-length patterns, and hashtags found in video metadata.
- **Audience insights:** country and age/gender breakdowns when YouTube returns them, plus average watched percentage.
- **Growth & trends:** recent signal comparisons and a seven-day straight-line estimate when enough history exists.
- **Connected channels:** OAuth, account status, sync, disconnect, and import feedback for YouTube, Instagram, Facebook Pages, and LinkedIn.

Provider metrics remain distinct: YouTube's processed period analytics is shown separately from the latest counters returned by the other providers. Reach is represented by thumbnail impressions and click-through rate; those are not unique-person reach. YouTube does not return an exact count of unique viewers or people who watched an entire video, so CreatorIQ focuses on supported metrics such as average percentage watched. Shorts identification is shown as a duration proxy because the YouTube video API response does not include video orientation. Hashtag results are observational, not a claim of causation.

The implementation follows the [YouTube Analytics report query](https://developers.google.com/youtube/analytics/reference/reports/query), [metric definitions](https://developers.google.com/youtube/analytics/metrics), [channel report tables](https://developers.google.com/youtube/analytics/channel_reports), [Reporting API reach reports](https://developers.google.com/youtube/reporting/v1/reports/channel_reports), [report retrieval workflow](https://developers.google.com/youtube/reporting/v1/reports), [data freshness notes](https://developers.google.com/youtube/analytics/data_model), [Shorts duration guidance](https://support.google.com/youtube/answer/15424877?hl=en), and [YouTube API storage policies](https://developers.google.com/youtube/terms/developer-policies).

## Milestone 3: revenue, alerts, reports, and operations

- **Revenue:** creator workspaces can add, edit, delete, and mark expected income received. Marketing workspaces can track their own campaign income and view creator records only when the creator explicitly shares revenue permission. Financial records remain read-only across workspaces.
- **Notifications:** workspace-scoped in-app notifications support read/unread state, due-today and overdue payment alerts, and scheduled-report completion or failure notices.
- **Reports:** create content, creator revenue, or marketing campaign CSVs on demand. Owners and managers can set weekly or monthly report schedules, pause/resume them, run them early, and download report history. CSV data is limited to the active workspace and its existing creator-sharing permissions.
- **Retention:** generated CSVs are purged after 90 days; notification history is purged after 180 days.
- **Deployment readiness:** Docker Compose uses a production-built React bundle served by Nginx, same-origin API proxying, liveness/readiness checks, dependency health checks, and automatic Alembic migrations. The API starts the report and revenue-alert scheduler in its lifespan; keep a single API instance while this in-process scheduler is enabled.

CSV files are retained in the database for download and are not emailed. Schedules are based on the API process clock and recur weekly or monthly. No cloud provider is configured or deployed from this repository; cloud hosting, external monitoring, and multi-instance scheduler coordination remain operational follow-up work.

## Workspaces, roles, and creator sharing

Registration offers **Creator**, **Influencer agency**, and **Marketing team** workspaces. An account can own or join multiple workspaces; use the workspace selector to change which workspace the dashboard and API requests use. Platform administrators are assigned separately and manage accounts through **Platform users**.

- **Creators** own their social OAuth connections and synced channel data. The creator workspace owner can share analytics with a specific agency or marketing workspace and separately allow that team to sync. The creator can revoke access later.
- **Agencies and marketing teams** see only creator workspaces that have approved access. They cannot connect or disconnect a creator's channels. A team can sync shared data only when the creator granted sync permission and the active member is an owner or manager.
- Workspace membership roles are **owner**, **manager**, and **analyst**. Owners and managers can manage workspace access and permitted syncs; analysts have read-only access. Membership roles are separate from the user's account type.
- **Platform administrators** manage accounts but receive no blanket access to creator tokens or analytics.

Open **Team & access** to create an invitation. This local project does not send email: copy the one-time code and send it to the matching account owner through your usual channel. The invited person signs in with that email, switches to the correct workspace, and enters the code. A creator must approve a team's request before its data appears.

## Added workspace tools

- **Sponsorship collaborations:** agencies and marketing teams can send proposals to creator workspaces they can already access. Creators can accept or decline; the proposing team can move accepted work through in progress and completed. Proposal changes appear in in-app notifications.
- **Hashtag analysis:** search and compare observed tag counts, views, and engagement across synced content. These results show associations only.
- **Marketing revenue:** the dashboard separates workspace income from creator-approved shared revenue, grouped by currency.
- **Dark mode:** use the moon/sun control in the top bar; the preference is saved in this browser.
- **Password reset:** request a single-use reset link that expires in 30 minutes. Configure the optional `SMTP_*` values in the root `.env` to deliver email. For local development without SMTP, the API terminal prints the link. The endpoint uses the same response for known and unknown accounts.

After updating the project, apply the new migration before running a locally started API:

~~~bash
cd "/c/Users/Joyita Mukherjee/OneDrive/MyDoc/ChatGPT/Infosys Project/backend"
../.venv/Scripts/python.exe -m alembic upgrade head
~~~

Migrations `0004_workspaces_and_access` and `0005_invitation_recipient_workspace` add the workspace tables and bind creator shares to one named organization workspace. Existing social accounts are attached to per-user workspaces while their records are preserved. Revision `0012_remove_kpi_monitoring` drops KPI targets; revision `0013_marketing_revenue_sync` enables revenue sharing on already approved creator–marketing links. Run `alembic upgrade head` before starting the API after pulling this change.

## Prepare the deployment bundle

For local PostgreSQL/container checks, start the base stack from the project root with `docker compose up --build -d`. For public hosting without server administration, use the GitHub + Render + Vercel steps in your deployment guide. Keep one API instance while report scheduling and revenue alerts run inside the API process.

## Check or create an administrator

Register an account first. From Git Bash, check its role against the database configured in the project `.env`:

~~~bash
cd "/c/Users/Joyita Mukherjee/OneDrive/MyDoc/ChatGPT/Infosys Project/backend"
../.venv/Scripts/python.exe -m app.cli check-admin your-email@example.com
~~~

To check or promote an account in the Render database, paste the database's **External Database URL** into a hidden prompt. In Render, open the Postgres resource → **Connect** and copy its External URL. Keep the value private.

~~~bash
cd "/c/Users/Joyita Mukherjee/OneDrive/MyDoc/ChatGPT/Infosys Project/backend"
read -rsp "Paste Render External Database URL: " DATABASE_URL; printf '\n'
export DATABASE_URL
../.venv/Scripts/python.exe -m app.cli check-admin your-email@example.com
# If it prints creator, agency, or marketing, promote that registered account:
../.venv/Scripts/python.exe -m app.cli set-role your-email@example.com admin
unset DATABASE_URL
~~~

Sign out and back in to refresh the role. Administrators can then assign creator, agency, marketing, or admin account types from **Platform users**.

## Project documents

Read [the Milestone 2 workflow](docs/milestone-2-workflow.md), [Milestone 3 completion record](docs/milestone-3-workflow.md), [architecture](docs/architecture.md), [data model](docs/data-model.md), and [wireframes](docs/wireframes.md) for implementation detail.


cd "/c/Users/Joyita Mukherjee/OneDrive/MyDoc/ChatGPT/Infosys Project/backend"
../.venv/Scripts/python.exe -m alembic upgrade head
../.venv/Scripts/python.exe -m uvicorn app.main:app --host localhost --port 8000 --reload

cd "/c/Users/Joyita Mukherjee/OneDrive/MyDoc/ChatGPT/Infosys Project/frontend"
npm run dev -- --host 127.0.0.1
