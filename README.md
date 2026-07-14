# HackFlow

HackFlow uses a React single-page application and a FastAPI API/WebSocket service.
The legacy server-rendered Jinja interface is no longer part of the application.

## Local development

1. Copy `hackathon agent/.env.example` to `hackathon agent/.env` and provide a
   PostgreSQL URL, a long JWT secret, and a valid Fernet key.
2. Start the API from `hackathon agent`:

   ```powershell
   .\.venv\Scripts\python -m alembic upgrade head
   .\.venv\Scripts\uvicorn src.web.main:app --host 0.0.0.0 --port 8000 --reload
   ```

3. Start the React app from `frontend`:

   ```powershell
   npm ci
   npm run dev
   ```

The local frontend origin is `http://localhost:5173`. It is the default for CORS,
OAuth redirects, and email links.

## Production-style API command

Build the frontend with `npm run build`; do not use the Vite development server.
Run database migrations before starting the API, then use:

```powershell
.\.venv\Scripts\uvicorn src.web.main:app --host 0.0.0.0 --port 8000 --workers 2 --proxy-headers --forwarded-allow-ips="*"
```

The API refuses to start without `POSTGRES_URL`, `JWT_SECRET_KEY`, and a valid
`SECURITY_2FA_KEY`. Set `COOKIE_SECURE=true` and disable public API docs for an
HTTPS deployment. Leave `ALLOW_DANGEROUS_DESERIALIZATION=false` unless every
FAISS index file is trusted.
