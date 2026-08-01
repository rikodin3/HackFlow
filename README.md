# HackFlow

HackFlow is an AI-assisted platform for hackathon participants. It helps people discover relevant events, find complementary teammates, turn an idea into an achievable project plan, and collaborate in a shared workspace through submission.

The application is a React single-page app backed by a FastAPI API, PostgreSQL, and WebSockets.

## What you can do

- **Discover hackathons:** receive ranked, personalized hackathon recommendations and review recommendation history.
- **Build a strong team:** create teams, manage members and roles, invite people with shareable links, and browse teams seeking collaborators.
- **Match skills intelligently:** create a semantic profile from skills and interests, see teams that need your strengths, identify team role gaps, and surface suitable free agents.
- **Plan with AI:** capture hackathon requirements, assess project feasibility, generate a blueprint and task board, allocate work across teammates, and chat with a project copilot.
- **Collaborate in one workspace:** manage ideas and votes, tasks, notes with version history, activity feeds, and team presence in real time.
- **Connect GitHub:** link or create project repositories, refresh repository data, and monitor synchronization status.
- **Manage your account:** sign up, verify email, reset passwords, edit profiles, upload avatars, connect OAuth accounts, export personal data, or delete an account.
- **Administer the platform:** authorized admins can manage user roles and statuses and review audit logs.

## Technology

| Area | Stack |
| --- | --- |
| Frontend | React, TypeScript, Vite, Tailwind CSS, React Query, Zustand |
| API | FastAPI, SQLAlchemy, Alembic, Uvicorn |
| Data | PostgreSQL with pgvector |
| AI and matching | LangGraph/LangChain, Groq, sentence-transformers, FAISS, scikit-learn |
| Real-time collaboration | WebSockets |
| Integrations | GitHub and Google OAuth, GitHub repository sync |

## Local development

### Prerequisites

- Node.js and npm
- Python with a virtual environment
- PostgreSQL with the `pgvector` extension available
- A Groq API key for AI-powered planning and recommendations

### Configure the API

Create `hackathon agent/.env` with at least the required settings:

```env
POSTGRES_URL=postgresql://USER:PASSWORD@localhost:5432/hackflow
JWT_SECRET_KEY=replace-with-a-long-random-secret
SECURITY_2FA_KEY=replace-with-a-valid-fernet-key
GROQ_API_KEY=your-groq-api-key
```

`SECURITY_2FA_KEY` must be a valid Fernet key. You can generate one with:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Optional settings include `FRONTEND_URL`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, and SMTP configuration for email delivery.

### Start the API

From `hackathon agent`:

```powershell
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m alembic upgrade head
.\.venv\Scripts\uvicorn src.web.main:app --host 0.0.0.0 --port 8000 --reload
```

The API runs at `http://localhost:8000`. Interactive API documentation is available at `http://localhost:8000/docs` in development.

### Start the frontend

From `frontend`:

```powershell
npm ci
npm run dev
```

Open `http://localhost:5173`. This is the default frontend URL used for CORS, OAuth redirects, and email links.

## Production notes

Build the frontend with `npm run build`, run database migrations, and then start the API with a production server command such as:

```powershell
.\.venv\Scripts\uvicorn src.web.main:app --host 0.0.0.0 --port 8000 --workers 2 --proxy-headers --forwarded-allow-ips="*"
```

For HTTPS deployments, set `ENVIRONMENT=production` and `COOKIE_SECURE=true`. The API will not start without `POSTGRES_URL`, `JWT_SECRET_KEY`, and a valid `SECURITY_2FA_KEY`. Keep `ALLOW_DANGEROUS_DESERIALIZATION=false` unless every FAISS index file is trusted.
