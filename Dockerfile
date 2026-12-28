# ParityLoop: the React frontend and the FastAPI backend in one image, for Cloud Run.
# Build:  docker build -t parityloop .
# Run:    docker run -p 8080:8080 -e GEMINI_API_KEY=... parityloop

FROM node:22-slim AS web
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM python:3.11-slim-trixie
# GnuCOBOL 3.2 (the version the tests were checked with) plus the C compiler cobc calls,
# and JDK 21 to compile and run the Java ports.
RUN apt-get update \
    && apt-get install -y --no-install-recommends gnucobol3 gcc libc6-dev openjdk-21-jdk-headless \
    && rm -rf /var/lib/apt/lists/*
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PARITYLOOP_WORK_DIR=/tmp/parityloop \
    STATIC_DIR=/app/dist \
    PORT=8080
WORKDIR /app/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ .
COPY --from=web /app/dist /app/dist
RUN useradd --create-home app && mkdir -p /tmp/parityloop && chown app /tmp/parityloop
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
