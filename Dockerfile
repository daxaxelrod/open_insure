# syntax=docker/dockerfile:1

# ---- Stage 1: resolve the locked dependency set with pipenv -------------------
FROM python:3.13-slim AS deps

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /tmp/deps
RUN pip install "pipenv==2026.12.4"
COPY Pipfile Pipfile.lock ./
# Fail the build if Pipfile.lock is out of date with Pipfile, then export the
# locked (hashed) default packages as a plain requirements file.
RUN pipenv verify \
    && pipenv requirements --hash > requirements.txt


# ---- Stage 2: runtime image -------------------------------------------------
FROM python:3.13-slim

LABEL maintainer="David Axelrod daxaxelrod@gmail.com"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /var/app

# Install locked app deps (incl. gunicorn) first so this layer is cached until
# the lock changes.
COPY --from=deps /tmp/deps/requirements.txt ./requirements.txt
RUN pip install --require-hashes -r requirements.txt \
    && rm requirements.txt

# Unprivileged runtime user. /var/app must be writable: SQLite (db.sqlite3 in
# BASE_DIR), logs/ (file log handlers) and media/ live there.
RUN groupadd --system --gid 1000 app \
    && useradd --system --uid 1000 --gid app --home-dir /var/app --no-create-home app

COPY --chown=app:app . .
RUN mkdir -p logs media staticfiles \
    && chown app:app /var/app logs media staticfiles \
    && chmod +x boot.sh

USER 1000:1000

EXPOSE 8000

CMD ["./boot.sh"]
