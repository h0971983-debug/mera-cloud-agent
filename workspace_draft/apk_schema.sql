-- DRAFT ONLY: depends on schema.sql. Not ready for production or live application.
-- One global lock makes reservations atomic across all users and uploads.
-- Quotas: 50,000,000 bytes per user and 500,000,000 bytes total.
-- Failed/unknown operations retain reservations until a trusted reconciliation.
create table public.workspace_apks (
 id uuid primary key default gen_random_uuid(),
 project_id uuid not null,
 owner_id uuid not null,
 filename text not null check (char_length(filename) between 5 and 120),
 bytes bigint not null check (bytes > 0 and bytes <= 50000000),
 status text not null check (status in ('reserved','ready','deleting','key')),
 created_at timestamptz not null default now(),
 foreign key (project_id,owner_id) references public.workspace_projects(id,owner_id) on delete restrict
);
create index workspace_apks_owner on public.workspace_apks(owner_id);
-- One signing key per user, and it is never listed, counted or downloadable.
create unique index workspace_apks_one_key_per_owner on public.workspace_apks(owner_id) where status='key';
create index workspace_apks_project_owner on public.workspace_apks(project_id,owner_id);
alter table public.workspace_apks enable row level security;
revoke all on public.workspace_apks from public,anon,authenticated;
-- Users only see their own completed metadata; storage contents remain private.
grant select on public.workspace_apks to authenticated;
create policy workspace_apks_own_ready on public.workspace_apks for select to authenticated
 using (owner_id=auth.uid() and status='ready');

create function public.apk_reserve(p_owner uuid,p_project uuid,p_filename text,p_bytes bigint)
returns uuid language plpgsql security definer set search_path=pg_catalog as $fn$
declare user_bytes bigint; total_bytes bigint; user_count bigint; total_count bigint; new_id uuid;
begin
 if p_owner is null or p_project is null or p_bytes is null or p_bytes<1 or p_bytes>50000000
 or p_filename is null or p_filename !~* '^[A-Za-z0-9_-][A-Za-z0-9_.-]{0,115}\.apk$'
 or position('..' in p_filename)>0 then raise exception 'Invalid APK' using errcode='22023'; end if;
 perform pg_advisory_xact_lock(723941,781);
 if not exists(select 1 from public.workspace_projects where id=p_project and owner_id=p_owner) then
  raise exception 'Project not found' using errcode='42501';
 end if;
 select coalesce(sum(bytes),0),coalesce(sum(bytes) filter (where owner_id=p_owner),0),
 count(*),count(*) filter (where owner_id=p_owner)
 into total_bytes,user_bytes,total_count,user_count from public.workspace_apks;
 if total_bytes+p_bytes>500000000 or user_bytes+p_bytes>50000000 or total_count>=5000 or user_count>=100 then
  raise exception 'APK storage limit reached' using errcode='P0001';
 end if;
 insert into public.workspace_apks(project_id,owner_id,filename,bytes,status)
 values (p_project,p_owner,p_filename,p_bytes,'reserved') returning id into new_id;
 return new_id;
end $fn$;

-- Pending uploads cannot be marked deleting by the normal flow; they need controlled reconciliation.
-- These functions may be called only by the trusted backend after verifying
-- external object state. All pending/deleting rows continue to count to quota.
create function public.apk_mark_ready(p_id uuid,p_owner uuid) returns boolean
language plpgsql security definer set search_path=pg_catalog as $fn$
begin
 update public.workspace_apks set status='ready' where id=p_id and owner_id=p_owner and status='reserved';
 return found;
end $fn$;
create function public.apk_mark_deleting(p_id uuid,p_owner uuid) returns boolean
language plpgsql security definer set search_path=pg_catalog as $fn$
begin
 update public.workspace_apks set status='deleting' where id=p_id and owner_id=p_owner and status='ready';
 return found;
end $fn$;
create function public.apk_release_after_delete(p_id uuid,p_owner uuid) returns boolean
language plpgsql security definer set search_path=pg_catalog as $fn$
begin
 -- Only call after independently verifying the object is absent.
 perform pg_advisory_xact_lock(723941,781);
 delete from public.workspace_apks where id=p_id and owner_id=p_owner and status='deleting';
 return found;
end $fn$;
revoke all on function public.apk_reserve(uuid,uuid,text,bigint) from public,anon,authenticated;
revoke all on function public.apk_mark_ready(uuid,uuid) from public,anon,authenticated;
revoke all on function public.apk_mark_deleting(uuid,uuid) from public,anon,authenticated;
revoke all on function public.apk_release_after_delete(uuid,uuid) from public,anon,authenticated;
grant execute on function public.apk_reserve(uuid,uuid,text,bigint) to service_role;
grant execute on function public.apk_mark_ready(uuid,uuid) to service_role;
grant execute on function public.apk_mark_deleting(uuid,uuid) to service_role;
grant execute on function public.apk_release_after_delete(uuid,uuid) to service_role;

-- Signing key storage (one per user). The row only ever holds a wrapped key; the
-- password lives in a Render environment variable, never in the database or UI.
create function public.apk_admin_put_key(p_owner uuid,p_project uuid,p_bytes bigint) returns uuid
language plpgsql security definer set search_path=pg_catalog as $fn$
declare new_id uuid;
begin
 if p_owner is null or p_project is null or p_bytes is null or p_bytes<100 or p_bytes>200000 then
  raise exception 'Invalid key' using errcode='22023';
 end if;
 perform pg_advisory_xact_lock(723941,781);
 if exists(select 1 from public.workspace_apks where owner_id=p_owner and status='key') then
  raise exception 'Key already exists' using errcode='23505';
 end if;
 if not exists(select 1 from public.workspace_projects where id=p_project and owner_id=p_owner) then
  raise exception 'Project not found' using errcode='42501';
 end if;
 insert into public.workspace_apks(project_id,owner_id,filename,bytes,status)
 values (p_project,p_owner,'signing-key.jks.bin',p_bytes,'key') returning id into new_id;
 return new_id;
end $fn$;
revoke all on function public.apk_admin_put_key(uuid,uuid,bigint) from public,anon,authenticated;
grant execute on function public.apk_admin_put_key(uuid,uuid,bigint) to service_role;
