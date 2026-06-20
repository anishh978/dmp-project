# Department Management Portal (DMP) — PRD

## Original Problem Statement
> Create a website with a login page where only valid emails should be allowed to log in, with a register button below and the name "DMP" at the top-left with proper styling. Create the sections shown in the image (Department Management Portal).

Sections (from image): Sectional Highlights, Pending Jobs, Assets → Consumption pattern, Job Progress Report (with %age or graph), Circulars, Formats, Notice/Notification, Uploads.

User roles (from image):
1. **Admin** — can edit/visit profiles of everyone (access to all)
2. **HOD / Account** — to assign tasks, check progress of other employees
3. **Employee accounts** — 4 Executive, 6 Non-Executive

## User Choices (confirmed via ask_human)
- Authentication: Emergent-managed Google Social Login (with demo accounts for testing)
- Demo accounts seeded: 1 Admin, 1 HOD, 1 Executive, 1 Non-Executive
- Job Progress: percentage bars + bar/pie charts (Recharts)
- File uploads: stored as base64 in MongoDB
- Design: Modern dark glass-morphism

## Architecture
- **Backend**: FastAPI + Motor (async MongoDB) at `/api/*` routes.
- **Frontend**: React 19 + react-router-dom 7 + Tailwind + Shadcn UI + Recharts.
- **Auth**: Emergent OAuth → exchange `session_id` for `session_token`; stored httpOnly cookie + DB session row; `Authorization: Bearer` fallback supported.
- **RBAC**: 4 roles enforced server-side per endpoint.

## What's been implemented (2026-02 — MVP)
- Login page: DMP logo top-left, "Continue with Google" button, 4 demo role tiles, Register toggle with email validation.
- Auth flow: `/api/auth/session` (Emergent exchange), `/api/auth/demo-login`, `/api/auth/me`, `/api/auth/logout`; auto-seeded demo users; first real Google user becomes Admin.
- Dashboard with persistent left sidebar + 8 sections + User Management (admin-only).
- **Sectional Highlights**: KPIs (total/pending/in-progress/completed/employees/completion-rate) + bar + pie charts.
- **Pending Jobs**: list/CRUD; Admin/HOD assign; assignees can update their own progress; auto-completes at 100%.
- **Assets / Consumption Pattern**: cards w/ progress bars + stacked bar chart of consumed vs remaining.
- **Job Progress Report**: distribution chart + per-job percent bars.
- **Circulars / Formats**: file upload (base64), download, delete; Admin/HOD only.
- **Uploads**: open to all roles.
- **Notice / Notification**: priority-coded feed; Admin/HOD post; Admin deletes.
- **User Management**: Admin can change anyone's role.
- Recharts dark theme, glass-morphism cards, Manrope + IBM Plex Sans typography.

## Test Status
- Backend: 32/32 pytest cases pass (auth, RBAC, all CRUD, highlights, profile-edit, email-no-key flow).
- Frontend: all critical Playwright flows verified for admin and non-executive views, plus Phase 2 (profile edit + 4 search bars).

## Phase 2 add-ons (2026-02)
- **Profile editor**: sidebar "Edit profile" → dialog to rename (avatar auto-from-initials per user choice).
- **Search filters**: text-search bars on Pending Jobs and on Circulars / Formats / Uploads.
- **Email notifications** (Resend): backend hooks fire on new notice (to all users) and on new job assignment (to assignee). Gracefully no-ops if `RESEND_API_KEY` is empty. **User action required**: add a `re_...` key from https://resend.com Dashboard → API Keys to `/app/backend/.env` as `RESEND_API_KEY=re_xxx` and restart backend.

## Phase 5 add-ons (2026-02)
- **TTL indexes** on `notifications.expires_at` (90d), `audit_log.expires_at` (365d), and `digest_pending.expires_at` (14d safety). MongoDB now handles retention idiomatically — Python-loop trim removed from `push_notifications()` and `audit()`.
- **Daily email digest** at 09:00 UTC via APScheduler — replaces per-event Resend calls. Events (new notice, job assigned, milestone crossed, role change) now queue into `digest_pending`; one consolidated email per user per day, then queue is cleared. Real email delivery to `h63595684@gmail.com` verified end-to-end.

## Phase 4 add-ons (2026-02)
- **In-app notification bell** (top-right of dashboard): polls every 30s, unread count badge, type-coded icons, time-ago labels, mark-all-read + click-to-mark-single. Triggers: new notice (→ all users), new job assigned (→ assignee), each crossed milestone 25/50/75/100% (→ assigner, only if updater ≠ assigner), role changes (→ target user).
- **Audit log** (Admin + HOD only): records create/update/delete for jobs, notices, assets, docs, users. Searchable + filterable by resource, server-paginated, auto-trimmed to last 500 entries.

## Backlog (P0/P1/P2 — not yet built)
- **P1**: Profile edit screen for users (name/picture).
- **P1**: Filtering & search across jobs, assets, docs, notices.
- **P1**: Pagination for large lists.
- **P2**: Email notifications for new notices / job assignments.
- **P2**: Export reports (CSV/PDF) for Job Progress + Assets.
- **P2**: Activity audit log (who changed what).
- **P2**: Bulk asset import via CSV.
- **P2**: Object-storage backed uploads (replace base64) for large files.

## Next Tasks
1. User profile page with picture upload.
2. Search & filter bar on Jobs and Docs.
3. Pagination + virtualized lists for scale.
