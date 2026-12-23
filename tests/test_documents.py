async def make_user(client, email, password="mypassword123"):
    await client.post("/auth/register", json={"email": email, "password": password})
    response = await client.post(
        "/auth/login", data={"username": email, "password": password}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def create_doc(client, headers, title="Note", content="Some content"):
    return await client.post(
        "/documents", json={"title": title, "content": content}, headers=headers
    )


async def test_create_requires_auth(client):
    response = await client.post("/documents", json={"title": "x", "content": "y"})
    assert response.status_code == 401


async def test_create_document(client):
    headers = await make_user(client, "a@example.com")
    response = await create_doc(client, headers, title="My note")
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "My note"
    assert body["summary"] is None
    assert "user_id" not in body


async def test_create_rejects_empty_title(client):
    headers = await make_user(client, "a@example.com")
    response = await create_doc(client, headers, title="")
    assert response.status_code == 422


async def test_list_returns_only_own_documents(client):
    headers_a = await make_user(client, "a@example.com")
    headers_b = await make_user(client, "b@example.com")
    await create_doc(client, headers_a, title="A's note")
    await create_doc(client, headers_b, title="B's note")

    response = await client.get("/documents", headers=headers_a)
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["title"] == "A's note"


async def test_pagination(client):
    headers = await make_user(client, "a@example.com")
    for i in range(5):
        await create_doc(client, headers, title=f"Doc {i}")

    first = (await client.get("/documents?limit=2&offset=0", headers=headers)).json()
    assert first["total"] == 5
    assert len(first["items"]) == 2
    assert first["items"][0]["title"] == "Doc 4"    # newest first

    last = (await client.get("/documents?limit=2&offset=4", headers=headers)).json()
    assert len(last["items"]) == 1


async def test_pagination_rejects_bad_limit(client):
    headers = await make_user(client, "a@example.com")
    response = await client.get("/documents?limit=1000", headers=headers)
    assert response.status_code == 422


async def test_get_own_document(client):
    headers = await make_user(client, "a@example.com")
    doc_id = (await create_doc(client, headers)).json()["id"]
    response = await client.get(f"/documents/{doc_id}", headers=headers)
    assert response.status_code == 200


async def test_get_other_users_document_returns_404(client):
    headers_a = await make_user(client, "a@example.com")
    headers_b = await make_user(client, "b@example.com")
    doc_id = (await create_doc(client, headers_a)).json()["id"]

    response = await client.get(f"/documents/{doc_id}", headers=headers_b)
    assert response.status_code == 404


async def test_update_own_document(client):
    headers = await make_user(client, "a@example.com")
    doc_id = (await create_doc(client, headers, title="Old")).json()["id"]

    response = await client.patch(
        f"/documents/{doc_id}", json={"title": "New"}, headers=headers
    )
    assert response.status_code == 200
    assert response.json()["title"] == "New"
    assert response.json()["content"] == "Some content"  # untouched


async def test_update_other_users_document_returns_404(client):
    headers_a = await make_user(client, "a@example.com")
    headers_b = await make_user(client, "b@example.com")
    doc_id = (await create_doc(client, headers_a, title="Mine")).json()["id"]

    response = await client.patch(
        f"/documents/{doc_id}", json={"title": "Hacked"}, headers=headers_b
    )
    assert response.status_code == 404

    original = await client.get(f"/documents/{doc_id}", headers=headers_a)
    assert original.json()["title"] == "Mine"


async def test_delete_own_document(client):
    headers = await make_user(client, "a@example.com")
    doc_id = (await create_doc(client, headers)).json()["id"]

    response = await client.delete(f"/documents/{doc_id}", headers=headers)
    assert response.status_code == 204

    response = await client.get(f"/documents/{doc_id}", headers=headers)
    assert response.status_code == 404


async def test_delete_other_users_document_returns_404(client):
    headers_a = await make_user(client, "a@example.com")
    headers_b = await make_user(client, "b@example.com")
    doc_id = (await create_doc(client, headers_a)).json()["id"]

    response = await client.delete(f"/documents/{doc_id}", headers=headers_b)
    assert response.status_code == 404

    still_there = await client.get(f"/documents/{doc_id}", headers=headers_a)
    assert still_there.status_code == 200