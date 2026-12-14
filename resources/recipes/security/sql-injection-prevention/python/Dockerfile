FROM python:3.13-slim

WORKDIR /app

COPY python/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY python/parameterized_queries.py /app/parameterized_queries.py
COPY python/runner.py /app/runner.py
COPY python/protocol_probe.py /app/protocol_probe.py

CMD ["python", "/app/runner.py"]
