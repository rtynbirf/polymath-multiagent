FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/prototype:/peers/discipline:/peers/nemoy

WORKDIR /app/prototype
RUN pip install --no-cache-dir gunicorn==23.0.0
COPY projects/USE/prototype/ /app/prototype/

EXPOSE 8080
CMD ["gunicorn", "--workers", "1", "--threads", "4", "--timeout", "60", "--bind", "0.0.0.0:8080", "use.review_service:app"]
