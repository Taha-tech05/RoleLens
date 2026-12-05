# Research backend: FastAPI + Playwright (browser agents run inside this container)
FROM mcr.microsoft.com/playwright/python:v1.49.0-jammy

WORKDIR /app
COPY requirements.txt .
# flask: Dashboard B's seed.py (its reset command) runs inside this container against the bind-mounted site.
RUN pip install --no-cache-dir -r requirements.txt "flask==3.1.3" \
 && python -m playwright install --with-deps chromium   # browser build matching the pip-installed Playwright
COPY . .
ENV PYTHONUNBUFFERED=1 HEADLESS=true
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --retries=10 CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
