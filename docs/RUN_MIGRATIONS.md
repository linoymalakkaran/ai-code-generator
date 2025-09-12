# Running Supabase Migrations

This guide shows how to apply the SQL migration files in `db/migrations/` to your Supabase Postgres database.

## Prerequisites

- `psql` client installed and on your PATH, or a Docker container with `postgres` tools.
- Environment variable `SUPABASE_DB_URL` set to your database connection string. For example:

  ```powershell
  $env:SUPABASE_DB_URL = "postgresql://username:password@db.host:5432/database_name"
  ```

- Alternatively, install the [Supabase CLI](https://supabase.com/docs/guides/cli).

---

## Using `psql`

1. Apply the schema migration:

   ```powershell
   psql $env:SUPABASE_DB_URL -f db/migrations/001_create_sessions_and_chats.sql
   ```

2. Apply the RLS policies:

   ```powershell
   psql $env:SUPABASE_DB_URL -f db/migrations/002_enable_rls_policies.sql
   ```

---

## Using Supabase CLI

If you have the Supabase CLI authenticated and linked to your project, simply run:

```powershell
supabase db push
```

This will apply all migrations from your `db/migrations/` folder.

---

## Verifying

After migrations, connect to your database and check tables:

```powershell
psql $env:SUPABASE_DB_URL -c "\dt public.sessions,public.chats,public.session_actions"
```

You should see the new tables listed.
