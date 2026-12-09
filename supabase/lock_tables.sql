-- Job Radar: close Supabase's public API on every table.
-- The app runs the same statements on each start (backend/app/db/database.py, lock_public_api).
-- Run this by hand in the Supabase SQL editor only if tables were created some other way.
-- With RLS on and no policy, the anon/authenticated roles (the keys used in browsers) can read nothing.
-- The backend connects as the table owner, which RLS does not limit.

do $$
declare t record;
begin
  for t in select tablename from pg_tables where schemaname = 'public' loop
    execute format('alter table public.%I enable row level security', t.tablename);
    execute format('revoke all on table public.%I from anon, authenticated', t.tablename);
  end loop;
end $$;
