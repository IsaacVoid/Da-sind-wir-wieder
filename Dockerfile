FROM python:3.13-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 DATABASE=/data/rooms.sqlite3
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY game game
COPY server server
COPY web web
EXPOSE 8080
# One process only: the rooms live in its memory.
CMD ["uvicorn", "server.app:app", "--host", "0.0.0.0", "--port", "8080", "--ws-max-size", "4096", "--timeout-graceful-shutdown", "3"]
