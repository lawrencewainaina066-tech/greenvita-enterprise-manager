# Build the React frontend.
FROM node:20-bookworm-slim AS frontend-build
WORKDIR /workspace/apps/web
COPY apps/web/package*.json ./
RUN npm install
COPY apps/web/ ./
RUN npm run build

# Run the API and serve the built frontend from the same origin.
FROM python:3.11-slim AS application
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app
WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=frontend-build /workspace/apps/web/dist ./static
EXPOSE 8000
CMD ["sh", "-c", "if [ \"${ENVIRONMENT:-development}\" != \"production\" ]; then alembic -c alembic.ini upgrade head || exit $?; fi; exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
