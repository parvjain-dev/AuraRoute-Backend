FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System dependencies for psycopg binary runtime if needed
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
COPY src ./src

RUN pip install --upgrade pip setuptools wheel \
    && pip install --no-deps -e . \
    && pip install \
        "fastapi>=0.115.0" \
        "uvicorn[standard]>=0.30.0" \
        "pydantic>=2.7.0" \
        "pydantic-settings>=2.3.0" \
        "sqlalchemy>=2.0.30" \
        "psycopg[binary]>=3.1.18" \
        "geoalchemy2>=0.15.2" \
        "h3>=4.1.0"

EXPOSE 8000

CMD ["uvicorn", "auraroute.main:app", "--host", "0.0.0.0", "--port", "8000"]