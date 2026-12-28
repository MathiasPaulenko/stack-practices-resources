FROM python:3.12-slim

RUN pip install --no-cache-dir \
    "flask==3.1.*" \
    "prometheus-client==0.27.*" \
    "gunicorn==27.*"

WORKDIR /app
COPY src/multiproc_metrics.py /app/multiproc_metrics.py
COPY lab/gunicorn.conf.py /app/gunicorn.conf.py

EXPOSE 8000
CMD ["gunicorn", "-b", "0.0.0.0:8000", "-c", "gunicorn.conf.py", "multiproc_metrics:app"]
