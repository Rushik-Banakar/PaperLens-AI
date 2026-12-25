# PaperLens AI

PaperLens AI helps you read AI research papers. It will turn a PDF into a clean article and explain technical terms in the context of that paper.

**Current stage:** accounts. You can sign up, sign in, set up your profile, change settings and delete your account. Upload, reading and AI features are not built yet.

## How it fits together

```text
Browser -> Next.js (apps/web) -> FastAPI (backend) -> PostgreSQL + pgvector
```

All three run in Docker. Only the web page and the backend can be reached from your computer; the database stays private inside Docker.

## Run it

You need Docker Desktop.

1. Copy `.env.example` to `.env` and fill in the three secrets. The file shows how to make them.
2. Start everything:

   ```powershell
   docker compose up -d --build --wait
   ```

3. Open the web page at `http://localhost:<WEB_PORT>` and the API docs at `http://localhost:<API_PORT>/docs`, using the ports in your `.env`. The page `/status` shows whether the backend and database are working.

Stop it, keeping your data:

```powershell
docker compose down
```

`docker compose down -v` also deletes the database. The password is saved when the database is first created, so changing it in `.env` later does not change it in the database.

## Run the checks

Backend, from `backend` (needs [uv](https://docs.astral.sh/uv/), and Docker for a temporary test database):

```powershell
uv run pytest
uv run ruff check .
```

Frontend, from `apps/web` (needs Node.js 24):

```powershell
npm ci
npm test
npm run typecheck
```

## Folders

| Folder | Contents |
|---|---|
| `apps/web` | Next.js frontend |
| `backend` | FastAPI backend and its tests |
| `docs` | Product, design and technical documents |
