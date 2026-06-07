FROM python:3.12-slim

WORKDIR /app

COPY gateway/requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY gateway/ .
COPY shared/kafka ./common/kafka

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
