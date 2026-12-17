FROM node:20-alpine AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.lock ./requirements.lock
RUN pip install --no-cache-dir -r requirements.lock
RUN groupadd -r app && useradd -r -g app app
COPY --chown=app:app backend/app ./app
COPY --chown=app:app backend/data ./data
COPY --from=frontend --chown=app:app /build/dist ./static
EXPOSE 8000
USER app
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
