-- 1,000 fake users. They cannot log in: the hash is not a real one.
INSERT INTO users (email, hashed_password)
SELECT 'seed' || g || '@example.com', 'not-a-real-hash'
FROM generate_series(1, 1000) AS g
ON CONFLICT (email) DO NOTHING;

-- 500,000 documents spread across those users (500 each), dates over the last year
WITH seed_users AS (
    SELECT id, row_number() OVER (ORDER BY id) AS rn
    FROM users
    WHERE email LIKE 'seed%@example.com'
)
INSERT INTO documents (user_id, title, content, created_at, updated_at)
SELECT su.id,
       'Seed document ' || g,
       repeat(md5(g::text), 8),
       now() - random() * interval '365 days',
       now()
FROM generate_series(1, 500000) AS g
JOIN seed_users su ON su.rn = (g % 1000) + 1;

-- 8 tags per seed user
INSERT INTO tags (user_id, name)
SELECT u.id, t.name
FROM users u
CROSS JOIN (VALUES ('python'), ('fastapi'), ('postgres'), ('docker'),
                   ('aws'), ('testing'), ('ideas'), ('meetings')) AS t(name)
WHERE u.email LIKE 'seed%@example.com'
ON CONFLICT DO NOTHING;

-- 2 tags per document (about 1,000,000 junction rows)
WITH user_tags AS (
    SELECT id, user_id,
           row_number() OVER (PARTITION BY user_id ORDER BY id) - 1 AS idx
    FROM tags
    WHERE user_id IN (SELECT id FROM users WHERE email LIKE 'seed%@example.com')
)
INSERT INTO document_tags (document_id, tag_id)
SELECT d.id, ut.id
FROM documents d
JOIN user_tags ut ON ut.user_id = d.user_id
WHERE d.title LIKE 'Seed document %'
  AND ut.idx IN (d.id % 8, (d.id + 3) % 8)
ON CONFLICT DO NOTHING;

-- Refresh the planner's statistics so it knows the tables are now big
ANALYZE users;
ANALYZE documents;
ANALYZE tags;
ANALYZE document_tags;