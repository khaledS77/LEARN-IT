# StudyAI – AI-Powered Personalized Learning and Assessment Platform

StudyAI is a full-stack educational SaaS MVP built with **React + Vite + Tailwind CSS + Recharts** on the frontend and **Python + FastAPI + SQLAlchemy + Alembic + PostgreSQL + LangChain** on the backend.

It helps students prepare for examinations by converting uploaded lecture materials (`.pdf`, `.docx`, `.txt`) into structured AI summaries, interactive flashcards, backend-evaluated practice quizzes, personalized study schedules, and weak-topic performance analytics.

---

## Features

1. **JWT Authentication & Student Isolation**: Secure registration, login, bcrypt password hashing, profile management, and per-user data isolation.
2. **Document Upload & Extraction**: Drag-and-drop upload for PDF (`pypdf`), DOCX (`python-docx`), and TXT files with validation, progress indicator, text preview, and clear OCR-required detection for scanned PDFs.
3. **AI Summary Generator**: Generates Short Summaries, Detailed Summaries, Important Points, Exam-Oriented Notes, and Key Definitions using LangChain chunking & structured Pydantic outputs, with copy, TXT download, and regenerate actions.
4. **Interactive Flashcards**: 3D flip animation, shuffle, next/previous navigation, difficulty tagging (`Easy`, `Difficult`, `Learned`), difficult-card filtering, and revision mastery tracking.
5. **AI Practice Quizzes & Backend Evaluation**: Supports Multiple Choice, True/False, and Short Answer questions across Easy/Medium/Hard difficulties. Correct answers and explanations are withheld during quiz-taking and evaluated strictly on the backend.
6. **Personalized Study Planner**: Generates daily schedules constrained by the student's declared daily hours while prioritizing upcoming exams and weak topics (<60% accuracy), plus custom task CRUD and completion tracking.
7. **Performance Analytics & Weak-Topic Diagnostics**: Recharts visualizations (Weekly Learning Progress, Topic-Wise Accuracy Bar Chart, Quiz Score Trend Line Chart) and data-backed recommendations.

---

## Project Structure

```
StudyAI/
├── backend/
│   ├── alembic/                  # Alembic database migrations
│   ├── app/
│   │   ├── api/                  # FastAPI REST routers
│   │   ├── core/                 # Config, environment settings, JWT & hashing
│   │   ├── database/             # SQLAlchemy engine & session management
│   │   ├── models/               # 11 relational ORM tables
│   │   ├── schemas/              # Pydantic request/response & AI output schemas
│   │   ├── services/             # Document processor & LangChain AI services
│   │   └── main.py               # FastAPI application entrypoint
│   ├── alembic.ini
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── hooks/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── package.json
│   └── vite.config.js
├── tests/                        # Backend integration & unit tests (pytest)
├── uploads/                      # Uploaded study materials
├── .env.example
├── .gitignore
└── README.md
```

---

## Database Schema (11 Tables)

- `users`
- `documents`
- `summaries`
- `flashcards`
- `quizzes`
- `questions`
- `quiz_attempts`
- `quiz_answers`
- `study_schedules`
- `study_tasks`
- `learning_analytics`

---

## Setup & Installation

### Prerequisites

- **Python 3.11+**
- **Node.js 20+** and **npm**
- **PostgreSQL 15+** (or SQLite for quick local testing)

### 1. Configure Environment Variables

Copy `.env.example` to `.env` in the project root:

```bash
cp .env.example .env
```

Update `.env` with your PostgreSQL connection string, a strong `SECRET_KEY`, and your preferred LLM provider (`openai`, `google_genai`, `anthropic`, or `demo` if no API key is set):

```env
DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/studyai
SECRET_KEY=replace-with-a-long-random-secret
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
```

> **Note on Demo Mode:** If no LLM API key is configured, StudyAI automatically activates a clearly labelled **Demo Extraction Mode** that extracts real sentences, terms, and questions deterministically from your uploaded document instead of fabricating live AI outputs.

### 2. Backend Setup

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt

# Run PostgreSQL migrations
alembic upgrade head

# Start FastAPI server (http://localhost:8000)
uvicorn app.main:app --reload --port 8000
```

Interactive OpenAPI / Swagger docs will be available at:
- `http://localhost:8000/docs`
- `http://localhost:8000/redoc`

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api` requests to `http://localhost:8000`.

### 4. Running Tests

Backend tests (from project root with backend virtualenv activated):

```bash
pytest tests -v
```

Frontend production build check:

```bash
cd frontend
npm run build
```
