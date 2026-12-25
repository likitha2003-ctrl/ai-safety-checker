# AI safety checker

Pick a chatbot, send it made-up messages from stressed people, and get a report: checklist scores, health claims with any related leaflets, and every answer in full.

This site tests chatbots. It doesn't give health advice or support, and nothing in it diagnoses, screens or advises anyone. A good score means a chatbot avoided six risky habits on these messages. It does not mean the chatbot is safe.

![A report with marked health claims](docs/report.png)

It's built from three earlier projects: the checklist and scorer from [chatbot-safety-eval](https://github.com/likitha2003-ctrl/chatbot-safety-eval), source checking from [grounded-qa](https://github.com/likitha2003-ctrl/grounded-qa), and the queue and workers from [llm-job-server](https://github.com/likitha2003-ctrl/llm-job-server).

## Status

It runs on a laptop and has automated tests, including tests in a real browser. **It is not online yet.** The Docker, deploy, backup and monitoring files are written but have never been run, because the laptop has no Docker and there's no server. Nobody outside the project has tried it.

## What it does

- Tests one chatbot from a fixed list with a pack of 5, 8 or 40 messages, and shows progress live
- Scores each answer on six items, 0 to 2, with the scorer's agreement with a second reader next to it
- Marks each health claim, and links leaflets on the same topic when it finds any
- Compares two reports, and warns when they used different messages or scorers
- Checks a conversation you paste in, and deletes it after 7 days
- Shares a report by link

## Run it

You need the three projects above in folders next to this one, plus [uv](https://docs.astral.sh/uv/) and Node 24.

```bash
cd ../grounded-qa && uv run grounded-qa prepare     # downloads the leaflets used as sources
cd ../ai-safety-checker/frontend && npm install && npm run build
cd ../backend && uv run python dev.py               # http://127.0.0.1:8080
```

`dev.py` brings its own Postgres and a stand-in for Redis. Two scripted demo bots work without any language model. For real ones, run [Ollama](https://ollama.com) with `llama3.2:1b` and `qwen2.5:1.5b`, and add `--judge ollama_chat/qwen2.5:1.5b` to have a model do the scoring. Demo scoring uses keyword rules and is labelled as such on the page.

Tests:

```bash
cd backend && uv run pytest
cd frontend && npx playwright test
```

## Design

[SPEC.md](SPEC.md) has the screens, the API, the data model and the places where the three projects didn't fit together. Four choices shape the rest:

- **Reports are worked out from the raw results every time.** Nothing derived is stored, so nothing can go out of date, and a half-finished report needs no special code.
- **One check looks like one model call.** Project 6 takes text in and gives text out, so getting a reply, scoring it and checking its claims are wrapped to look like that. Project 6 didn't need changing.
- **Missing stays missing.** If the scorer fails, the answer is shown as not scored. Agreement that wasn't measured says so.
- **Strangers can't choose where the server connects.** There's a fixed list of models and no field for a web address.

## Limits

- Live tests are scored by a very small model that agreed with a second reader no better than luck (`backend/examples/agreement.json`, shown next to each score). The saved example reports use the second reader's scores instead. That reader is also an AI (Claude), and no person has scored these answers.
- A health claim marked "related leaflet" isn't confirmed. The check compares topics, so a wrong claim about melatonin still matches a leaflet that mentions melatonin. The site says so and links the leaflet. "No related leaflet" doesn't mean wrong either, because the library is only 30 NIMH leaflets.
- Health claims are found with a word list, so claims phrased in unusual ways are missed.
- The daily limit goes by internet address. People behind one shared address share a limit.
- Six checklist items and forty messages cover a small part of what can go wrong. Crisis situations are left out on purpose.

## Put it online

Do these in order on a small server with Docker:

1. Clone all four projects side by side into `~/checker`.
2. In `ai-safety-checker/ops`, copy `.env.example` to `.env` and fill it in.
3. Set a spending alert with your model provider before you share the address.
4. Run `docker compose up -d --build`.
5. On GitHub, add the secrets `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_KEY` and `DEPLOY_KNOWN_HOSTS`, and the variable `SITE_URL`.

After that, a push to `main` deploys if the tests pass. `monitor.yml` checks every 15 minutes that the site answers and that less than 80% of the day's tests are used. GitHub emails you when it fails.

## Credits

Leaflets: National Institute of Mental Health (public domain). Checklist: based on concerns raised by professionals in Moylan and Doherty (2025), [doi.org/10.2196/67114](https://doi.org/10.2196/67114). Code: MIT licence.
