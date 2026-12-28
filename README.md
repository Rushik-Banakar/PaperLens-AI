# PaperLens AI

[![Tests](https://github.com/Rushik-Banakar/PaperLens-AI/actions/workflows/tests.yml/badge.svg)](https://github.com/Rushik-Banakar/PaperLens-AI/actions/workflows/tests.yml)

**Understand AI research papers, instead of just reading them.** PaperLens AI turns a PDF into a clean article, answers questions with links to the exact passage, and helps you build the method in PyTorch.

### [Try the live demo](https://paperlens-ai-rushik.vercel.app) (no account needed)

![The reader with a paper on the left and an answer with sources on the right](docs/images/reader-chat.jpg)

## What it does

| | |
|---|---|
| **Chat with sources** | Answers link to the exact passages in the paper. Invented citations are removed. |
| **Research-to-Code** | An agent plans a part of the method, writes PyTorch code, checks it and corrects its mistakes. |
| **Compare papers** | Two to five papers side by side, also as a PDF. Results are only compared for the same dataset and metric. |
| **Knowledge graph** | The concepts in your papers and what to learn first. |
| **Explanations and summaries** | Technical terms, explained in the context of the paper and at your level. |
| **Equations and figures** | A model that can see reads the picture. Our own code calculates the examples and checks the numbers. |
| **Paper discovery** | Searches arXiv and OpenAlex, and orders the results with a small local model. |
| **Notes and learning memory** | Optional, visible and deletable. |

<table>
<tr>
<td width="33%"><img src="docs/images/research-to-code.jpg" alt="Research-to-Code: a roadmap and a step with sources"></td>
<td width="33%"><img src="docs/images/compare.jpg" alt="Two papers compared side by side"></td>
<td width="33%"><img src="docs/images/knowledge-graph.jpg" alt="Knowledge graph of the concepts in three papers"></td>
</tr>
<tr>
<td align="center">Research-to-Code</td>
<td align="center">Compare papers</td>
<td align="center">Knowledge graph</td>
</tr>
</table>

## How it is built

```mermaid
flowchart LR
    B[Browser] --> W[Next.js]
    W --> A[FastAPI]
    A --> D[(PostgreSQL<br>pgvector)]
    A --> G[Free models at Groq]
    K[Worker] --> D
    K --> P[PDF parser<br>no network, no passwords]
```

**Frontend:** Next.js, React, TypeScript, Tailwind CSS. **Backend:** Python, FastAPI, SQLAlchemy, PostgreSQL with pgvector. **AI:** LangGraph, local embedding and ranking models, free models at Groq. **Operation:** Docker, GitHub Actions, Vercel, Neon.

The chat and the code agent are LangGraph graphs.

**Chat:**

```mermaid
flowchart LR
    S[Search] --> E{Weak result?}
    E -- yes, once --> R[Rephrase] --> S
    E -- no --> X[Write the answer] --> C[Keep only real citations]
```

**Research-to-Code:**

```mermaid
flowchart LR
    F[Find passages] --> L[Plan] --> M{Detail missing?}
    M -- yes --> U[Search for it] --> O[Write code]
    M -- no --> O --> H{Mistakes?}
    H -- yes, at most twice --> Y[Correct] --> H
    H -- no --> Z[Save]
```

Some decisions behind it:

- **Code checks the AI.** Citations, numbers, calculations and the written Python are checked by normal code. Generated code is read, never run.
- **PDFs are not trusted.** The parser runs in a container without network and passwords.
- **Users are separated by the database.** PostgreSQL row-level security applies even if a query in the code forgets the owner.
- **No costs.** Everything runs on free plans, with limits per user and a backup model.

More: [how each part works](docs/HOW_IT_WORKS.md), [architecture](docs/SYSTEM_ARCHITECTURE.md), [decisions and their reasons](docs/DECISION_LOG.md).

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

The demo papers are [ReAct](https://arxiv.org/abs/2210.03629) (Yao et al.), [Self-RAG](https://arxiv.org/abs/2310.11511) (Asai et al.) and [Direct Preference Optimization](https://arxiv.org/abs/2305.18290) (Rafailov et al.), all under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). PaperLens AI changed their layout and added AI texts. The screenshots show parts of them.

## Folders

| Folder | Contents |
|---|---|
| `apps/web` | Next.js frontend |
| `backend` | FastAPI backend, the worker, and their tests |
| `parser` | Reads PDFs in a sealed container |
| `scripts` | Prepares the database of the online demo |
| `evals` | Measures the AI quality with real papers |
| `docs` | Product, design and technical documents |
