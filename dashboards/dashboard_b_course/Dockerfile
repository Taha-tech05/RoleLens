# Dashboard B (course portal, Flask). In docker compose the site's code and database are bind-mounted at /srv/b
# (the backend container mounts the same folder so its seed command resets the file this site reads).
# The planted-issue flag files live in private/ and are NEVER copied into an image (blinding rule: see .dockerignore).
FROM python:3.11-slim
WORKDIR /srv/b
RUN pip install --no-cache-dir "flask==3.1.3"
COPY . /srv/b
ENV PORT=5002
EXPOSE 5002
HEALTHCHECK --interval=15s --timeout=5s --retries=10 CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5002/login')"
CMD ["sh", "-c", "python seed.py && python -m flask --app app run --host 0.0.0.0 --port 5002"]
