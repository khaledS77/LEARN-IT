import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure backend package is importable
BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = "sqlite:///./test_studyai.db"
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only"
os.environ["LLM_PROVIDER"] = "demo"
os.environ["UPLOAD_DIR"] = str(Path(__file__).resolve().parent / "test_uploads")

from app.core.config import settings
from app.database.session import Base, get_db
from app.main import app


SQLALCHEMY_TEST_URL = "sqlite:///./test_studyai.db"
test_engine = create_engine(SQLALCHEMY_TEST_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def reset_database():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    yield
    Base.metadata.drop_all(bind=test_engine)
    for f in settings.upload_path.glob("*"):
        try:
            f.unlink()
        except OSError:
            pass


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def register_and_login(client: TestClient, email: str, full_name: str = "Test Student", password: str = "secret123"):
    resp = client.post(
        "/api/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": password,
            "target_exam": "B.Tech Sem 6",
            "daily_study_hours": 3.0,
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
