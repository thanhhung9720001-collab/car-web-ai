def register(client, email="sv@test.com"):
    return client.post(
        "/auth/register",
        json={"email": email, "password": "Matkhau123"},
    )


def test_register_success(client):
    response = register(client)
    assert response.status_code == 201
    assert response.json()["email"] == "sv@test.com"


def test_register_duplicate_email(client):
    register(client)
    response = register(client)
    assert response.status_code == 409


def test_login_success(client):
    register(client)
    response = client.post(
        "/auth/login",
        data={"username": "sv@test.com", "password": "Matkhau123"},
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"


def test_login_wrong_password(client):
    register(client)
    response = client.post(
        "/auth/login",
        data={"username": "sv@test.com", "password": "sai"},
    )
    assert response.status_code == 401

def test_me_without_token(client):
    response = client.get("/auth/me")
    assert response.status_code == 401


def test_me_with_token(client):
    register(client)
    login_response = client.post(
        "/auth/login",
        data={"username": "sv@test.com", "password": "Matkhau123"},
    )
    token = login_response.json()["access_token"]

    response = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["email"] == "sv@test.com"