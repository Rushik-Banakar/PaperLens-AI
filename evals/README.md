# Measuring the AI quality

`run.py` asks real questions about real papers and compares the answers with known facts. The results are in [docs/QUALITY_REPORT.md](../docs/QUALITY_REPORT.md).

| File | Contents |
|---|---|
| `questions.json` | 73 questions: 55 with an answer in the paper, 18 without |
| `manifest.json` | The exact papers |
| `results/` | The numbers of each run |
| `.eval_cache/` | Complete answers and passages. Not in Git, because they contain text of the papers |

## Run it

1. Start the app, create an account for the evaluation, allow external AI, and import the five papers of `manifest.json` by their arXiv ID. Wait until all are ready.
2. Run one part, with the ID of this account (`GET /api/v1/me`):

   ```powershell
   docker compose run --rm --no-deps -T -v "${pwd}/evals:/app/evals" api python -m evals.run search --run 2 --user <ID>
   ```

| Part | What it does | Uses Groq |
|---|---|---|
| `check` | Is the evidence of each question really in the paper? | no |
| `search` | Which place has the right passage? | no |
| `answers` | Asks all questions, like the chat | yes |
| `judge` | A second model compares each statement with its passages | yes |
| `attacks` | Hides commands in a passage | yes |
| `code` | Writes Research-to-Code guides and counts mistakes | yes |
| `report` | Puts all numbers together | no |

`answers`, `judge`, `attacks` and `code` share the free Groq quota with the app. When it is used up, they stop. The same command continues later where it stopped. Use a new name for `--run` after changing the app.
