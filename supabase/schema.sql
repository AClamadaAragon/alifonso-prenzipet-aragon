-- Initial schema for Alifonso. Review and run in the Supabase SQL editor.
-- Service-role credentials belong only on the backend, never in the browser.

create extension if not exists pgcrypto;

create table if not exists public.conversations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  title text not null default 'Nueva conversación',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists conversations_user_updated_idx
  on public.conversations(user_id, updated_at desc);

create table if not exists public.messages (
  id uuid primary key default gen_random_uuid(),
  conversation_id uuid not null references public.conversations(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role text not null check (role in ('user', 'assistant')),
  content text not null check (char_length(content) between 1 and 20000),
  created_at timestamptz not null default now()
);
create index if not exists messages_owner_conversation_created_idx
  on public.messages(user_id, conversation_id, created_at desc);

create table if not exists public.memories (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  title text not null,
  current_version_no integer not null default 1,
  status text not null default 'active' check (status in ('active', 'archived')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (id, user_id)
);
create table if not exists public.memory_versions (
  id uuid primary key default gen_random_uuid(),
  memory_id uuid not null,
  user_id uuid not null references auth.users(id) on delete cascade,
  version_no integer not null check (version_no > 0),
  content text not null,
  is_sensitive boolean not null default false,
  consented_at timestamptz,
  created_at timestamptz not null default now(),
  unique (memory_id, version_no),
  foreign key (memory_id, user_id) references public.memories(id, user_id) on delete cascade,
  check (not is_sensitive or consented_at is not null)
);
-- current_version_no is intentionally not a cross-table FK: creating a memory
-- and its first version must be performed atomically by a future database RPC.
-- The application must only select a version that exists for that memory.

create table if not exists public.consent_events (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  purpose text not null,
  granted boolean not null,
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create table if not exists public.journal_entries (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  category text not null check (category in
    ('personal_chronicle', 'projects', 'learning', 'discoveries', 'special_moments')),
  title text not null,
  current_version_no integer not null default 1,
  status text not null default 'active' check (status in ('active', 'archived')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (id, user_id)
);
create table if not exists public.journal_versions (
  id uuid primary key default gen_random_uuid(),
  entry_id uuid not null,
  user_id uuid not null references auth.users(id) on delete cascade,
  version_no integer not null check (version_no > 0),
  body text not null,
  created_at timestamptz not null default now(),
  unique (entry_id, version_no),
  foreign key (entry_id, user_id) references public.journal_entries(id, user_id) on delete cascade
);
-- current_version_no is intentionally validated by a future atomic journal RPC.
create table if not exists public.preferences (
  user_id uuid primary key references auth.users(id) on delete cascade,
  auto_save_non_sensitive boolean not null default false,
  quiet_hours jsonb not null default '{}'::jsonb,
  language text not null default 'auto',
  updated_at timestamptz not null default now()
);

-- RLS is enabled. No direct browser policies are granted yet; the first backend
-- validates Supabase Auth tokens and scopes every service-role query by user_id.
alter table public.conversations enable row level security;
alter table public.messages enable row level security;
alter table public.memories enable row level security;
alter table public.memory_versions enable row level security;
alter table public.consent_events enable row level security;
alter table public.journal_entries enable row level security;
alter table public.journal_versions enable row level security;
alter table public.preferences enable row level security;


-- Atomic versioned writes. These functions are intended for the backend service role.
create or replace function public.create_memory_with_version(
  p_user_id uuid, p_title text, p_content text,
  p_sensitive boolean default false, p_consented_at timestamptz default null
) returns uuid language plpgsql security definer set search_path = pg_catalog, public, pg_temp as $$
declare v_id uuid; begin
  if p_sensitive and p_consented_at is null then
    raise exception 'Explicit consent is required for sensitive memories';
  end if;
  insert into public.memories(user_id,title,current_version_no)
    values(p_user_id,p_title,1) returning id into v_id;
  insert into public.memory_versions(memory_id,user_id,version_no,content,is_sensitive,consented_at)
    values(v_id,p_user_id,1,p_content,p_sensitive,p_consented_at);
  if p_sensitive then
    insert into public.consent_events(user_id,purpose,granted,details)
      values(p_user_id,'guardar_recuerdo_delicado',true,jsonb_build_object('memory_title',p_title));
  end if;
  return v_id;
end; $$;

create or replace function public.add_memory_version(
  p_user_id uuid, p_memory_id uuid, p_content text,
  p_sensitive boolean default false, p_consented_at timestamptz default null
) returns integer language plpgsql security definer set search_path = pg_catalog, public, pg_temp as $$
declare v_no integer; begin
  if p_sensitive and p_consented_at is null then
    raise exception 'Explicit consent is required for sensitive memories';
  end if;
  perform 1 from public.memories where id=p_memory_id and user_id=p_user_id for update;
  if not found then raise exception 'Memory not found'; end if;
  select coalesce(max(version_no),0)+1 into v_no from public.memory_versions
    where memory_id=p_memory_id and user_id=p_user_id;
  insert into public.memory_versions(memory_id,user_id,version_no,content,is_sensitive,consented_at)
    values(p_memory_id,p_user_id,v_no,p_content,p_sensitive,p_consented_at);
  if p_sensitive then
    insert into public.consent_events(user_id,purpose,granted,details)
      values(p_user_id,'guardar_version_delicada',true,jsonb_build_object('memory_id',p_memory_id));
  end if;
  update public.memories set current_version_no=v_no,updated_at=now()
    where id=p_memory_id and user_id=p_user_id;
  return v_no;
end; $$;

create or replace function public.select_memory_version(
  p_user_id uuid, p_memory_id uuid, p_version_no integer
) returns boolean language plpgsql security definer set search_path = pg_catalog, public, pg_temp as $$
begin
  update public.memories m set current_version_no=p_version_no,updated_at=now()
  where m.id=p_memory_id and m.user_id=p_user_id
    and exists(select 1 from public.memory_versions v where v.memory_id=p_memory_id
      and v.user_id=p_user_id and v.version_no=p_version_no);
  return found;
end; $$;

create or replace function public.create_journal_with_version(
  p_user_id uuid, p_category text, p_title text, p_body text
) returns uuid language plpgsql security definer set search_path = pg_catalog, public, pg_temp as $$
declare v_id uuid; begin
  insert into public.journal_entries(user_id,category,title,current_version_no)
    values(p_user_id,p_category,p_title,1) returning id into v_id;
  insert into public.journal_versions(entry_id,user_id,version_no,body)
    values(v_id,p_user_id,1,p_body);
  return v_id;
end; $$;

create or replace function public.add_journal_version(
  p_user_id uuid, p_entry_id uuid, p_body text
) returns integer language plpgsql security definer set search_path = pg_catalog, public, pg_temp as $$
declare v_no integer; begin
  perform 1 from public.journal_entries where id=p_entry_id and user_id=p_user_id for update;
  if not found then raise exception 'Journal entry not found'; end if;
  select coalesce(max(version_no),0)+1 into v_no from public.journal_versions
    where entry_id=p_entry_id and user_id=p_user_id;
  insert into public.journal_versions(entry_id,user_id,version_no,body)
    values(p_entry_id,p_user_id,v_no,p_body);
  update public.journal_entries set current_version_no=v_no,updated_at=now()
    where id=p_entry_id and user_id=p_user_id;
  return v_no;
end; $$;

create or replace function public.select_journal_version(
  p_user_id uuid, p_entry_id uuid, p_version_no integer
) returns boolean language plpgsql security definer set search_path = pg_catalog, public, pg_temp as $$
begin
  update public.journal_entries e set current_version_no=p_version_no,updated_at=now()
  where e.id=p_entry_id and e.user_id=p_user_id
    and exists(select 1 from public.journal_versions v where v.entry_id=p_entry_id
      and v.user_id=p_user_id and v.version_no=p_version_no);
  return found;
end; $$;

revoke all on function public.create_memory_with_version(uuid,text,text,boolean,timestamptz) from public, anon, authenticated;
revoke all on function public.add_memory_version(uuid,uuid,text,boolean,timestamptz) from public, anon, authenticated;
revoke all on function public.select_memory_version(uuid,uuid,integer) from public, anon, authenticated;
revoke all on function public.create_journal_with_version(uuid,text,text,text) from public, anon, authenticated;
revoke all on function public.add_journal_version(uuid,uuid,text) from public, anon, authenticated;
revoke all on function public.select_journal_version(uuid,uuid,integer) from public, anon, authenticated;
grant execute on function public.create_memory_with_version(uuid,text,text,boolean,timestamptz) to service_role;
grant execute on function public.add_memory_version(uuid,uuid,text,boolean,timestamptz) to service_role;
grant execute on function public.select_memory_version(uuid,uuid,integer) to service_role;
grant execute on function public.create_journal_with_version(uuid,text,text,text) to service_role;
grant execute on function public.add_journal_version(uuid,uuid,text) to service_role;
grant execute on function public.select_journal_version(uuid,uuid,integer) to service_role;


-- Keep conversation ordering useful for the user's conversation list.
create or replace function public.touch_conversation_updated_at()
returns trigger language plpgsql as $$
begin
  update public.conversations set updated_at = now() where id = new.conversation_id;
  return new;
end; $$;

drop trigger if exists messages_touch_conversation on public.messages;
create trigger messages_touch_conversation
after insert on public.messages
for each row execute function public.touch_conversation_updated_at();


-- Diary versions follow the same explicit-consent rule as sensitive memories.
alter table public.journal_versions add column if not exists is_sensitive boolean not null default false;
alter table public.journal_versions add column if not exists consented_at timestamptz;
do $$ begin
  if not exists (select 1 from pg_constraint where conname='journal_versions_sensitive_consent_check') then
    alter table public.journal_versions add constraint journal_versions_sensitive_consent_check
      check (not is_sensitive or consented_at is not null);
  end if;
end $$;

drop function if exists public.create_journal_with_version(uuid,text,text,text);
drop function if exists public.add_journal_version(uuid,uuid,text);
create or replace function public.create_journal_with_version(
  p_user_id uuid, p_category text, p_title text, p_body text,
  p_sensitive boolean default false, p_consented_at timestamptz default null
) returns uuid language plpgsql security definer set search_path = pg_catalog, public, pg_temp as $$
declare v_id uuid; begin
  if p_sensitive and p_consented_at is null then raise exception 'Explicit consent is required'; end if;
  insert into public.journal_entries(user_id,category,title,current_version_no)
    values(p_user_id,p_category,p_title,1) returning id into v_id;
  insert into public.journal_versions(entry_id,user_id,version_no,body,is_sensitive,consented_at)
    values(v_id,p_user_id,1,p_body,p_sensitive,p_consented_at);
  if p_sensitive then
    insert into public.consent_events(user_id,purpose,granted,details)
      values(p_user_id,'guardar_entrada_delicada_en_diario',true,jsonb_build_object('journal_title',p_title));
  end if;
  return v_id;
end; $$;

create or replace function public.add_journal_version(
  p_user_id uuid, p_entry_id uuid, p_body text,
  p_sensitive boolean default false, p_consented_at timestamptz default null
) returns integer language plpgsql security definer set search_path = pg_catalog, public, pg_temp as $$
declare v_no integer; begin
  if p_sensitive and p_consented_at is null then raise exception 'Explicit consent is required'; end if;
  perform 1 from public.journal_entries where id=p_entry_id and user_id=p_user_id for update;
  if not found then raise exception 'Journal entry not found'; end if;
  select coalesce(max(version_no),0)+1 into v_no from public.journal_versions
    where entry_id=p_entry_id and user_id=p_user_id;
  insert into public.journal_versions(entry_id,user_id,version_no,body,is_sensitive,consented_at)
    values(p_entry_id,p_user_id,v_no,p_body,p_sensitive,p_consented_at);
  if p_sensitive then
    insert into public.consent_events(user_id,purpose,granted,details)
      values(p_user_id,'guardar_version_delicada_en_diario',true,jsonb_build_object('journal_entry_id',p_entry_id));
  end if;
  update public.journal_entries set current_version_no=v_no,updated_at=now()
    where id=p_entry_id and user_id=p_user_id;
  return v_no;
end; $$;

revoke all on function public.create_journal_with_version(uuid,text,text,text,boolean,timestamptz) from public, anon, authenticated;
revoke all on function public.add_journal_version(uuid,uuid,text,boolean,timestamptz) from public, anon, authenticated;
grant execute on function public.create_journal_with_version(uuid,text,text,text,boolean,timestamptz) to service_role;
grant execute on function public.add_journal_version(uuid,uuid,text,boolean,timestamptz) to service_role;

-- Keep automatic memory capture disabled until its review-and-consent workflow is live.
alter table public.preferences alter column auto_save_non_sensitive set default false;

-- Until automatic memory review is implemented, do not leave a misleading enabled flag.
update public.preferences set auto_save_non_sensitive = false where auto_save_non_sensitive = true;

-- Valoración de la app con escudos de Aragón (1 a 5), un voto por usuario.
-- RLS activado sin políticas de navegador: acceso solo vía backend service-role.
create table if not exists public.ratings (
  user_id uuid primary key references auth.users(id) on delete cascade,
  shields integer not null check (shields between 1 and 5),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.ratings enable row level security;
