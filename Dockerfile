FROM ghcr.io/astral-sh/uv:python3.12-trixie-slim
WORKDIR /app
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUTF8=1 PYTHONUNBUFFERED=1 HF_HOME=/hf PATH=/app/.venv/bin:$PATH

# thư viện đứng riêng một lớp: sửa code không phải cài lại
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project --no-cache

COPY src src
COPY experiments/configs experiments/configs
RUN uv sync --locked --no-dev --no-cache

CMD ["python", "-m", "legal_rag.app", "--host", "0.0.0.0"]
