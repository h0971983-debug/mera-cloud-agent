-- DRAFT: not yet applied. Limits are daily, reset at 00:00 UTC.
-- Other users: sandbox 20/account and 100 total; chat 40/account and 200 total.
-- These are usage limits, not guaranteed monetary spending caps.
-- Server-only RPC. The backend must validate identity before passing p_user_id.
-- Never expose the server secret to browsers, prompts, sandboxes, or logs.
create table if not exists public.agent_usage_counters (
  usage_day date not null,
  bucket text not null,
  uses integer not null default 0 check (uses >= 0),
  primary key (usage_day, bucket)
);
alter table public.agent_usage_counters enable row level security;
revoke all on table public.agent_usage_counters from public, anon, authenticated;

create or replace function public.reserve_agent_usage(p_kind text, p_user_id uuid)
returns boolean
language plpgsql
security definer
set search_path = pg_catalog
as $function$
declare
  caller uuid := p_user_id;
  utc_day date := (pg_catalog.now() at time zone 'UTC')::date;
  global_uses integer;
  user_uses integer;
  global_bucket text;
  user_bucket text;
  global_limit integer;
  user_limit integer;
begin
  if caller is null then return false; end if;
  if p_kind = 'sandbox' then global_limit := 100; user_limit := 20;
  elsif p_kind = 'chat' then global_limit := 200; user_limit := 40;
  else return false;
  end if;
  global_bucket := p_kind || ':global';
  user_bucket := p_kind || ':user:' || caller::text;
  insert into public.agent_usage_counters (usage_day,bucket,uses)
    values (utc_day,global_bucket,0) on conflict (usage_day,bucket) do nothing;
  insert into public.agent_usage_counters (usage_day,bucket,uses)
    values (utc_day,user_bucket,0) on conflict (usage_day,bucket) do nothing;
  select uses into global_uses from public.agent_usage_counters
    where usage_day=utc_day and bucket=global_bucket for update;
  select uses into user_uses from public.agent_usage_counters
    where usage_day=utc_day and bucket=user_bucket for update;
  if global_uses >= global_limit or user_uses >= user_limit then return false; end if;
  update public.agent_usage_counters set uses=uses+1
    where usage_day=utc_day and bucket in (global_bucket,user_bucket);
  return true;
end;
$function$;
revoke all on function public.reserve_agent_usage(text, uuid) from public, anon, authenticated;
grant execute on function public.reserve_agent_usage(text, uuid) to service_role;
