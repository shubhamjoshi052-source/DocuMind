async def make_user(client, email, password="mypassword123"):
    await client.post("/auth/register", json={"email": email, "password": password})
    response = await client.post(
        "/auth/login", data={"username": email, "password": password}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def create_doc(client, headers, title="Note", content="Some content", tags=None):
    body = {"title": title, "content": content}
    if tags is not None:
        body["tags"] = tags
    return await client.post("/documents", json=body, headers=headers)


async def test_create_document_normailze_tags(client):
    headers = await make_user(client, "a@example.com")
    response = await create_doc(client, headers, tags=["Python", " python ", "FastAPI"])
    assert response.status_code == 201
    assert response.json()["tags"] == ["fastapi", "python"]


async def test_document_without_tags_has_empty_list(client):
    headers = await make_user(client, "a@example.com")
    response = await create_doc(client, headers)
    assert response.status_code == 201
    assert response.json()["tags"] == []


async def test_too_many_tags_rejected(client):
    headers = await make_user(client, "a@example.com")
    response = await create_doc(client, headers, tags=[f"tag{i}" for i in range(11)])
    assert response.status_code == 422


async def test_empty_tag_rejected(client):
    headers = await make_user(client, "a@example.com")
    response = await create_doc(client, headers, tags=[" "])
    assert response.status_code == 422


async def test_update_replace_tags(client):
    headers = await make_user(client, "a@example.com")
    doc_id = (await create_doc(client, headers, tags=["a", "b"])).json()["id"]

    response = await client.patch(
        f"/documents/{doc_id}", json={"tags": ["c"]}, headers=headers
    )
    assert response.status_code == 200
    assert response.json()["tags"] == ["c"]


async def test_update_without_tags_keeps_them(client):
    headers = await make_user(client, "a@example.com")
    doc_id = (await create_doc(client, headers, tags=["a"])).json()["id"]

    response = await client.patch(
        f"/documents/{doc_id}", json={"title": "New title"}, headers=headers
    )
    assert response.status_code == 200
    assert response.json()["tags"] == ["a"]


async def test_update_with_empty_list_clears_tags(client):
    headers = await make_user(client, "a@example.com")
    doc_id = (await create_doc(client, headers, tags=["a", "b"])).json()["id"]

    response = await client.patch(
        f"/documents/{doc_id}", json={"tags": []}, headers=headers
    )
    assert response.status_code == 200
    assert response.json()["tags"] == []


async def test_filter_by_tag(client):
    headers = await make_user(client, "a@example.com")
    await create_doc(client, headers, title="Python note", tags=["python"])
    await create_doc(client, headers, title="Recipe", tags=["cooking"])
    await create_doc(client, headers, title="Untagged")

    body = (await client.get("/documents?tag=python", headers=headers)).json()
    assert body["total"] == 1
    assert [item["title"] for item in body["items"]] == ["Python note"]


async def test_filter_by_tag_is_case_insensitive(client):
    headers = await make_user(client, "a@example.com")
    await create_doc(client, headers, title="Python note", tags=["python"])

    body = (await client.get("/documents?tag=PYTHON", headers=headers)).json()
    assert body["total"] == 1


async def test_filter_by_unknown_tag_returns_nothing(client):
    headers = await make_user(client, "a@example.com")
    await create_doc(client, headers, tags=["python"])

    body = (await client.get("/documents?tag=nope", headers=headers)).json()
    assert body["total"] == 0
    assert body["items"] == []


async def test_tags_are_private_per_user(client):
    headeres_a = await make_user(client, "a@example.com")
    headers_b = await make_user(client, "b@example.com")
    await create_doc(client, headeres_a, tags=["secret"])

    response = await client.get("/tags", headers=headers_b)
    assert response.status_code == 200
    assert response.json() == []


async def test_same_tag_name_allowed_for_different_users(client):
    headers_a = await make_user(client, "a@example.com")
    headers_b = await make_user(client, "b@example.com")

    response_a = await create_doc(client, headers_a, tags=["python"])
    response_b = await create_doc(client, headers_b, tags=["python"])
    assert response_a.status_code == 201
    assert response_b.status_code == 201


async def test_list_tags_with_counts(client):
    headers = await make_user(client, "a@example.com")
    await create_doc(client, headers, title="One", tags=["python"])
    await create_doc(client, headers, title="Two", tags=["python", "cooking"])

    response = await client.get("/tags", headers=headers)
    assert response.status_code == 200
    assert response.json() == [
        {"name": "cooking", "document_count": 1},
        {"name": "python", "document_count": 2},
    ]