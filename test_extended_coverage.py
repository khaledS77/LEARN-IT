from datetime import date, timedelta
from unittest.mock import patch

from conftest import register_and_login


STUDY_TEXT = (
    "Database Management Systems Notes\n"
    "Normalization: The process of organizing relational database tables to reduce data redundancy.\n"
    "Primary Key: A minimal set of attributes that uniquely identifies each tuple in a relation.\n"
    "ACID Properties: Atomicity, Consistency, Isolation, and Durability guarantee reliable transactions.\n"
    "B-Tree Index: A balanced tree data structure that maintains sorted data for logarithmic search times.\n"
    "Deadlock Prevention: Techniques ensuring transactions never enter a circular wait state.\n"
)


def test_profile_settings_and_password_change(client):
    headers = register_and_login(client, "profile@example.com", "Original Name", "oldpass123")

    upd = client.put(
        "/api/auth/me",
        headers=headers,
        json={
            "full_name": "Updated Student",
            "target_exam": "GATE 2027",
            "daily_study_hours": 5.5,
            "preferences": {"default_quiz_difficulty": "hard"},
        },
    )
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Updated Student"
    assert upd.json()["preferences"]["default_quiz_difficulty"] == "hard"

    # Wrong current password rejected
    bad_pw = client.post(
        "/api/auth/change-password",
        headers=headers,
        json={"current_password": "wrong", "new_password": "newpass123"},
    )
    assert bad_pw.status_code == 400

    # Valid password change
    ok_pw = client.post(
        "/api/auth/change-password",
        headers=headers,
        json={"current_password": "oldpass123", "new_password": "newpass123"},
    )
    assert ok_pw.status_code == 200

    # Login with new password works
    relogin = client.post(
        "/api/auth/login",
        json={"email": "profile@example.com", "password": "newpass123"},
    )
    assert relogin.status_code == 200


def test_all_summary_types_and_insufficient_material(client):
    headers = register_and_login(client, "summary@example.com")

    # Upload normal doc
    up = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("dbms.txt", STUDY_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "DBMS Notes", "subject": "DBMS"},
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]

    for stype in ("short", "detailed", "important_points", "exam_notes", "key_definitions"):
        res = client.post(
            "/api/summaries/generate",
            headers=headers,
            json={"document_id": doc_id, "summary_type": stype},
        )
        assert res.status_code == 201
        body = res.json()
        assert body["summary_type"] == stype
        assert body["insufficient_content"] is False
        assert len(body["content"]) > 20

    # List & get & delete
    listed = client.get("/api/summaries", headers=headers).json()
    assert len(listed) == 5
    first_id = listed[0]["id"]
    assert client.get(f"/api/summaries/{first_id}", headers=headers).status_code == 200
    assert client.delete(f"/api/summaries/{first_id}", headers=headers).status_code == 200
    assert client.get(f"/api/summaries/{first_id}", headers=headers).status_code == 404

    # Short doc triggers insufficient_content=True
    short_up = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("tiny.txt", b"Only five words here.", "text/plain")},
    )
    assert short_up.status_code == 201
    tiny_sum = client.post(
        "/api/summaries/generate",
        headers=headers,
        json={"document_id": short_up.json()["id"], "summary_type": "short"},
    )
    assert tiny_sum.status_code == 201
    assert tiny_sum.json()["insufficient_content"] is True


def test_correct_quiz_scoring_task_crud_and_performance_metrics(client):
    headers = register_and_login(client, "achiever@example.com")

    up = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("dbms.txt", STUDY_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "DBMS Notes", "subject": "DBMS"},
    )
    doc_id = up.json()["id"]

    # Generate True/False quiz where demo mode creates grounded True statements
    q_resp = client.post(
        "/api/quizzes/generate",
        headers=headers,
        json={
            "document_id": doc_id,
            "topic": "DBMS",
            "num_questions": 3,
            "difficulty": "easy",
            "question_types": ["true_false"],
        },
    )
    assert q_resp.status_code == 201
    quiz = q_resp.json()

    submit = client.post(
        f"/api/quizzes/{quiz['id']}/submit",
        headers=headers,
        json={
            "answers": [{"question_id": q["id"], "user_answer": "True"} for q in quiz["questions"]],
            "time_spent_seconds": 90,
        },
    )
    assert submit.status_code == 201
    assert submit.json()["score"] == 100.0
    assert submit.json()["correct_count"] == 3

    results = client.get(f"/api/quizzes/{quiz['id']}/results", headers=headers)
    assert results.status_code == 200
    assert len(results.json()) == 1

    # Custom task CRUD
    task_resp = client.post(
        "/api/tasks",
        headers=headers,
        json={
            "subject": "DBMS",
            "topic": "Normalization",
            "task_date": date.today().isoformat(),
            "start_time": "10:00",
            "duration_minutes": 60,
            "priority": "high",
        },
    )
    assert task_resp.status_code == 201
    task_id = task_resp.json()["id"]

    upd_task = client.put(
        f"/api/tasks/{task_id}",
        headers=headers,
        json={"is_completed": True, "duration_minutes": 50},
    )
    assert upd_task.status_code == 200
    assert upd_task.json()["is_completed"] is True

    tasks_list = client.get("/api/tasks", headers=headers).json()
    assert len(tasks_list) == 1

    perf = client.get("/api/analytics/performance", headers=headers).json()
    assert perf["total_quizzes_attempted"] == 1
    assert perf["average_score"] == 100.0
    assert perf["highest_score"] == 100.0
    assert perf["completed_study_tasks"] == 1
    assert perf["total_study_minutes"] >= 50

    del_task = client.delete(f"/api/tasks/{task_id}", headers=headers)
    assert del_task.status_code == 200


def test_ai_error_handling_does_not_leak_internals(client):
    from app.services.ai_service import AIRateLimitError, AITimeoutError

    headers = register_and_login(client, "aierr@example.com")
    up = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("dbms.txt", STUDY_TEXT.encode("utf-8"), "text/plain")},
    )
    doc_id = up.json()["id"]

    with patch("app.api.summaries.generate_summary", side_effect=AITimeoutError("Provider timed out.")):
        resp = client.post(
            "/api/summaries/generate",
            headers=headers,
            json={"document_id": doc_id, "summary_type": "short"},
        )
        assert resp.status_code == 504
        assert "timed out" in resp.json()["detail"].lower()

    with patch("app.api.quizzes.generate_quiz", side_effect=AIRateLimitError("Rate limit exceeded.")):
        resp = client.post(
            "/api/quizzes/generate",
            headers=headers,
            json={"document_id": doc_id, "num_questions": 3, "difficulty": "medium"},
        )
        assert resp.status_code == 429
        assert "rate limit" in resp.json()["detail"].lower()
