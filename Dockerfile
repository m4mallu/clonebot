FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 clonebot && mkdir /app/data && chown clonebot:clonebot /app/data
COPY session_store.py interface.py presets.py main.py engine.py rules.py storage.py maintenance.py session.py LICENSE ./
USER clonebot
CMD ["python","main.py"]
