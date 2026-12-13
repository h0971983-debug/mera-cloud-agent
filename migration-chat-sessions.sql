-- Add isolated chat threads without deleting or rewriting existing messages.
-- Existing messages remain in the original (NULL conversation_id) chat.
alter table public.agent_messages add column if not exists conversation_id uuid;
create index if not exists agent_messages_owner_conversation_id_idx
 on public.agent_messages (owner_id, conversation_id, id desc);
