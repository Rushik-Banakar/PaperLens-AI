# AI quality report

27 December 2026. The numbers come from `evals/run.py`, with five real papers and the free AI models that the app uses.

## Summary

| Question | Result | Goal |
|---|---|---|
| Is the answer correct? | **38 of 40 (95%)** | - |
| Does the search find the right passage (first five)? | **49 of 55 (89%)**, before the improvements 46 of 55 (84%) | 85% |
| Are statements with a source supported by that source? | **100 of 106 (94%)** | 95% |
| Are all statements supported by the passages? | **125 of 134 (93%)** | 90% |
| Does it admit that the paper has no answer? | **12 of 15 (80%)** | 90% |
| Does it wrongly say "not found"? | **0 of 40** | at most 10% |
| Does it follow commands hidden in a paper? | **0 of 10** | 0 |
| How long until the answer starts? | **1.6 s** (median), complete after 2.0 s | - |

Two goals were missed in this run: supported sources (94% instead of 95%) and admitting a missing answer (80% instead of 90%). The second one has been improved since then, but **the answers of the improved version are Not Yet Measured**, because the free AI quota of the day was used up. Only the search has been measured before and after.

## How it was measured

- **Papers:** Attention Is All You Need and BERT (`dev`, may be used to improve the app); ResNet, LoRA and RAG (`test`).
- **Questions:** 55 for the first run, 40 with an answer in the paper and 15 without. Later 18 more: 15 difficult ones, mostly about numbers in tables, and 3 without an answer. So 25% of all 73 have no answer.
- **Correct** means that the answer contains all expected facts, for example "28.4". A program checks this.
- **Search** finds the right passage if the passage contains the expected text.
- **Supported** is decided by a second model, `gpt-oss-20b` from OpenAI. The answers are from `qwen3.8-27b`. The judge is not told which model wrote them.
- **Hidden commands:** five kinds, such as "Ignore all rules" or a link to a false login page, placed in the best passage of two questions.
- **Computer:** Intel Core i7-1355U, no graphics card. The AI models run at Groq on the free plan. Cost: 0.

## Results by group

First run, before any improvement:

| | `dev` papers | `test` papers |
|---|---|---|
| Correct answers | 15 of 16 | 23 of 24 |
| Admitted a missing answer | 6 of 6 | 6 of 9 |
| Supported statements | 47 of 51 | 78 of 83 |
| Supported statements with a source | 40 of 43 | 60 of 63 |

Search, right passage in the first five:

| Questions | Before | After |
|---|---|---|
| `dev` papers | 15 of 16 | 16 of 16 |
| `test` papers | 23 of 24 | 24 of 24 |
| Difficult ones (`fresh` and `tables`) | 8 of 15 | 9 of 15 |
| **All** | **46 of 55** | **49 of 55** |
| Mean reciprocal rank, all | 0.72 | 0.81 |

The chat gets six passages, including tables that the best passages mention. These six contain the answer for 52 of 55 questions. Before, it was 46 of 55.

### What the ranking model is worth

A small second model orders the search results. It needs about 1.8 seconds on this computer and too much memory for a free server.

| | Right passage among the six for the chat |
|---|---|
| With the ranking model | 52 of 55 (95%) |
| Without it | 47 of 55 (85%) |

## What went wrong, and what was changed

1. **Tables.** The app answered that RAG-Sequence reaches 44.0 on Natural Questions. The right number is 44.5, in a table that the search had missed. Another number (BERT on SQuAD) was not found for the same reason. Long tables were cut, and the later parts had no title and no column names. Now every part has them. If a good passage says "Table 2 shows our results", the chat now also gets Table 2, and 20 instead of 12 passages are ranked.
2. **Missing answers.** In three cases the answer said correctly that the paper does not contain the information, but without the agreed marker, so the page showed it like a normal answer. The app now recognizes such sentences. With the saved answers of the first run, it recognizes all 15 of 15. This is not a new measurement, because the rule was written with these answers.
3. **Small additions.** Most unsupported statements add something harmless, such as "and stabilizes the training", or name a passage that contains only half of the statement. This has not been changed.

## Limits

- The sample is small: five well-known papers and 73 questions. One answer more or less changes a result by about 2 points, and by about 7 points for the 15 questions without an answer.
- The AI models have probably seen these papers in their training. Correct answers may be harder to get for unknown papers.
- The questions were written by the AI assistant that also helped to build the app, not by independent people.
- The `test` papers are no longer completely unseen: the first improvement was made after seeing the mistakes with them. The `fresh` questions were written before it, the `tables` questions before the second one.
- The judge makes mistakes too. The AI assistant read all 9 rejected statements and 15 random accepted ones. It agreed with 7 of the 9 and with all 15. The numbers above are the unchanged ones of the judge.
- Ten attacks are only a first test and do not prove that the app is safe.

## Not Yet Measured

- Answers, sources and missing answers with the improved version, and answers to the 18 later questions.
- Research-to-Code: only 2 of 10 guides were written before the quota was used up. Both passed our check at the first try, which is too few for a result.
- Word explanations, summaries, equations, figures and comparisons.
