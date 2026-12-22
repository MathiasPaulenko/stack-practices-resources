FROM node:20-alpine

WORKDIR /opt/runner
COPY package.json ./
RUN npm install --omit=dev
ENV PATH=/opt/runner/node_modules/.bin:$PATH

WORKDIR /workspace
