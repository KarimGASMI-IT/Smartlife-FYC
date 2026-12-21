FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

RUN groupadd --system smartlife \
    && useradd --system --gid smartlife smartlife

COPY --chown=smartlife:smartlife app/ ./app/

# Répertoire des journaux applicatifs.
RUN install -d -o smartlife -g smartlife -m 0755 /var/log/smartlife \
    && install -o smartlife -g smartlife -m 0644 /dev/null /var/log/smartlife/smartlife-api.log

USER smartlife

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
