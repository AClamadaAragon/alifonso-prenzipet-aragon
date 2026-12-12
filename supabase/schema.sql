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
alter table public.memories drop constraint if exists memories_current_version_fk;
alter table public.memories add constraint memories_current_version_fk
  foreign key (id, current_version_no)
  references public.memory_versions(memory_id, version_no)
  deferrable initially deferred;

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
alter table public.journal_entries drop constraint if exists journal_current_version_fk;
alter table public.journal_entries add constraint journal_current_version_fk
  foreign key (id, current_version_no)
  references public.journal_versions(entry_id, version_no)
  deferrable initially deferred;

create table if not exists public.preferences (
  user_id uuid primary key references auth.users(id) on delete cascade,
  auto_save_non_sensitive boolean not null default true,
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
