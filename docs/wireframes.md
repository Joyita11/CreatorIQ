# CreatorIQ wireframes and current screens

These low-fidelity layouts describe the Milestone 1 foundation and Milestone 2 analytics screens. The responsive sidebar collapses to icon navigation; tables become compact lists or scrollable, and forms stack vertically on narrow screens.

## Sign in and create account

~~~text
┌────────────────────────── CreatorIQ ───────────────────────────┐
│  Brand / creator value story      │ Welcome back               │
│  Make every piece of content      │ Email address               │
│  count.                           │ [_________________________] │
│  ✓ One creator workspace          │ Password                    │
│  ✓ Clear performance insights     │ [_________________________] │
│                                   │ [             Sign in →   ] │
│                                   │ Create an account           │
└───────────────────────────────────┴─────────────────────────────┘
~~~

Registration collects a name, email address, password, and initial workspace type (creator, agency, or marketing). Each account can later create or join other workspaces.

## Authenticated application shell

~~~text
┌───────────────┬─────────────────────────────────────────────────┐
│ CreatorIQ     │ Creator workspace / Current page     Account   │
│ Workspace     ├─────────────────────────────────────────────────┤
│ Switch space  │                                                 │
│ Overview      │                                                 │
│ Content       │             Current page content               │
│ Audience      │                                                 │
│ Growth/trends │                                                 │
│ Team & access │                                                 │
│ Revenue*      │                                                 │
│ Reports*      │                                                 │
│ Channels      │                                                 │
│ YouTube       │                                                 │
│ Settings      │                                                 │
│ Sign out      │                                                 │
└───────────────┴─────────────────────────────────────────────────┘
~~~

Revenue and reports remain for a later milestone. YouTube, Instagram, Facebook Pages, and LinkedIn can be connected from Settings.

## Creator overview

~~~text
┌─────────────────────────────────────────────────────────────────┐
│ Creator overview                         Last 7 / 30 days      │
│ Connect a social account / show last sync                          │
│ [Views] [Engagements] [Subscribers] [Engagement rate]           │
│ ┌────────────────────────────┐ ┌──────────────────────────────┐ │
│ │ Daily views & engagement   │ │ Video duration mix           │ │
│ │ Area chart                 │ │ Duration proxy chart         │ │
│ └────────────────────────────┘ └──────────────────────────────┘ │
│ Top videos: views, likes, comments, shares, published date      │
└─────────────────────────────────────────────────────────────────┘
~~~

## Milestone 2 analytics pages

- **Content analytics:** period metrics, top videos, engagement breakdown, hashtag observations, and unavailable-metric explanations.
- **Audience insights:** country views, age/gender viewer percentages, supported channel audience counts, and YouTube watch-time behavior.
- **Growth & trends:** seven-day comparisons, daily views, a directional one-week forecast, and channel hashtag signals.

## Milestone 3 workspace tools

- **Revenue (creator workspace):** currency selector, received/expected/overdue summary, six-month income chart, add-record form, payment list, mark-received/delete actions, and CSV export.
- **Reports:** on-demand content/revenue/campaign CSV, weekly or monthly schedule controls, run-now/pause/delete actions, and generated-file history.
- **Notifications:** unread badge, due/overdue revenue alerts, scheduled-report status, links to relevant pages, and mark-one/read-all actions.
- **Settings → Connected accounts:** provider OAuth state, sync action, disconnect, provider setup instructions, and sync feedback.
- **Connection state:** empty states guide the creator to connect an account; analytics pages use provider data rather than prefilled sample figures.

## Team collaboration and platform access

- **Team & access:** invite teammates as managers or read-only analysts, share creator analytics with a named organization workspace, request creator access, accept invitations, review grants, and revoke access.
- **Connected channels:** only creator-workspace managers connect or disconnect channels. An organization can sync a shared channel only if the creator separately allows it.
- **Platform users (admin only):** account type administration; this does not expose creator tokens or override workspace grants.

## Settings and user access

- **Settings:** creator name, email (read-only), handle, niche, bio, time zone, Save changes, and connected channels.

## Navigation flow

~~~mermaid
flowchart TD
    Login[Sign in] --> Overview[Creator overview]
    Register[Create account] --> Overview
    Overview --> Content[Content analytics]
    Overview --> Audience[Audience insights]
    Overview --> Growth[Growth and trends]
    Overview --> Settings[Creator settings]
    Settings -->|Connect provider| OAuth[Provider consent]
    OAuth -->|Callback and sync| Overview
    Overview -->|admin role| Members[User access]
    Members --> Overview
~~~
