-- DRAFT ONLY: never apply before security review, product limits and rollout approval.
-- Tentative limits: 20 projects/account, 30 files/project, 32768 bytes/file; 150 MB text shared.
-- Browser clients can read only their own rows; all writes use the quota-enforcing RPCs.
create table public.workspace_projects (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users(id) on delete cascade,
  title text not null check (char_length(title) between 1 and 80),
  created_at timestamptz not null default now(),
  unique (id, owner_id)
);
create table public.workspace_files (
  project_id uuid not null,
  owner_id uuid not null,
  path text not null check (char_length(path) between 1 and 160),
  content text not null check (octet_length(content) <= 32768),
  updated_at timestamptz not null default now(),
  revision uuid not null default gen_random_uuid(),
  primary key (project_id, path),
  foreign key (project_id, owner_id) references public.workspace_projects(id, owner_id) on delete cascade
);
create index workspace_projects_owner on public.workspace_projects(owner_id);
create index workspace_files_owner_project on public.workspace_files(owner_id, project_id);
alter table public.workspace_projects enable row level security;
alter table public.workspace_files enable row level security;
revoke all on public.workspace_projects, public.workspace_files from public, anon, authenticated;
grant select on public.workspace_projects, public.workspace_files to authenticated;
create policy workspace_projects_read_own on public.workspace_projects for select to authenticated using (owner_id = auth.uid());
create policy workspace_files_read_own on public.workspace_files for select to authenticated using (owner_id = auth.uid());

create function public.workspace_create_project(p_title text) returns uuid
language plpgsql security definer set search_path = pg_catalog as $fn$
declare caller uuid := auth.uid(); project uuid; n integer;
begin
 if caller is null then raise exception 'Unauthenticated' using errcode='42501'; end if;
 if p_title is null or char_length(btrim(p_title)) not between 1 and 80 or p_title ~ '[[:cntrl:]]' then
   raise exception 'Invalid title' using errcode='22023';
 end if;
 perform pg_advisory_xact_lock(hashtextextended(caller::text, 74910));
 select count(*) into n from public.workspace_projects where owner_id = caller;
 if n >= 20 then raise exception 'Project limit reached' using errcode='P0001'; end if;
 insert into public.workspace_projects (owner_id,title) values (caller,btrim(p_title)) returning id into project;
 return project;
end $fn$;

create function public.workspace_save_file(p_project uuid, p_path text, p_content text, p_expected uuid) returns uuid
language plpgsql security definer set search_path = pg_catalog as $fn$
declare caller uuid := auth.uid(); n integer; segment text; old_revision uuid; new_revision uuid; old_bytes bigint; total_bytes bigint;
begin
 if caller is null then raise exception 'Unauthenticated' using errcode='42501'; end if;
 if p_project is null or p_path is null or char_length(p_path) not between 1 and 160
    or p_content is null or octet_length(p_content) > 32768 then
   raise exception 'Invalid file' using errcode='22023';
 end if;
 foreach segment in array string_to_array(p_path, '/') loop
   if segment in ('.','..') or segment !~ '^[A-Za-z0-9_.-]{1,64}$' then
     raise exception 'Invalid path' using errcode='22023';
   end if;
 end loop;
 perform pg_advisory_xact_lock(723941,782);
 perform pg_advisory_xact_lock(hashtextextended(caller::text, 74910));
 if not exists (select 1 from public.workspace_projects where id=p_project and owner_id=caller) then
   raise exception 'Project not found' using errcode='42501';
 end if;
 select revision,octet_length(content) into old_revision,old_bytes from public.workspace_files where project_id=p_project and owner_id=caller and path=p_path;
 select coalesce(sum(octet_length(content)),0) into total_bytes from public.workspace_files;
 if total_bytes - coalesce(old_bytes,0) + octet_length(p_content) > 150000000 then
   raise exception 'Shared text storage limit reached' using errcode='P0001';
 end if;
 if old_revision is null then
   if p_expected is not null then raise exception 'File changed' using errcode='23505'; end if;
   select count(*) into n from public.workspace_files where project_id=p_project and owner_id=caller;
   if n >= 30 then raise exception 'File limit reached' using errcode='P0001'; end if;
   insert into public.workspace_files (project_id,owner_id,path,content) values (p_project,caller,p_path,p_content) returning revision into new_revision;
 else
   if p_expected is null or p_expected <> old_revision then raise exception 'File changed' using errcode='23505'; end if;
   update public.workspace_files set content=p_content,updated_at=now(),revision=gen_random_uuid()
   where project_id=p_project and owner_id=caller and path=p_path returning revision into new_revision;
 end if;
 return new_revision;
end $fn$;
revoke all on function public.workspace_create_project(text) from public, anon, authenticated;
revoke all on function public.workspace_save_file(uuid,text,text,uuid) from public, anon, authenticated;
grant execute on function public.workspace_create_project(text) to authenticated;
grant execute on function public.workspace_save_file(uuid,text,text,uuid) to authenticated;

-- Delete is explicit and scoped to the signed-in identity. A file deletion
-- additionally checks its last-read revision to avoid deleting changed content.
create function public.workspace_delete_file(p_project uuid, p_path text, p_expected uuid) returns void
language plpgsql security definer set search_path = pg_catalog as $fn$
declare caller uuid := auth.uid(); current_revision uuid;
begin
 if caller is null then raise exception 'Unauthenticated' using errcode='42501'; end if;
 if p_project is null or p_expected is null or p_path is null or char_length(p_path) not between 1 and 160 then
   raise exception 'Invalid file' using errcode='22023';
 end if;
 perform pg_advisory_xact_lock(hashtextextended(caller::text, 74910));
 select revision into current_revision from public.workspace_files where project_id=p_project and owner_id=caller and path=p_path;
 if current_revision is null then raise exception 'File not found' using errcode='42501'; end if;
 if current_revision <> p_expected then raise exception 'File changed' using errcode='23505'; end if;
 delete from public.workspace_files where project_id=p_project and owner_id=caller and path=p_path;
end $fn$;

create function public.workspace_delete_project(p_project uuid) returns void
language plpgsql security definer set search_path = pg_catalog as $fn$
declare caller uuid := auth.uid();
begin
 if caller is null then raise exception 'Unauthenticated' using errcode='42501'; end if;
 if p_project is null then raise exception 'Invalid project' using errcode='22023'; end if;
 perform pg_advisory_xact_lock(hashtextextended(caller::text, 74910));
 delete from public.workspace_projects where id=p_project and owner_id=caller;
 if not found then raise exception 'Project not found' using errcode='42501'; end if;
end $fn$;
revoke all on function public.workspace_delete_file(uuid,text,uuid) from public, anon, authenticated;
revoke all on function public.workspace_delete_project(uuid) from public, anon, authenticated;
grant execute on function public.workspace_delete_file(uuid,text,uuid) to authenticated;
grant execute on function public.workspace_delete_project(uuid) to authenticated;

-- Version history for undo (mirrors live migration workspace_file_history).
create table public.workspace_file_history (
  project_id uuid not null,
  owner_id uuid not null,
  path text not null,
  revision uuid not null,
  content text not null,
  saved_at timestamptz not null default now(),
  primary key (project_id, path, revision),
  foreign key (project_id, owner_id) references public.workspace_projects(id, owner_id) on delete cascade
);
create index workspace_file_history_owner on public.workspace_file_history(owner_id, project_id, path, saved_at desc);
alter table public.workspace_file_history enable row level security;
revoke all on public.workspace_file_history from public, anon, authenticated;
grant select on public.workspace_file_history to authenticated;
create policy workspace_file_history_read_own on public.workspace_file_history for select to authenticated using (owner_id = auth.uid());
-- workspace_save_file now stores the previous version, workspace_restore_file re-applies
-- one stored version with the same stale-write protection, workspace_list_history lists 20.
