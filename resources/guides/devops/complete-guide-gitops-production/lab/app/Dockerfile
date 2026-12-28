FROM python:3.13-alpine
ARG APP_VERSION=dev
ARG APP_HEALTHY=true
ENV APP_VERSION=${APP_VERSION}
ENV APP_HEALTHY=${APP_HEALTHY}
COPY server.py /server.py
ENTRYPOINT ["python", "/server.py"]
