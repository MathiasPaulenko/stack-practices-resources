FROM node:20

WORKDIR /app

COPY node/package.json node/package-lock.json ./
RUN npm ci --omit=dev

COPY node/parameterized_queries.js ./parameterized_queries.js
COPY node/runner.js ./runner.js

CMD ["node", "runner.js"]
