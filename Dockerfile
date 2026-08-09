FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY finbank ./finbank
COPY automation ./automation
RUN pip install --no-cache-dir .
COPY . .
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn finbank.main:app --host 0.0.0.0 --port 8000"]

