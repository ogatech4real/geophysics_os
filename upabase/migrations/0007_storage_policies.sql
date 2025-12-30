-- Buckets (private)
insert into storage.buckets (id, name, public)
values
  ('datasets-raw', 'datasets-raw', false),
  ('datasets-norm', 'datasets-norm', false),
  ('artifacts', 'artifacts', false)
on conflict (id) do nothing;

-- Storage object RLS policies
-- Rule: authenticated users can only access objects under their uid prefix.
-- Path must start with: {auth.uid()}/...

drop policy if exists "user_prefix_read" on storage.objects;
create policy "user_prefix_read"
on storage.objects for select
to authenticated
using (
  bucket_id in ('datasets-raw','datasets-norm','artifacts')
  and (name like (auth.uid()::text || '/%'))
);

drop policy if exists "user_prefix_write" on storage.objects;
create policy "user_prefix_write"
on storage.objects for insert
to authenticated
with check (
  bucket_id in ('datasets-raw','datasets-norm','artifacts')
  and (name like (auth.uid()::text || '/%'))
);

drop policy if exists "user_prefix_update" on storage.objects;
create policy "user_prefix_update"
on storage.objects for update
to authenticated
using (
  bucket_id in ('datasets-raw','datasets-norm','artifacts')
  and (name like (auth.uid()::text || '/%'))
)
with check (
  bucket_id in ('datasets-raw','datasets-norm','artifacts')
  and (name like (auth.uid()::text || '/%'))
);

drop policy if exists "user_prefix_delete" on storage.objects;
create policy "user_prefix_delete"
on storage.objects for delete
to authenticated
using (
  bucket_id in ('datasets-raw','datasets-norm','artifacts')
  and (name like (auth.uid()::text || '/%'))
);
