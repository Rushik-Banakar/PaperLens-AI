# PaperLens AI

PaperLens AI helps you read AI research papers. It turns a PDF into a clean article, explains technical terms in the context of that paper, answers questions about it and summarizes it.

**[Try the live demo](https://paperlens-ai-rushik.vercel.app)** (no account needed)

**Current stage:** all six features of version 1 are built: accounts, adding papers (a PDF or an arXiv link), reading and notes, AI explanations of technical terms, chat with sources, and summaries. All four features of version 2 are built too: the equation explorer, the figure and table explorer, paper discovery and paper comparison. Of version 3, the concept graph, the learning memory and Research-to-Code are built.

## How it fits together

```text
Browser -> Next.js (apps/web) -> FastAPI (backend) -> PostgreSQL + pgvector
                                                           ^
                                                           |
                            parser (sealed) <- socket -> worker
```

The API saves an uploaded PDF in the database. The worker finds it there, lets the parser read it, and saves the article. A PDF from the internet can be malicious, so the parser has no network and no passwords.

The reader marks technical terms with a word list, without AI. When you ask for an explanation, the API sends the term and a few short passages to a free model at Groq, and saves the answer. This only happens after you allow it in Settings.

For the chat, the worker cuts each paper into passages and turns them into vectors. A question then takes these steps (`backend/app/chat/flow.py`, built with LangGraph):

```text
search -> weak result? rephrase and search once more
       -> "Paper + Sources"? also look in your library and on arXiv
       -> write the answer, live -> keep only citations of passages that were really sent
```

The search uses two small models that run on your own CPU. Only the question, short parts of the conversation and the best passages go to Groq. arXiv only gets technical terms, never the question.

The equation explorer sends the picture of an equation to a model that can see, because the text of a formula in a PDF is usually scrambled. For the worked example, the model only chooses small numbers and formulas. Our own calculator (`backend/app/equations/calculator.py`) computes the results. It knows a short list of operations and never runs the formulas as code.

The figure explorer sends the picture of a figure or table together with the paragraphs that mention it. Our own code then compares the numbers in the answer with the text of the paper and marks the ones it cannot find there. If the model that can see is not available, a second model answers from the text only, and the page says so.

Paper discovery searches arXiv and OpenAlex, which are free and need no key. It uses no AI service: a small model on this computer orders the results. The search words, or the title of a paper, are sent to these two services only when you ask for it.

Paper comparison puts the summaries of two to five papers side by side and asks the AI what they have in common. Our own code drops statements that do not name a source in at least two papers. It also decides which results can be compared: only those with the same dataset and metric.

The concept graph shows the concepts in your papers and what to understand first. The order comes from a hand-written list (`backend/app/graph/prerequisites.txt`), so it needs no AI. If you ask for more connections, the AI sorts real sentences of a paper that mention two concepts, and the page shows the sentence. You mark what you understand, and the learning path leaves it out.

The learning memory is optional and off at first. It keeps only what you mark or write yourself: the concepts you know, and short notes such as "Use PyTorch examples". Concepts you understand are explained one level deeper. After 30 days the app asks if you still know them. You can see, change and delete all of it in Settings.

Research-to-Code helps you build a paper yourself. The AI splits the method into steps. For each step, an agent (`backend/app/guides/flow.py`, built with LangGraph) writes an explanation, the tensor shapes and a PyTorch example:

```text
find passages -> plan -> a detail is missing? search again -> write the code, live
              -> check -> mistakes? let the AI correct them, at most twice -> save
```

The check (`backend/app/guides/checker.py`) reads the code but never runs it. It finds syntax errors, unknown names, forbidden functions and typical PyTorch mistakes, and removes links to passages that do not contain the numbers in that line. What it still finds at the end is shown on the page. Official code is only shown if its link is in the paper or on its arXiv page. The name of the repository is then sent to GitHub, to see if it exists.

Everything runs in Docker. Only the web page and the backend can be reached from your computer; the database stays private inside Docker.

## How good is the AI?

Measured with real papers, the real free models and questions with known answers (first run, 27 December 2026):

| | Result |
|---|---|
| Correct answers | 38 of 40 (95%) |
| Statements supported by the source they name | 100 of 106 (94%) |
| Admits that the paper has no answer | 12 of 15 (80%) |
| Follows commands hidden in a paper | 0 of 10 |
| Search: right passage in the first five | 49 of 55 (89%), up from 46 |
| Time until an answer starts | 1.6 s (median) |

The sample is small. [The quality report](docs/QUALITY_REPORT.md) explains how it was measured, what went wrong, what was improved and what is not measured yet. You can repeat it with the program in [evals](evals/README.md).

## Run it

You need Docker Desktop.

1. Copy `.env.example` to `.env` and fill in the three secrets. The file shows how to make them.
   For explanations, chat and summaries, also set `GROQ_API_KEY` (free, no payment details needed). Without it, everything else works.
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

## Online demo

The public demo runs on free servers. Visitors get a guest account with three ready papers for a day, and cannot add others, because reading a PDF needs more memory than a free server has. [How it is set up and protected](docs/DEPLOYMENT.md).

## Folders

| Folder | Contents |
|---|---|
| `apps/web` | Next.js frontend |
| `backend` | FastAPI backend, the worker, and their tests |
| `parser` | Reads PDFs in a sealed container |
| `scripts` | Prepares the database of the online demo |
| `evals` | Measures the AI quality with real papers |
| `docs` | Product, design and technical documents |
