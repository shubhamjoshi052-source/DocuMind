from app.main import app
from app.routers.imports import get_wikipedia_client
from app.services.wikipedia import (
    AmbiguousTitleError,
    PageNotFoundError,
    UpstreamError,
    UpstreamTimeoutError,
    WikiSummary,
)

SUMMARY = WikiSummary(
    title="Python (programming language)",
    extract="Python is a high-level programming language.",
    url="https://en.wikipedia.org/wiki/Python_(programming_language)",
)


class FakeWikipedia:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error

    async def fetch_summary(self, title):
        if self.error:
            raise self.error
        return self.result


def use_fake(result=None, error=None):
    app.dependency_overrides[get_wikipedia_client] = lambda: FakeWikipedia(result, error)


async def make_user(client, email, password="mypassword123"):
    await client.post("/auth/register", json={"email": email, "password": password})
    response = await client.post(
        "/auth/login", data={"username": email, "password": password}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def do_import(client, headers, **body):
    return await client.post("/import/wikipedia", json=body, headers=headers)


async def test_import_requires_auth(client):
    use_fake(result=SUMMARY)
    response = await client.post("/import/wikipedia", json={"title": "Python"})
    assert response.status_code == 401


async def test_import_creates_document(client):
    use_fake(result=SUMMARY)
    headers = await make_user(client, "a@example.com")

    response = await do_import(client, headers, title="Python (programming language)")
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Python (programming language)"
    assert "Python is a high-level" in body["content"]
    assert "Source: https://en.wikipedia.org/wiki/" in body["content"]
    assert body["tags"] == ["wikipedia"]


async def test_import_adds_and_normalizes_tags(client):
    use_fake(result=SUMMARY)
    headers = await make_user(client, "a@example.com")

    response = await do_import(
        client, headers, title="Python", tags=["Programming", "Wikipedia"]
    )
    assert response.status_code == 201
    assert response.json()["tags"] == ["programming", "wikipedia"]


async def test_import_page_not_found(client):
    use_fake(error=PageNotFoundError("Nope"))
    headers = await make_user(client, "a@example.com")
    response = await do_import(client, headers, title="Nope")
    assert response.status_code == 404


async def test_import_ambiguous_title(client):
    use_fake(error=AmbiguousTitleError("Python"))
    headers = await make_user(client, "a@example.com")
    response = await do_import(client, headers, title="Python")
    assert response.status_code == 422


async def test_import_timeout_returns_504(client):
    use_fake(error=UpstreamTimeoutError("slow"))
    headers = await make_user(client, "a@example.com")
    response = await do_import(client, headers, title="Python")
    assert response.status_code == 504


async def test_import_upstream_failure_returns_502(client):
    use_fake(error=UpstreamError("down"))
    headers = await make_user(client, "a@example.com")
    response = await do_import(client, headers, title="Python")
    assert response.status_code == 502


async def test_import_rejects_too_many_tags(client):
    use_fake(result=SUMMARY)
    headers = await make_user(client, "a@example.com")
    response = await do_import(
        client, headers, title="Python", tags=[f"tag{i}" for i in range(10)]
    )
    assert response.status_code == 422


async def test_import_rejects_empty_title(client):
    use_fake(result=SUMMARY)
    headers = await make_user(client, "a@example.com")
    response = await do_import(client, headers, title="   ")
    assert response.status_code == 422


async def test_imported_document_is_private(client):
    use_fake(result=SUMMARY)
    headers_a = await make_user(client, "a@example.com")
    headers_b = await make_user(client, "b@example.com")

    doc_id = (await do_import(client, headers_a, title="Python")).json()["id"]

    mine = await client.get(f"/documents/{doc_id}", headers=headers_a)
    theirs = await client.get(f"/documents/{doc_id}", headers=headers_b)
    assert mine.status_code == 200
    assert theirs.status_code == 404