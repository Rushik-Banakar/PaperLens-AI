# PaperLens AI

PaperLens AI helps you read AI research papers. It will turn a PDF into a clean article and explain technical terms in the context of that paper.

**Current stage:** concept explainer. You can create an account, add papers (a PDF or an arXiv link), read them as clean articles, save notes, and get technical terms explained by AI. Chat and summaries are not built yet.

## How it fits together

```text
Browser -> Next.js (apps/web) -> FastAPI (backend) -> PostgreSQL + pgvector
                                                           ^
                                                           |
                            parser (sealed) <- socket -> worker
```

The API saves an uploaded PDF in the database. The worker finds it there, lets the parser read it, and saves the article. A PDF from the internet can be malicious, so the parser has no network and no passwords.

The reader marks technical terms with a word list, without AI. When you ask for an explanation, the API sends the term and a few short passages to a free model at Groq, and saves the answer. This only happens after you allow it in Settings.

Everything runs in Docker. Only the web page and the backend can be reached from your computer; the database stays private inside Docker.

## Run it

You need Docker Desktop.

1. Copy `.env.example` to `.env` and fill in the three secrets. The file shows how to make them.
   For AI explanations, also set `GROQ_API_KEY` (free, no payment details needed). Without it, everything else works.
2. Start everything:

   ```powershell
   docker compose up -d --build --wait
   ```

   The first build downloads the PDF reading models and takes a while. The parser uses up to 3 GB of memory.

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

PDF parser, from the project folder:

```powershell
docker build -t paperlens-app-parser ./parser
docker run --rm --network none paperlens-app-parser pytest -p no:cacheprovider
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
| `backend` | FastAPI backend, the worker, and their tests |
| `parser` | Reads PDFs in a sealed container |
| `docs` | Product, design and technical documents |
