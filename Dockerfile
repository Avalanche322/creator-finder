FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Dependencies first: this layer is rebuilt only when uv.lock changes
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache

COPY src ./src
RUN uv sync --locked --no-dev --no-editable --no-cache

RUN useradd --uid 1000 --create-home app \
    && install -d -o app -g app -m 700 /data
USER app
WORKDIR /home/app

# 0.0.0.0 is the container's own network; compose.yaml publishes the port on 127.0.0.1 only
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    CREATOR_FINDER_HOME=/data \
    CREATOR_FINDER_HOST=0.0.0.0 \
    NICEGUI_STORAGE_PATH=/tmp/.nicegui

EXPOSE 8080
ENTRYPOINT ["creator-finder"]
CMD ["ui"]
