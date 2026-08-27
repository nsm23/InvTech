FROM python:3.10-slim

RUN useradd -m -u 1000 appuser

WORKDIR /app

RUN apt-get update  && apt-get install -y  \
    gcc libpq-dev  \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && pip install --no-cache-dir -r requirements.txt

COPY . .

USER appuser

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
