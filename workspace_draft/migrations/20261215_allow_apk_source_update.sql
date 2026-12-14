-- Allow the trusted backend, and not signed-in users, to write source snapshots.
-- Existing ownership RLS and all build, storage, and quota policies stay unchanged.
GRANT UPDATE (source) ON TABLE public.workspace_apks TO service_role;
