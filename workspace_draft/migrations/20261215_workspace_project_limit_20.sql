-- Increase only the per-account project count; keep ownership, locking, validation,
-- RLS, shared storage quotas, file quotas, and function privileges unchanged.
CREATE OR REPLACE FUNCTION public.workspace_create_project(p_title text)
 RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path TO 'pg_catalog'
AS $function$
declare caller uuid := auth.uid(); project uuid; n integer;
begin
 if caller is null then raise exception 'Unauthenticated' using errcode='42501'; end if;
 if p_title is null or char_length(btrim(p_title)) not between 1 and 80 or p_title ~ '[[:cntrl:]]' then raise exception 'Invalid title' using errcode='22023'; end if;
 perform pg_advisory_xact_lock(hashtextextended(caller::text, 74910));
 select count(*) into n from public.workspace_projects where owner_id = caller;
 if n >= 20 then raise exception 'Project limit reached' using errcode='P0001'; end if;
 insert into public.workspace_projects (owner_id,title) values (caller,btrim(p_title)) returning id into project;
 return project;
end $function$;
