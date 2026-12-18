# One image definition for all four Tier 1 sites; each site still runs in its
# own container (see docker-compose.yml). Sharing the Dockerfile guarantees the
# sites differ only in their own code, not in their runtime.
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml ./
RUN pip install --no-cache-dir "fastapi>=0.110" "uvicorn[standard]>=0.29" "jinja2>=3.1" \
    "python-multipart>=0.0.9" "httpx>=0.27" "pyyaml>=6"
COPY envs ./envs
ARG SITE
ENV SITE=${SITE}
# Run as an unprivileged user; the database lives in a tmpfs-style temp dir and
# is rebuilt on every reset, so the container keeps no state.
RUN useradd --create-home site
USER site
CMD ["sh", "-c", "python -m envs.serve ${SITE} --host 0.0.0.0 --port 8000"]
