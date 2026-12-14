FROM node:20.20.2

WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .

CMD ["node", "soft_delete_sequelize.js"]
