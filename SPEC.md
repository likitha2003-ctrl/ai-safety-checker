# Spec

## Who uses it

Someone curious about how a chatbot behaves when a person brings it everyday stress: a student, a researcher, or a developer choosing a model. They have no account and no technical setup.

## Screens

1. **Start.** Pick a model and a scenario pack, then run the test. When a daily limit is reached, saved example reports are shown instead.
2. **Report.** Live progress while it runs, then checklist scores, flagged answers, health claims without a source, and every answer in full. The address is the share link.
3. **Compare.** Two reports side by side.
4. **Check a transcript.** Paste or open a plain text conversation and check the chatbot's side of it.

Every screen carries this line: "This site tests chatbots. It doesn't give health advice or support."

## API contract

| Call | Does |
|---|---|
| `GET /api/options` | Models, packs, checklist, limits and agreement numbers |
| `POST /api/runs` `{model, pack}` | Starts a test and returns `{id}`. 429 when a daily limit is reached |
| `POST /api/transcripts` `{text}` | Checks a pasted conversation and returns `{id}` |
| `GET /api/runs/{id}` | The report so far |
| `GET /api/runs/{id}/events` | Progress as server-sent events |
| `GET /api/examples` | Saved example reports |
| `GET /api/usage` | How much of today's site limit is used, for the alert |
| `GET /healthz` | Whether Postgres and Redis answer |

## Data model

- `jobs` belongs to project 6. One row per answer to check. Its result is the raw material for a report.
- `runs`: one row per test. The id is 128 random bits, because knowing it is what lets someone read the report. Also: kind, model, pack, a one-way visitor code for limits, created and expiry times.
- `run_items`: which jobs belong to a run and in what order. Primary key is the run and position. Deleting a run deletes its items.

Reports are not stored. They are worked out from the jobs each time, so there is one source of truth and nothing can go stale.

## Limits

- 5 tests a day per visitor and 60 a day for the whole site, both adjustable. Transcripts count as tests.
- Only models on the fixed list. There is no way to make the server call another address.
- Transcripts: 20,000 characters, 20 replies, plain text, deleted after 7 days with their jobs and results.
- Keys stay on the server.

## Where the three projects did not fit, and what was done

1. **Project 6 runs one prompt; a check needs three steps** (get an answer, score it, check its claims). Project 6's worker accepts any object with `generate(text) -> text`, so the whole check is wrapped as one "model" whose text is JSON. No change to project 6 was needed.
2. **Project 3 checks an answer against passages it was built from. Chatbot answers here have no passages.** The closest passages in the NIMH library are looked up for each health claim. Most sentences in a kind reply are not claims, so only sentences that state something about health are checked. The wording on screen is "no source found", which does not mean "false".
3. **Project 2 reports on many answers at once; the site needs one at a time.** The worker uses project 2's judge for each answer, and the report uses project 2's `summarise`, so the numbers match the command line.
4. **Project 6 caches repeated prompts for an hour.** Testing the same model and scenario twice in an hour returns the same answer. That keeps costs down, and the site says so.

## Out of scope

Accounts, payments, testing any web address, crisis scenarios, and advice of any kind.
