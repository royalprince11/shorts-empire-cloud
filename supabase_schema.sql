-- SHORTS EMPIRE STUDIO — SUPABASE FREE TIER SCHEMA
-- Run this once in Supabase Dashboard -> SQL Editor -> New Query

create table if not exists public.studio_jobs (
  id uuid primary key default gen_random_uuid(),
  topic text not null default '',
  content_mode text not null default 'facttechz',
  channel_id text not null default 'channel_04',
  yt_privacy text not null default 'unlisted',
  status text not null default 'queued', -- queued | running | completed | failed
  github_run_id text,
  error_message text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.studio_videos (
  id uuid primary key default gen_random_uuid(),
  job_id uuid references public.studio_jobs(id) on delete set null,
  channel_id text not null default 'channel_04',
  content_mode text not null default 'facttechz',
  topic text not null,
  title text not null,
  hook text,
  script_text text,
  llm_source text,
  duration_sec double precision default 0,
  file_size_mb double precision default 0,
  qa_score double precision default 0,
  virality_score double precision default 0,
  video_url text not null,
  thumbnail_url text,
  storage_path text,
  youtube_url text,
  github_run_number text,
  created_at timestamptz not null default now()
);

create table if not exists public.topic_history (
  id bigserial primary key,
  topic text not null,
  content_mode text not null default 'facttechz',
  source text default 'autopilot',
  created_at timestamptz not null default now()
);

create index if not exists idx_studio_videos_created on public.studio_videos (created_at desc);
create index if not exists idx_studio_jobs_created on public.studio_jobs (created_at desc);

-- Unified V2 Settings Cascade + Live Pipeline Telemetry + Category Publishing Extensions
create table if not exists public.studio_settings (
  id text primary key default 'default',
  settings_json jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);

create table if not exists public.pipeline_runs (
  run_id text primary key,
  job_id uuid,
  github_run_id text,
  trigger_source text default 'cli',
  action text default 'auto_render',
  niche text default '',
  topic text default '',
  style text default 'auto',
  status text default 'running',
  current_phase text default 'radar_scan',
  current_step text default '',
  payload_json jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);

alter table if exists public.produced_videos add column if not exists topic_key text;
create unique index if not exists idx_produced_videos_topic_key on public.produced_videos (topic_key) where topic_key is not null;

-- Create public Storage bucket `shorts-vault` (for direct browser playback & IG Reels HTTPS URL)
insert into storage.buckets (id, name, public)
values ('shorts-vault', 'shorts-vault', true)
on conflict (id) do update set public = true;

-- Allow public read on shorts-vault objects (uploads use Service Role Key from GitHub Actions)
drop policy if exists "Public read shorts-vault" on storage.objects;
create policy "Public read shorts-vault"
on storage.objects for select
using (bucket_id = 'shorts-vault');

CREATE TABLE IF NOT EXISTS channel_credentials (
    key TEXT PRIMARY KEY,
    platform TEXT NOT NULL,
    niche TEXT NOT NULL,
    account_name TEXT DEFAULT '',
    account_handle TEXT DEFAULT '',
    account_id TEXT DEFAULT '',
    access_token TEXT DEFAULT '',
    refresh_token TEXT DEFAULT '',
    updated_at TIMESTAMPTZ DEFAULT now()
);
ALTER TABLE channel_credentials ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS intel_feed (
    story_key TEXT PRIMARY KEY,
    niche TEXT NOT NULL,
    region TEXT DEFAULT 'IN',
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    summary TEXT DEFAULT '',
    sources_json JSONB DEFAULT '[]'::jsonb,
    heat_score INTEGER DEFAULT 1,
    image_urls_json JSONB DEFAULT '[]'::jsonb,
    video_urls_json JSONB DEFAULT '[]'::jsonb,
    published_at TEXT DEFAULT '',
    scraped_at TIMESTAMPTZ DEFAULT now()
);
