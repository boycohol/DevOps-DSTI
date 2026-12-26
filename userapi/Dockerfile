# The User API as a container image. From the repository root:
#   docker build -t userapi:local userapi
# Both stages start from the same Python, so the virtual environment built in
# the first one runs unchanged in the second.

# Stage 1: install the locked packages and the application into /app/.venv.
FROM python:3.12-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS build

# uv 0.10.9, the version the CI pipelines and the VM use. Only the build stage has it.
COPY --from=ghcr.io/astral-sh/uv:0.10.9-python3.12-trixie-slim@sha256:cab406ea74885312aa1f55a97bc7ed0fd46366643c0e17ffd002a03d7eb9e45f \
     /usr/local/bin/uv /usr/local/bin/uv

# Compile to bytecode now: the running container never writes it.
# Use the image's Python rather than downloading another one.
ENV UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Packages first, so this layer is rebuilt only when the lock file changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# Then the application, installed as a package: the image needs no src/ folder.
COPY src ./src
RUN uv sync --locked --no-dev --no-editable


# Stage 2: what runs. No uv, no compiler, no source tree, no tests.
FROM python:3.12-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76

LABEL org.opencontainers.image.title="userapi" \
      org.opencontainers.image.description="A small directory of Users, stored in PostgreSQL" \
      org.opencontainers.image.source="https://github.com/boycohol/DevOps-DSTI"

# Log lines reach `docker logs` at once. PORT is the contract's default.
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=3000

# A fixed unprivileged user: Kubernetes can check the number with runAsNonRoot.
RUN groupadd --system --gid 10001 userapi \
 && useradd --system --uid 10001 --gid userapi --no-create-home --shell /usr/sbin/nologin userapi

WORKDIR /app
COPY --from=build /app/.venv /app/.venv
# Needed by the migrate command: alembic upgrade head
COPY alembic.ini ./
COPY migrations ./migrations

USER 10001:10001
EXPOSE 3000

# Live, not Ready: the container is healthy while the process runs, as the contract says.
HEALTHCHECK --interval=10s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import os, urllib.request as r; r.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '3000') + '/health/live', timeout=3)"

# DATABASE_URL must be set when the container starts. Run the migrations first.
CMD ["python", "-m", "userapi"]
