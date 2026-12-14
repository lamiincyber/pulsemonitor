from fastapi.testclient import TestClient

from app.main import app


def test_register_returns_token_and_user(client: TestClient):
    response = client.post(
        "/api/auth/register",
        json={"email": "Ana@Example.com", "full_name": "Ana Souza", "password": "Senha123"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "ana@example.com"
    assert "password_hash" not in body["user"]


def test_register_duplicate_email_is_conflict(client: TestClient, register):
    register("ana@example.com")
    response = client.post(
        "/api/auth/register",
        json={"email": "ANA@example.com", "full_name": "Outra Ana", "password": "Senha123"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


def test_register_rejects_weak_password(client: TestClient):
    response = client.post(
        "/api/auth/register",
        json={"email": "ana@example.com", "full_name": "Ana", "password": "abcdefgh"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "password"


def test_password_is_stored_hashed(client: TestClient, register, db):
    from app.models import User

    register("ana@example.com", "Senha123")
    user = db.query(User).one()
    assert user.password_hash != "Senha123"
    assert user.password_hash.startswith("$argon2id$")


def test_login_success(client: TestClient, register):
    register("ana@example.com", "Senha123")
    response = client.post(
        "/api/auth/login", json={"email": "ana@example.com", "password": "Senha123"}
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "ana@example.com"


def test_login_wrong_password_and_unknown_email_share_message(client: TestClient, register):
    register("ana@example.com", "Senha123")
    wrong = client.post("/api/auth/login", json={"email": "ana@example.com", "password": "x"})
    unknown = client.post("/api/auth/login", json={"email": "no@example.com", "password": "x"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_protected_route_requires_token(client: TestClient):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/services").status_code == 401


def test_invalid_and_tampered_tokens_are_rejected(client: TestClient, auth):
    token = auth["Authorization"].split()[1]
    tampered = token[:-2] + ("aa" if not token.endswith("aa") else "bb")
    for value in ("garbage", tampered):
        response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {value}"})
        assert response.status_code == 401


def test_password_change_revokes_previous_tokens(client: TestClient, auth):
    response = client.post(
        "/api/account/password",
        json={"current_password": "Senha123", "new_password": "NovaSenha456"},
        headers=auth,
    )
    assert response.status_code == 200
    new_headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=auth).status_code == 401
    assert client.get("/api/auth/me", headers=new_headers).status_code == 200


def test_password_change_requires_current_password(client: TestClient, auth):
    response = client.post(
        "/api/account/password",
        json={"current_password": "errada", "new_password": "NovaSenha456"},
        headers=auth,
    )
    assert response.status_code == 422


def test_password_reset_flow(client: TestClient, register, mailbox):
    register("ana@example.com", "Senha123")
    response = client.post("/api/auth/forgot-password", json={"email": "ana@example.com"})
    assert response.status_code == 202
    assert len(mailbox.messages) == 1
    token = mailbox.messages[0].body.split("token=")[1].split()[0]

    reset = client.post(
        "/api/auth/reset-password", json={"token": token, "new_password": "Recuperada99"}
    )
    assert reset.status_code == 200
    login = client.post(
        "/api/auth/login", json={"email": "ana@example.com", "password": "Recuperada99"}
    )
    assert login.status_code == 200
    reused = client.post(
        "/api/auth/reset-password", json={"token": token, "new_password": "OutraSenha77"}
    )
    assert reused.status_code == 422


def test_forgot_password_does_not_reveal_unknown_email(client: TestClient, mailbox):
    response = client.post("/api/auth/forgot-password", json={"email": "ghost@example.com"})
    assert response.status_code == 202
    assert mailbox.messages == []


def test_login_is_rate_limited(client: TestClient):
    payload = {"email": "ana@example.com", "password": "errada"}
    statuses = [client.post("/api/auth/login", json=payload).status_code for _ in range(12)]
    assert statuses[:10] == [401] * 10
    assert statuses[-1] == 429


def test_login_is_rate_limited_per_account_across_ips(client: TestClient):
    """Rotating source IPs (or spoofing them) must not bypass the per-account limit."""
    payload = {"email": "Ana@Example.com", "password": "errada"}
    statuses = []
    for i in range(12):
        attacker = TestClient(app, client=(f"198.51.100.{i}", 50000))
        statuses.append(attacker.post("/api/auth/login", json=payload).status_code)
    assert statuses[:10] == [401] * 10
    assert statuses[10:] == [429, 429]

    # Another account from a fresh IP is unaffected.
    other = TestClient(app, client=("198.51.100.200", 50000))
    response = other.post(
        "/api/auth/login", json={"email": "bruno@example.com", "password": "errada"}
    )
    assert response.status_code == 401
