# Milestone 1: project setup, design, and core dashboard

## Scope

Weeks 1–2 establish the product shell and core creator flow described in the project brief.

### Included

- React/Vite frontend and FastAPI backend scaffold.
- Account registration and sign-in with signed bearer tokens.
- Creator, agency, marketing, and admin account types, with separate workspace membership and server-side access checks.
- Editable creator profile and initial PostgreSQL-compatible schema.
- Versioned Alembic baseline migration.
- Responsive overview with summary cards, engagement trend, platform comparison, and top content.
- Local developer setup and Docker Compose deployment configuration.
- Architecture, database design, screen wireframes, and screen-flow notes.

### Screen map

| Screen | Main content | Primary action |
| --- | --- | --- |
| Sign in | Email and password | Sign in |
| Create account | Name, email, password, workspace type | Create a creator, agency, or marketing workspace |
| Overview | KPI cards, trend chart, platform chart, content table | Review performance |
| Settings | Creator handle, niche, bio, time zone | Save profile |
| User access | Member list and role selector | Assign member role (admin only) |

## Role policy

| Account type | Workspace behavior |
| --- | --- |
| Creator | Owns creator workspace, profile, connections, and overview |
| Agency | Sees creator analytics only after their workspace shares access |
| Marketing | Sees creator analytics only after their workspace shares access |
| Admin | Manages platform accounts; creator analytics still require explicit sharing |

Public registration can create creator, agency, or marketing workspaces. Initial administrators are promoted from the backend CLI after registration. Workspace memberships (owner, manager, analyst) are separate from account type. Authorization is enforced in the API as well as the UI.

## Milestone 1 acceptance checklist

- [x] Project structure, architecture, and dashboard workflow documented.
- [x] Initial domain data model and responsive screen wireframes documented.
- [x] React and FastAPI application entry points created.
- [x] User and creator profile schema with an initial migration.
- [x] Registration, login, authenticated profile routes, and role checks.
- [x] Creator dashboard shell and chart components.
- [x] Sample data labeled in the dashboard until platform APIs are connected.
- [x] Local run instructions and Compose setup provided.

## Requirement-to-deliverable map

| Project brief requirement | Milestone 1 deliverable |
| --- | --- |
| Define project objectives and analytics workflows | This scope and the documented navigation flow |
| Design dashboard architecture and database schema | architecture.md and data-model.md |
| Create UI wireframes and dashboard workflow planning | wireframes.md and this workflow |
| Set up React frontend and FastAPI backend | frontend/src and backend/app |
| Implement authentication and role-based access | registration, login, protected routes, admin role guard |
| Build creator dashboard UI | overview, settings, responsive application shell |
| Develop analytics visualization components | KPI cards, performance trend, platform comparison charts |

## Work after Milestone 1

Milestone 2 added social integrations, analytics, workspace collaboration, and campaign workflows. Milestone 3 added creator revenue tracking, in-app notifications, scheduled CSV reports, data retention, and local deployment readiness. See [Milestone 2](milestone-2-workflow.md) and [Milestone 3](milestone-3-workflow.md) for delivered scope and remaining boundaries.
