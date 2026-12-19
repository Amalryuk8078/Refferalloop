# ReferLoop — Company Verified Contributor System

| Folder | Stack |
|---|---|
| `backend/` | FastAPI, SQLAlchemy 2, Alembic, PostgreSQL (SQLite fallback), pytest |
| `frontend/` | Next.js 16 (App Router), React 19, Tailwind CSS 4 |

## Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env          # set DATABASE_URL and SECRET_KEY
.venv\Scripts\python scripts\init_db.py   # creates the Postgres DB, runs migrations, seeds demo data
.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs · Tests: `.venv\Scripts\python -m pytest -q`

New migration after changing `app/models.py`:
`.venv\Scripts\alembic revision --autogenerate -m "describe change"` then `.venv\Scripts\alembic upgrade head`.

## Frontend

```powershell
cd frontend
npm install
copy .env.example .env.local    # NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev                     # http://localhost:3000
```

## Demo accounts (seeded, dev only)

| Email | Password | Role |
|---|---|---|
| moderator@referloop.dev | Referloop@123 | Admin / moderator |
| demo@referloop.dev | Referloop@123 | User (not verified) |

With `EXPOSE_DEV_OTP=true` the verification code is shown in the UI; set it to `false` and configure `SMTP_*` in production.
