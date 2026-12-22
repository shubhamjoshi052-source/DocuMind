EMAIL = "lucky@gmail.com"
PASSWORD = "lucky123"


async def register(client, email=EMAIL, password=PASSWORD):
    return await client.post("/auth/register", json={"email": email, "password": password})


async def login(client, email=EMAIL, password = PASSWORD):
    return await client.post("/auth/login", data={"username": email, "password": password})


async def test_register_success(client):
    response = await register(client)
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == EMAIL
    assert "password" not in body
    assert "hashed_password" not in body


async def test_register_duplicate_email(client):
    await register(client)
    response = await register(client)
    assert response.status_code == 409


async def test_register_short_password(client):
    response = await register(client, password="short")
    assert response.status_code == 422


async def test_register_invalid_email(client):
    response = await register(client, email="not-an-email")
    assert response.status_code == 422

async def test_login_success(client):
    await register(client)
    response = await login(client)
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


async def test_login_wrong_password(client):
    await register(client)
    response = await login(client, password="wrongpassword")
    assert response.status_code == 401


async def test_login_unknown_email(client):
    response = await login(client, email="nobody@example.com")
    assert response.status_code == 401


async def test_me_without_token(client):
    response = await client.get("/auth/me")
    assert response.status_code == 401


async def test_me_with_invalid_token(client):
    response = await client.get("/auth/me", headers={"Authorization": "Bearer garbage"})
    assert response.status_code == 401


async def test_me_with_valid_token(client):
    await register(client)
    token = (await login(client)).json()["access_token"]
    response = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["email"] == EMAIL