FROM node:22-alpine

WORKDIR /app

COPY package*.json ./

RUN npm ci --omit=dev

COPY server.js .

ENV NODE_ENV=production
ENV PORT=8080
ENV SERVICE_NAME=user-management-app
ENV APP_ENVIRONMENT=development
ENV LOG_LEVEL=info

EXPOSE 8080

USER node

CMD ["node", "server.js"]