## Performance notes

Tested with ~500,000 documents and ~1,000,000 tag links (seeded with `scripts/seed.sql`).

| Query | Before index | After index |
|---|---|---|
| Newest 20 documents for one user | Seq Scan, ___ ms | Index Scan, ___ ms |
| Delete a tag (FK cascade to document_tags) | Seq Scan, ___ ms | Index Scan, ___ ms |

Takeaways:
- The composite index `(user_id, created_at DESC)` matches the main list query exactly.
- PostgreSQL does not index foreign key columns automatically, and the composite primary key of
  `document_tags` cannot serve lookups by `tag_id`, so that column gets its own index.
- Tags are loaded with `selectin` so listing 20 documents costs 3 queries, not 22.