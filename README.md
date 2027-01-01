# DocuMind
<img width="982" height="607" alt="docs" src="https://github.com/user-attachments/assets/a3b8a5fa-5d55-4684-b30a-2c15c6360ca1" />


![CI](https://github.com/shubhamjoshi052-source/DocuMind/actions/workflows/ci.yml/badge.svg)

A notes and knowledge-base REST API. Users register, log in, and store private documents with tags. They can also import article summaries from Wikipedia. Built with FastAPI, async SQLAlchemy, and PostgreSQL.

## Features

- JWT authentication with argon2 password hashing
- Per-user documents: create, list (paginated), read, update, delete
- Tags (many-to-many) with a `?tag=` filter and per-tag document counts
- Ownership enforced inside the SQL query, so one user can never read or change another user's data
- Wikipedia import endpoint that calls an external API with timeouts, retries, and clear error mapping
- Alembic migrations, a Docker Compose stack, and GitHub Actions CI

## Tech stack

Python 3.12 · FastAPI · SQLAlchemy 2 (async) + asyncpg · PostgreSQL 16 · Pydantic v2 · Alembic · httpx · pytest · Docker Compose · GitHub Actions

## Run it

Requires Docker Desktop.

```powershell
copy .env.example .env
# open .env and set SECRET_KEY to a long random value:
python -c "import secrets; print(secrets.token_hex(32))"

docker compose up --build
```

Then open http://localhost:8000/docs. Compose starts PostgreSQL, applies the migrations, and then starts the API.

## Run the tests

```powershell
docker compose up -d db
docker compose exec db psql -U documind -c "CREATE DATABASE documind_test;"
pip install -r requirements.txt
pytest -v
```

The tests use a separate `documind_test` database and never touch development data. No test calls the real internet: the Wikipedia client is tested with `httpx.MockTransport`. CI runs the full suite on every pull request.

## API overview

| Method | Path | Description |
|---|---|---|
| POST | `/auth/register` | Create an account |
| POST | `/auth/login` | Get a JWT access token |
| GET | `/auth/me` | Current user (auth required) |
| POST | `/documents` | Create a document, with optional tags |
| GET | `/documents` | List your documents (`limit`, `offset`, `tag`) |
| GET / PATCH / DELETE | `/documents/{id}` | Read, update, or delete one of your documents |
| GET | `/tags` | Your tags with document counts |
| POST | `/import/wikipedia` | Import a Wikipedia article summary as a document |
| GET | `/health`, `/health/db` | Liveness and database checks |

Interactive documentation is available at `/docs`.

## Design decisions

- **Ownership inside the query.** Lookups filter on `id` *and* `user_id`, so another user's document behaves exactly like a missing one and returns `404`, not `403`. That way the API never reveals which ids exist.
- **`user_id` comes from the token, never from the request body.**
- **Separate schemas for input and output.** The password hash can't leak because it doesn't exist in any response model.
- **Async end to end.** Async SQLAlchemy with asyncpg. Tags load with `selectin`, so a page of 20 documents costs 3 queries instead of 22 (no N+1).
- **Migrations, not `create_all`.** Schema changes are versioned with Alembic.
- **External API hygiene.** The Wikipedia client uses timeouts, retries only temporary failures (timeouts, `429`, `5xx`) with exponential backoff, and maps upstream problems to `502` and `504`. Users supply a title, never a URL, so the server can't be pointed at arbitrary hosts.

## Performance notes

Measured on ~500,000 documents and ~1,000,000 tag links (`scripts/seed.sql`), using `EXPLAIN ANALYZE`:

| Query | Without index | With index |
|---|---|---|
| Newest 20 documents for one user | Seq Scan, ___ ms | Index Scan, ___ ms |
| Delete a tag (foreign key lookup) | Seq Scan, ___ ms | Index Scan, ___ ms |

- The composite index `(user_id, created_at DESC)` matches the list query exactly.
- PostgreSQL does not index foreign keys automatically, and the composite primary key of `document_tags` can't serve lookups by `tag_id`, so that column has its own index.

## Project structure

```
app/
├── main.py            # app and router registration
├── core/              # settings, password hashing, JWT helpers
├── db/                # engine, session, declarative base
├── models/            # SQLAlchemy models
├── schemas/           # Pydantic request/response models
├── routers/           # auth, documents, tags, imports
├── services/          # tag logic, Wikipedia client
└── deps.py            # get_current_user
alembic/               # migrations
tests/                 # pytest suite
scripts/               # seed/unseed SQL for performance testing
```

## What I would add next

- A cloud deployment (the image is ready for ECS or Cloud Run)
- AI features: document summarization and question answering over a user's own documents
- Refresh tokens and rate limiting on the login endpoint
- Full-text search
