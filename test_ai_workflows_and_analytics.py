from datetime import date, timedelta
from conftest import register_and_login


SAMPLE_STUDY_TEXT = (
    "Signals and Systems Revision Notes\n"
    "Fourier Transform: Converts a time-domain signal into its frequency-domain spectrum.\n"
    "Laplace Transform: Generalizes the Fourier transform for analyzing linear time-invariant systems and stability.\n"
    "Nyquist Sampling Theorem: A bandlimited continuous-time signal can be perfectly reconstructed if sampled at more than twice its highest frequency.\n"
    "Linear Time-Invariant System: A system whose output is linear with respect to input and whose behavior does not shift over time.\n"
    "Impulse Response: The output of a system when presented with a Dirac delta impulse input.\n"
    "Convolution: An integral operation combining an input signal with a system impulse response to compute the output.\n"
)


def _upload_sample_doc(client, headers):
    resp = client.post(
        "/api/documents/upload",
        headers=headers,
        files={"file": ("signals_notes.txt", SAMPLE_STUDY_TEXT.encode("utf-8"), "text/plain")},
        data={"title": "Signals and Systems", "subject": "Signals and Systems"},
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def test_summaries_flashcards_quizzes_planner_and_analytics(client):
    headers = register_and_login(client, "scholar@example.com")
    doc_id = _upload_sample_doc(client, headers)

    # 1. Generate Summary
    sum_resp = client.post(
        "/api/summaries/generate",
        headers=headers,
        json={"document_id": doc_id, "summary_type": "exam_notes"},
    )
    assert sum_resp.status_code == 201
    sum_data = sum_resp.json()
    assert sum_data["source_mode"] == "demo"
    assert sum_data["insufficient_content"] is False
    assert len(sum_data["definitions"]) >= 1

    # 2. Generate and Update Flashcards
    fc_resp = client.post(
        "/api/flashcards/generate",
        headers=headers,
        json={"document_id": doc_id, "count": 5, "topic": "Signals and Systems"},
    )
    assert fc_resp.status_code == 201
    cards = fc_resp.json()
    assert len(cards) == 5

    upd_fc = client.put(
        f"/api/flashcards/{cards[0]['id']}",
        headers=headers,
        json={"difficulty_tag": "difficult", "mark_reviewed": True},
    )
    assert upd_fc.status_code == 200
    assert upd_fc.json()["difficulty_tag"] == "difficult"
    assert upd_fc.json()["review_count"] == 1

    # 3. Generate Quiz & Verify Answers Are Hidden on GET
    quiz_resp = client.post(
        "/api/quizzes/generate",
        headers=headers,
        json={
            "document_id": doc_id,
            "topic": "Signals and Systems",
            "num_questions": 4,
            "difficulty": "medium",
            "question_types": ["mcq", "true_false", "short_answer"],
        },
    )
    assert quiz_resp.status_code == 201
    quiz = quiz_resp.json()
    assert len(quiz["questions"]) == 4
    for q in quiz["questions"]:
        assert "correct_answer" not in q
        assert "explanation" not in q

    # Submit wrong answers intentionally to trigger <60% weak topic detection
    submit_resp = client.post(
        f"/api/quizzes/{quiz['id']}/submit",
        headers=headers,
        json={
            "answers": [
                {"question_id": q["id"], "user_answer": "Definitely wrong answer"}
                for q in quiz["questions"]
            ],
            "time_spent_seconds": 120,
        },
    )
    assert submit_resp.status_code == 201
    eval_data = submit_resp.json()
    assert eval_data["score"] == 0.0
    assert eval_data["incorrect_count"] == 4
    assert all("correct_answer" in a and "explanation" in a for a in eval_data["answers"])

    # 4. Analytics reflects real DB state & flags weak topic
    weak_resp = client.get("/api/analytics/weak-topics", headers=headers)
    assert weak_resp.status_code == 200
    weak_data = weak_resp.json()
    assert len(weak_data["weak_topics"]) == 1
    assert weak_data["weak_topics"][0]["topic"] == "Signals and Systems"
    assert any("Signals and Systems" in r["recommendation"] for r in weak_data["recommendations"])

    # 5. Study Planner respects daily_hours cap and updates study_minutes on task completion
    exam_dt = (date.today() + timedelta(days=5)).isoformat()
    sched_resp = client.post(
        "/api/schedules/generate",
        headers=headers,
        json={
            "exam_date": exam_dt,
            "daily_hours": 2.0,
            "subjects": ["Signals and Systems", "DBMS"],
            "topics": ["Fourier Transform", "Normalization"],
            "difficulty": "medium",
            "weak_topics": [],
        },
    )
    assert sched_resp.status_code == 201
    sched = sched_resp.json()
    assert "Signals and Systems" in sched["weak_topics"]

    # Verify per-day duration never exceeds 2.0 hours (120 mins)
    minutes_per_day = {}
    for t in sched["tasks"]:
        minutes_per_day[t["task_date"]] = minutes_per_day.get(t["task_date"], 0) + t["duration_minutes"]
    assert all(total <= 120 for total in minutes_per_day.values())

    # Complete first task and verify overview updates
    first_task = sched["tasks"][0]
    complete_resp = client.put(
        f"/api/tasks/{first_task['id']}",
        headers=headers,
        json={"is_completed": True},
    )
    assert complete_resp.status_code == 200
    assert complete_resp.json()["is_completed"] is True

    overview = client.get("/api/analytics/overview", headers=headers).json()
    assert overview["total_documents"] == 1
    assert overview["total_summaries"] == 1
    assert overview["total_flashcards"] == 5
    assert overview["total_quizzes_completed"] == 1
    assert overview["completed_tasks_count"] == 1
