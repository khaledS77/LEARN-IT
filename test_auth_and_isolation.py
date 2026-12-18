from conftest import register_and_login


def test_register_login_and_me(client):
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Aarav Kumar",
            "email": "aarav@example.com",
            "password": "password123",
            "target_exam": "GATE CS",
            "daily_study_hours": 4.0,
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert "access_token" in data
    assert data["user"]["email"] == "aarav@example.com"

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Aarav Kumar",
            "email": "aarav@example.com",
            "password": "password123",
        },
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "aarav@example.com", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    # Valid login
    login = client.post(
        "/api/auth/login",
        json={"email": "aarav@example.com", "password": "password123"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["full_name"] == "Aarav Kumar"

    # Unauthenticated /me fails
    assert client.get("/api/auth/me").status_code == 401


def test_user_data_isolation(client):
    headers_a = register_and_login(client, "usera@example.com", "User A")
    headers_b = register_and_login(client, "userb@example.com", "User B")

    sample_txt = (
        b"Fourier Transform: Converts a time-domain signal into its frequency-domain representation.\n"
        b"Nyquist Theorem: Sampling rate must be at least twice the highest frequency component.\n"
        b"Convolution: Mathematical operation combining two signals to form a third signal."
    )
    upload = client.post(
        "/api/documents/upload",
        headers=headers_a,
        files={"file": ("signals.txt", sample_txt, "text/plain")},
        data={"title": "Signals Notes", "subject": "Signals and Systems"},
    )
    assert upload.status_code == 201
    doc_id = upload.json()["id"]

    # User B cannot view or delete User A's document
    assert client.get(f"/api/documents/{doc_id}", headers=headers_b).status_code == 403
    assert client.delete(f"/api/documents/{doc_id}", headers=headers_b).status_code == 403
    assert client.get("/api/documents", headers=headers_b).json() == []

    # User B cannot generate summary from User A's document
    sum_resp = client.post(
        "/api/summaries/generate",
        headers=headers_b,
        json={"document_id": doc_id, "summary_type": "short"},
    )
    assert sum_resp.status_code == 403
