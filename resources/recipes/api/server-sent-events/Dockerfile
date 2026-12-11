FROM python:3.12-alpine
WORKDIR /app
RUN pip install --no-cache-dir flask==3.1.2
COPY canonical.py server.py client.html ./
EXPOSE 8000
CMD ["python", "server.py"]
