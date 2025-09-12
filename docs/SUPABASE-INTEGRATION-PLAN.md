# Supabase Integration Plan

This document outlines a concrete plan to integrate Supabase into the application for authentication, session/chat storage, image previews, and secure access control. It includes architecture, DB schema, frontend and backend changes, rollout steps, and testing.

## Goals
- Add Supabase as primary backend for auth (Azure OAuth + email registration). Ability to toggle Azure and email registration.
- Store user sessions, chat history, and session previews/screenshots so users can return to past work.
- Enforce authentication for chat creation and session access.
- Provide a UI for session gallery with screenshot previews.
- Secure the DB with RLS so users only access their data.
- Minimal disruption: keep existing Azure auth working during transition.

## High-level architecture
- Supabase project with Postgres DB and Storage bucket for screenshots.
- Frontend: use Supabase JS client for auth and storage, or a thin auth wrapper in `frontend/src/services/auth.ts` that exposes current user and sign-in methods.
- Backend (Python/Flask/FastAPI): server uses Supabase service role key to validate JWTs and perform server-side DB queries for restricted operations.
- RLS policies enforce per-user access.

## Environment variables
- SUPABASE_URL
- SUPABASE_ANON_KEY (frontend; only if using client-side JS auth)
- SUPABASE_SERVICE_ROLE_KEY (server; never commit)
- ENABLE_AZURE_AUTH (true/false)
- ENABLE_EMAIL_REGISTRATION (true/false)
- SUPABASE_BUCKET_NAME (e.g., "session-previews")

Store these in `.env` files for local and in the platform's secret manager for production.

## Database schema
Create SQL migrations (e.g., in `db/migrations/`) with the following tables.

1) users (optional)
- Supabase manages `auth.users` table; use `auth.uid` as foreign key in other tables.

2) sessions
- id UUID primary key default gen_random_uuid()
- user_id uuid references auth.users(id)
- title text
- description text
- created_at timestamptz default now()
- updated_at timestamptz default now()
- latest_result jsonb (store summary/metadata)
- preview_url text (URL to Supabase Storage or CDN)
- preview_base64 text (optional small thumbnail inline)
- is_private boolean default true

Indexes: on user_id, created_at

3) chats
- id UUID primary key
- session_id uuid references sessions(id) on delete cascade
- user_id uuid references auth.users(id)
- message jsonb (content, role, metadata)
- created_at timestamptz default now()

4) session_actions or audit (optional)
- id, user_id, session_id, action_type, metadata jsonb, timestamp

Notes:
- Prefer storing large images in Supabase Storage and save the `preview_url` in `sessions` instead of base64 for DB space.
- For tiny inline thumbnails (low-res), `preview_base64` is acceptable.

## Row Level Security (RLS)
- Enable RLS on `sessions` and `chats`.
- Policy examples:
  - sessions: allow select/insert/update where auth.uid() = user_id
  - chats: allow select/insert where auth.uid() = user_id AND session belongs to the user

## API endpoints (server)
Add API endpoints in `src/routes/` and `src/services/`:
- POST /api/auth/session - optional server-side session exchange
- GET /api/sessions - list current user sessions
- GET /api/sessions/:id - session details + chats
- POST /api/sessions - create a session
- PATCH /api/sessions/:id - update session (title, latest_result)
- DELETE /api/sessions/:id - delete
- POST /api/sessions/:id/preview - accept a base64 image or a signed URL upload; server saves to Supabase Storage using service role key and updates session.preview_url
- GET /api/sessions/:id/thumbnail - optional server proxy for signed URLs

Auth: endpoints must validate JWT issued by Supabase (or current Azure provider) and map to `auth.uid()`.

## Frontend changes
Files to add/update in `frontend/src`:
- services/auth.ts (Supabase client wrapper)
- services/storage.ts (Supabase Storage helper)
- components/auth/* update to use Supabase login methods and feature flags
- components/Create/*: intercept send event in `/New` to require login. If unauthenticated show `LoginDialog`.
- screens/Sessions: new page that lists sessions as cards with preview image and metadata. Clicking card opens `/Create?session=<id>` to restore.
- router/navbar changes to hide `/Create` and Sessions when not logged in.

Flow for login-on-send:
1. User types prompt in `/New` and hits send.
2. Frontend checks auth state (from `auth.ts`). If not logged in, open `LoginDialog`.
3. After successful login, redirect to `/Create` and restore the pending request (keep it in localStorage or in-memory store). Auto-send or show to user to confirm.

## Screenshot capture
Options:
- Client-side capture: use html2canvas or use canvas API to capture the chat output area; generate a small thumbnail, compress and upload to Supabase Storage via signed URL or direct client upload; save preview URL to session record.
- Server-side capture: render HTML server-side (headless Chrome) and take a screenshot. More reliable but heavier.

Recommendation: implement client-side capture first using html2canvas and upload to Supabase Storage.
Store two versions: a small thumbnail base64 in DB (`preview_base64`) and the full image in Storage with `preview_url`.

## Security considerations
- Never expose SUPABASE_SERVICE_ROLE_KEY in frontend.
- Use RLS to restrict access to rows. Use server-side checks for administrative operations.
- Sanitize any stored HTML in session metadata.

## Feature flags & rollout
- Add env flags `ENABLE_AZURE_AUTH` and `ENABLE_EMAIL_REGISTRATION`. Default to both enabled during migration.
- Run a migration that backfills existing session data into new tables if needed.
- Stage rollout: dev -> staging -> prod.

## Tests
- Unit tests for auth wrapper and server JWT validation.
- Integration tests for session CRUD and file upload (can run against a test Supabase project with test keys).
- E2E tests for login-on-send flow and sessions page access control.

## Monitoring and backups
- Enable Postgres backups and retention in Supabase project.
- Set lifecycle policy for Storage bucket with retention and max size.
- Add logging for failed uploads and auth failures.

## Implementation steps (ordered)
1. Create Supabase project and storage bucket.
2. Add env vars to local `.env` and secrets in production.
3. Implement DB migrations and RLS policies.
4. Add server-side Supabase helper and basic endpoints for sessions.
5. Integrate frontend auth client and update components/auth.
6. Implement login-on-send flow and redirect to `/Create`.
7. Build Sessions page and CRUD UI.
8. Add screenshot capture and upload.
9. Tests, CI, and rollout.

## Open questions / assumptions
- We assume the app uses JS frontend and Python backend (FastAPI/Flask). The plan uses Supabase JS in frontend and service-key in backend.
- Prefer storage bucket for images; base64 only for very small thumbnails.
- If Azure auth remains primary in the long-run, consider federating Azure through Supabase Auth or using Supabase as the auth provider with Azure as an OAuth provider.

## Next steps for me (deliverables)
- Create migration SQL templates and a minimal `src/supabase_client.py`.
- Add frontend auth wrapper and the Sessions page UI.
- Wire the login-on-send flow.


---

Requirements coverage checklist:
- Auth (Azure & email) toggles: planned (Env flags)
- DB tables for sessions & chats: schema provided
- Enforce login on send: frontend flow described
- Sessions page with card previews: UI described
- Screenshot capture & storage: recommended implementation
- Prevent non-logged users from accessing pages: RLS and frontend guards covered
- Extras: policies, tests, monitoring, migration steps
