# How PaperLens AI works

```text
Browser -> Next.js (apps/web) -> FastAPI (backend) -> PostgreSQL + pgvector
                                                           ^
                                                           |
                            parser (sealed) <- socket -> worker
```

The API saves an uploaded PDF in the database. The worker finds it there, lets the parser read it, and saves the article. A PDF from the internet can be malicious, so the parser has no network and no passwords.

The reader marks technical terms with a word list, without AI. "Dropout" means the same in every paper, so the general meanings of these terms were written once (`backend/app/concepts/meanings.json`) and appear at once, for everyone and without AI. A button asks what the term does in this paper. Only then the API sends the term and a few short passages to a free model. For other terms, the API asks the model for both, and uses the meaning again in your other papers. Words that you select yourself are never shared. All of this only happens after you allow it in Settings.

There are two AI providers with free plans, Groq and Cloudflare (`backend/app/ai/gateway.py`). If a model is used up or does not answer, the next one is asked:

```text
text      Groq main model -> Groq backup -> Cloudflare -> small Groq backup
pictures  Groq main model -> the same model at Cloudflare -> backups, which only see the text
code      Groq main model -> the same model at Cloudflare
```

Without the settings for Cloudflare, only Groq is used.

For the chat, the worker cuts each paper into passages and turns them into vectors. A question then takes these steps (`backend/app/chat/flow.py`, built with LangGraph):

```text
search -> weak result? rephrase and search once more
       -> "Paper + Sources"? also look in your library and on arXiv
       -> write the answer, live -> keep only citations of passages that were really sent
```

A question about the whole paper, like "What are the main results?", always gets the abstract and the conclusion too.

The search uses two small models that run on your own CPU. Only the question, short parts of the conversation and the best passages go to the AI provider. arXiv only gets technical terms, never the question.

The equation explorer sends the picture of an equation to a model that can see, because the text of a formula in a PDF is usually scrambled. For the worked example, the model only chooses small numbers and formulas. Our own calculator (`backend/app/equations/calculator.py`) computes the results. It knows a short list of operations and never runs the formulas as code.

The figure explorer sends the picture of a figure or table together with the paragraphs that mention it. Our own code then compares the numbers in the answer with the text of the paper and marks the ones it cannot find there. If the model that can see is not available, another model answers from the text only, and the page says so.

Paper discovery searches arXiv and OpenAlex, which are free and need no key. It uses no AI service: a small model on this computer orders the results. The search words, or the title of a paper, are sent to these two services only when you ask for it.

Paper comparison puts the summaries of two to five papers side by side and asks the AI what they have in common. Our own code drops statements that do not name a source in at least two papers. It also decides which results can be compared: only those with the same dataset and metric.

The concept graph shows the concepts in your papers and what to understand first. The order comes from a hand-written list (`backend/app/graph/prerequisites.txt`), so it needs no AI. If you ask for more connections, the AI sorts real sentences of a paper that mention two concepts, and the page shows the sentence. You mark what you understand, and the learning path leaves it out.

The learning memory is optional and off at first. It keeps only what you mark or write yourself: the concepts you know, and short notes such as "Use PyTorch examples". Concepts you understand are explained one level deeper. After 30 days the app asks if you still know them. You can see, change and delete all of it in Settings.

Research-to-Code helps you build a paper yourself. The AI splits the method into steps. For each step, an agent (`backend/app/guides/flow.py`, built with LangGraph) writes an explanation, the tensor shapes and a PyTorch example:

```text
find passages -> plan -> a detail is missing? search again -> write the code, live
              -> check -> mistakes? let the AI correct them, at most twice -> save
```

The check (`backend/app/guides/checker.py`) reads the code but never runs it. It finds syntax errors, unknown names, forbidden functions and typical PyTorch mistakes, and removes links to passages that do not contain the numbers in that line. What it still finds at the end is shown on the page. It cannot see wrong mathematics. In a test, the smaller backup model invented a formula, so only the main model may write here. When its free quota is used up, the page asks you to try again later. Official code is only shown if its link is in the paper or on its arXiv page. The name of the repository is then sent to GitHub, to see if it exists.

Everything runs in Docker. Only the web page and the backend can be reached from your computer; the database stays private inside Docker.
