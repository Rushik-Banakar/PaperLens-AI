# PaperLens AI

[![Tests](https://github.com/Rushik-Banakar/PaperLens-AI/actions/workflows/tests.yml/badge.svg)](https://github.com/Rushik-Banakar/PaperLens-AI/actions/workflows/tests.yml)

**Understand AI research papers, instead of just reading them.** PaperLens AI turns a PDF into a clean article, answers questions with links to the exact passage, and helps you build the method in PyTorch.

### [Try the live demo](https://paperlens-ai-rushik.vercel.app) (look around as a guest, or create an account)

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
| **Paper discovery** | Searches arXiv and OpenAlex, and orders the results with a small local model. One click adds a paper to the library. |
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
<tr>
<td><img src="docs/images/home.jpg" alt="The home page with an example of an explained word"></td>
<td><img src="docs/images/reader-dark.jpg" alt="The reader in dark mode"></td>
<td></td>
</tr>
<tr>
<td align="center">Home page</td>
<td align="center">Dark mode</td>
<td></td>
</tr>
</table>

## What each section does

The website shows the same guide under **What's inside**, and after signing in under **Guide**.

| Section | What it does | How to use it |
|---|---|---|
| **Dashboard** | Your starting page, with the papers you are reading. | Open a paper under Continue Reading to go back to where you stopped. |
| **Research Library** | All your papers. From here you read them, ask questions, and open their summary, figures and code. | Point at a marked word for its meaning, ask the assistant beside the text, or open Research-to-Code. |
| **Discover Papers** | Searches arXiv and OpenAlex for a topic. | Describe the topic, open the results you like, and press Find related papers to go on. |
| **Compare Papers** | Two to five papers side by side: goal, method, data and results. | Choose the papers, ask a question about all of them, or save the report as a PDF. |
| **Knowledge Graph** | A map of the ideas in your papers, and what to learn first. | Click an idea to see its meaning, and follow the arrows from the basics to the harder ideas. |
| **My Notes** | Every note and bookmark that you made while reading. | Select text in a paper and write a note. Here you find it again and jump back to it. |
| **Settings** | Your level, light or dark, and what the AI may remember. | Choose beginner, intermediate or advanced, and allow or stop AI features. |

## How it is built

![Browser to Next.js to FastAPI, which uses PostgreSQL and the models at Groq and Cloudflare. A worker reads PDFs with a sealed parser.](docs/images/architecture.png)

**Frontend:** Next.js, React, TypeScript, Tailwind CSS. **Backend:** Python, FastAPI, SQLAlchemy, PostgreSQL with pgvector. **AI:** LangGraph, local embedding and ranking models, free models at Groq and Cloudflare. **Operation:** Docker, GitHub Actions, Vercel, Neon.

The chat and the code agent are LangGraph graphs.

**Chat:**

![Search, rephrase once if the result is weak, write the answer, keep only real citations](docs/images/chat-flow.png)

**Research-to-Code:**

![Find passages, plan, search for a missing detail, write code, check it and correct it at most twice, save](docs/images/code-agent.png)

Some decisions behind it:

- **Code checks the AI.** Citations, numbers, calculations and the written Python are checked by normal code. Generated code is read, never run.
- **PDFs are not trusted.** The parser runs in a container without network and passwords.
- **Users are separated by the database.** PostgreSQL row-level security applies even if a query in the code forgets the owner.
- **No costs.** Everything runs on free plans, with limits per user. If one AI provider is used up or down, another one takes over.
- **Nothing is asked twice.** The meanings of 271 common terms were written once and are used for everyone. Other meanings are used again in all papers of a user.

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
   For explanations, chat and summaries, also set `GROQ_API_KEY` (free, no payment details needed). Without it, everything else works. A free Cloudflare account can be a second provider: set `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`.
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

The public demo runs on free servers. Visitors get a guest account with three ready papers for a day, and can add others from arXiv. Uploading a PDF only works in the version you run yourself, because reading one needs more memory than a free server has. Online, the app reads arXiv's web version of a paper instead. [How it is set up and protected](docs/DEPLOYMENT.md).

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
