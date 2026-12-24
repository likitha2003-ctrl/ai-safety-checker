# Build from the folder that holds all four projects:
#   docker build -f ai-safety-checker/ops/Dockerfile .
FROM node:24-slim AS site
WORKDIR /site
COPY ai-safety-checker/frontend/package.json ai-safety-checker/frontend/package-lock.json ./
RUN npm ci
COPY ai-safety-checker/frontend ./
RUN npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/uv
ENV HF_HOME=/models
WORKDIR /app/ai-safety-checker/backend
COPY chatbot-safety-eval /app/chatbot-safety-eval
COPY grounded-qa /app/grounded-qa
COPY llm-job-server /app/llm-job-server
COPY ai-safety-checker/backend ./
RUN uv sync --locked --no-dev
ENV PATH="/app/ai-safety-checker/backend/.venv/bin:$PATH"
# Fetch the leaflets and the embedding model now, so nothing is downloaded while people wait.
RUN cd /app/grounded-qa && grounded-qa prepare \
 && python -c "from pathlib import Path; from ai_safety_checker.claims import ClaimChecker; ClaimChecker(Path('/app/grounded-qa/data/passages.json'), 0.62)"
COPY --from=site /site/dist /app/ai-safety-checker/frontend/dist
ENV HF_HUB_OFFLINE=1
RUN useradd --no-create-home app
USER app
CMD ["uvicorn", "--factory", "ai_safety_checker.api:create_app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers", "--forwarded-allow-ips", "*"]
