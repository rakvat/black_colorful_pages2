FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /uvx /usr/local/bin/

# pyproject.toml pins requires-python ==3.13.5; install that exact version
RUN uv python install 3.13.5

WORKDIR /app

# Keep the venv outside /app so the source bind mount in compose.yaml doesn't hide it
ENV UV_PROJECT_ENVIRONMENT=/opt/venv

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --python 3.13.5

COPY . .

ENV PATH="/opt/venv/bin:$PATH" \
    FLASK_APP=app.py

CMD ["flask", "run", "--host=0.0.0.0", "--port=5000"]
