-- Deleting the fake users cascades to their documents, tags, and junction rows
DELETE FROM users WHERE email LIKE 'seed%@example.com';
VACUUM ANALYZE;