create extension if not exists vector;

create table if not exists documents (
    id          uuid primary key default gen_random_uuid(),
    title       text not null,
    filename    text not null,
    sha256      text not null,
    embed_model text not null,            -- vectors from different models cannot be compared
    status      text not null default 'processing' check (status in ('processing', 'ready', 'failed')),
    error       text,
    pages       int not null default 0,
    reader      text,                     -- how the text was read, e.g. "text layer", "gemini"
    file        bytea not null,           -- the original, so a citation can open the real page
    created_at  timestamptz not null default now(),
    unique (sha256, embed_model)
);

create table if not exists chunks (
    id          bigint generated always as identity primary key,
    document_id uuid not null references documents (id) on delete cascade,
    page        int not null,
    content     text not null,            -- shown to people and to the model
    search_text text not null,            -- normalised spelling and digits, used for matching
    tsv         tsvector generated always as (to_tsvector('english'::regconfig, search_text)) stored,
    embedding   vector(768) not null
);

create index if not exists chunks_document_idx on chunks (document_id);
create index if not exists chunks_tsv_idx on chunks using gin (tsv);
-- There is no vector index on purpose. Up to tens of thousands of chunks an exact scan is fast
-- and never misses a match. Beyond that, add:
--   create index on chunks using hnsw (embedding vector_cosine_ops);

-- Supabase publishes tables in "public" through its own web API. Row level security with no
-- policies closes that door; this app connects as the owner, so it is not affected.
alter table documents enable row level security;
alter table chunks enable row level security;
