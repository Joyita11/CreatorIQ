# Milestone 2 — Content analytics and social integration

## Scope delivered

Milestone 2 adds provider integrations and analytics workflows on top of the React/FastAPI application from Milestone 1. The app supports YouTube, Instagram Professional accounts, Facebook Pages, and LinkedIn. Since the APIs return different levels of historical/private metrics, the app labels metric basis instead of merging incompatible counters.

| Brief requirement | Project implementation |
| --- | --- |
| Connect social APIs through FastAPI | YouTube OAuth 2.0, Meta Login for Instagram/Facebook, and LinkedIn OIDC; encrypted tokens, disconnect, and manual sync routes |
| Support creators working independently or with agencies/marketing teams | Creator-owned workspaces, organization portfolios, workspace membership roles, creator-approved analytics grants, and separate sync permission |
| Fetch creator analytics | YouTube Analytics API daily and per-video reports; Instagram/Facebook counters and LinkedIn profile data where available |
| Multi-platform data management | Generic `social_accounts`, `content_items`, metric snapshots, and audience snapshots include a platform/account key; dated current counters are separated from YouTube period analytics |
| Content performance and engagement | Daily views, likes, comments, shares, estimated watch minutes, average duration and average percentage watched; per-video report over a selected 7- or 30-day window |
| Audience analytics | Country views and age/gender viewer percentages, when the provider returns those rows |
| Content type and hashtag patterns | Compare duration groups as an explicitly labeled Shorts candidate proxy; extract hashtags from titles/descriptions and compare observed post metrics |
| Growth and trends | Compare the latest seven days to the prior seven where present; use a transparent straight-line seven-day estimate after at least seven daily points |
| Data organization | Alembic revisions 0002–0003 add social analytics; revisions 0004–0005 add workspaces, memberships, invitations, access grants, attach existing accounts, and bind creator shares to one recipient workspace |

## Local setup

The app can run without provider credentials, but live social metrics remain empty until a provider is configured. Use the Bash startup steps in the root [README](../README.md). Add credentials only for the providers you intend to connect:

1. Create the provider developer app and enable its APIs/products/scopes.
2. Register the exact provider callback shown in Settings or `.env.example`.
3. Add provider client credentials to the project root `.env`. Keep client secrets out of frontend variables and source control.
4. Restart the backend, sign into CreatorIQ, and open Settings → Connected channels.
5. Use a creator workspace to authorize its social accounts and press Sync now. An agency/marketing workspace sees data only after the creator explicitly shares it.

## Account and workspace permissions

The signed-in account type (creator, agency, marketing, or platform admin) is separate from workspace membership. One person can own a creator workspace and also belong to an agency/marketing workspace. Creator OAuth accounts remain attached to the creator workspace. Workspace owners/managers administer team membership; analysts have read-only access. Creator-to-organization sharing requires an invitation acceptance and can separately permit sync. Platform admin status does not grant blanket analytics or token access.

The local project does not send invitations by email. A workspace owner or manager copies the one-time invitation code and delivers it to the matching account. The recipient signs in using that invited email and accepts the code from the appropriate active workspace.

YouTube uses its Analytics API period reports. Instagram/Facebook use the Meta Graph API and Facebook Login; the Instagram account must be Professional and linked to a Page for this integration. LinkedIn OIDC connects a member profile; post reading requires restricted Community Management access and is disabled unless explicitly enabled. Provider review, test-user eligibility, scopes, rate limits, and API access may be required.

YouTube's first sync fetches up to the 100 newest uploads and up to 30 days of daily and per-video analytics. Other connectors fetch recent content/profile counters when those APIs and granted permissions allow it. Those values are current counters at sync time, not historical totals for the selected 7- or 30-day window. The YouTube Analytics API may lag by 48–72 hours.

## Metrics and formulas

- **Engagements** = likes + comments + shares.
- **Engagement rate by subscribers** = engagements ÷ latest subscriber count × 100. It is a period total divided by the current channel audience size; this is not a unique-viewer conversion rate.
- **Engagement rate by views** = engagements ÷ views × 100.
- **Audience country share** = views from the country ÷ all country-report views returned for the account and range.
- **Age/gender share** uses YouTube's `viewerPercentage` report values.
- **Average watched** is YouTube's `averageViewPercentage`; it is not the percentage of viewers who watched to the final frame.
- **Seven-day estimate** is a least-squares straight-line projection from daily views and net subscriber changes. It is directional and does not model seasonality or external events.
- **Hashtag performance** is aggregated from hashtags in titles/descriptions. It is observational and does not establish that a hashtag caused views.

## Provider boundaries

The current YouTube Analytics query returns `Unknown identifier (uniques)`, so unique-viewer counts are not available through this integration. Thumbnail impressions and click-through rate come from the YouTube Reporting API's `channel_reach_basic_a1` daily report, which must be enabled in Google Cloud and may take up to 48 hours to produce its first report. Reach here means thumbnail impressions, not a distinct count of people reached. YouTube does not provide an exact count of people who watched a video to the final frame; CreatorIQ shows average view percentage as a clearly labeled proxy, not a completion count. The Studio "when viewers are online" chart remains unavailable. YouTube API video metadata also does not provide orientation; videos at or below three minutes are shown as short-form candidates rather than confirmed Shorts.

Age/gender and country reports can be omitted or thresholded by YouTube. Empty responses stay empty. The API metrics reflect processed YouTube Analytics data and can differ from near-real-time Studio counters.

Disconnect removes an account's synchronized records. Each provider's retention and platform policies must be observed when deploying the project; configure and review the relevant developer apps and permissions before a public release.
