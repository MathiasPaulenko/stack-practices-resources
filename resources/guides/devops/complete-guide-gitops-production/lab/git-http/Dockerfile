FROM python:3.13-alpine
RUN apk add --no-cache git git-daemon
COPY server.py /server.py
ENTRYPOINT ["python", "/server.py"]
