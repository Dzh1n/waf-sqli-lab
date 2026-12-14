FROM python:3.11-slim-bookworm

WORKDIR /app

RUN mkdir -p /app/logs

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ .

EXPOSE 8400

CMD ["python", "-u", "main_fastapi_angie.py"]
