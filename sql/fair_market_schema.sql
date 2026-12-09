create extension if not exists vector;

create table prices (
  id bigserial primary key,
  crop text not null, market text, district text,
  date date not null, price_type text default 'retail',
  price numeric not null, unit text default 'KG', source text,
  lat numeric, lon numeric
);
create index on prices (crop, date desc);

create table fair_prices (
  id bigserial primary key,
  crop text not null,
  level text not null check (level in ('producer','wholesale','retail')),
  price numeric not null, unit text default 'KG', date date, source text
);

create table documents (
  id bigserial primary key,
  content text not null, source text, embedding vector(384)
);
create index on documents using hnsw (embedding vector_cosine_ops);

create or replace function match_documents(query_embedding vector(384), match_count int default 3)
returns table (id bigint, content text, source text, similarity float)
language sql stable as $$
  select id, content, source, 1 - (embedding <=> query_embedding)
  from documents order by embedding <=> query_embedding limit match_count;
$$;

create table queries (
  id bigserial primary key, created_at timestamptz default now(),
  question text, crop text, offer numeric, verdict text
);

create table sync_log (source text primary key, fetched_at timestamptz default now());
