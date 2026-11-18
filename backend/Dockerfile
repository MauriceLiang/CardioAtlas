FROM python:3.11.16-slim-bookworm

ENV UV_VERSION=0.13.8 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

RUN pip install --no-cache-dir "uv==${UV_VERSION}"

WORKDIR /workspace
COPY backend/pyproject.toml backend/uv.lock ./backend/
WORKDIR /workspace/backend
RUN uv sync --locked --no-dev

WORKDIR /workspace
COPY backend/app ./backend/app
COPY backend/scripts ./backend/scripts
COPY data ./data
COPY frontend/public/assets ./frontend/public/assets

ENV PATH="/workspace/backend/.venv/bin:${PATH}"
EXPOSE 8001
WORKDIR /workspace/backend
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
