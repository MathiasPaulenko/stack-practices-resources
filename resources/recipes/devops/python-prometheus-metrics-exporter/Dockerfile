FROM python:3.12-slim

RUN pip install --no-cache-dir "prometheus-client==0.27.*"

WORKDIR /app
COPY src/basic_metrics.py /app/basic_metrics.py

EXPOSE 8000
CMD ["python", "basic_metrics.py"]
