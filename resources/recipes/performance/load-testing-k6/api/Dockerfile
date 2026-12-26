FROM node:22-alpine
WORKDIR /app
COPY api/server.js /app/server.js
COPY users.csv /app/users.csv
EXPOSE 4010
CMD ["node", "server.js"]
