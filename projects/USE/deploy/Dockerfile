FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/prototype:/peers/discipline:/peers/nemoy \
    USE_DISCIPLINE_PATH=/peers/discipline \
    USE_NEMOY_PATH=/peers/nemoy

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Pin the real peer systems to reviewed immutable commits; never follow main at build time.
RUN git clone https://github.com/rtynbirf/disciplina-myshleniya.git /peers/discipline \
    && git -C /peers/discipline checkout --detach 28f353e9c98ea493529e25e3af18902d39c0e299 \
    && git clone https://github.com/rtynbirf/nemoy-svidetel.git /peers/nemoy \
    && git -C /peers/nemoy checkout --detach 3dc3f524fafbe35f20ecdfe093f216fda16aa2f5

WORKDIR /app/prototype
RUN pip install --no-cache-dir gunicorn==23.0.0
COPY projects/USE/prototype/ /app/prototype/

EXPOSE 8080
CMD ["gunicorn", "--workers", "1", "--threads", "4", "--timeout", "60", "--bind", "0.0.0.0:8080", "use.review_service:app"]
