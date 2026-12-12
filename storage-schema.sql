-- Draft only: apply after Google authentication and owner isolation are set up.
create table if not exists public.agent_messages (
 id bigint generated always as identity primary key,
 owner_id uuid not null references auth.users(id) on delete cascade,
 created_at timestamptz not null default now(),
 role text not null check (role in ('user','assistant')),
 content text not null check (char_length(content) between 1 and 30000)
);
alter table public.agent_messages enable row level security;
revoke all on public.agent_messages from anon;
grant usage on schema public to authenticated;
grant select,insert,delete on public.agent_messages to authenticated;
grant usage,select on sequence public.agent_messages_id_seq to authenticated;
create policy "read own messages" on public.agent_messages for select to authenticated using (auth.uid() = owner_id);
create policy "insert own messages" on public.agent_messages for insert to authenticated with check (auth.uid() = owner_id);
create policy "delete own messages" on public.agent_messages for delete to authenticated using (auth.uid() = owner_id);
