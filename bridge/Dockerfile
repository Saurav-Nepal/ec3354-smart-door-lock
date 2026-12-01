FROM node:20-slim
WORKDIR /app
COPY package*.json tsconfig.json ./
RUN npm ci
COPY src ./src
RUN npx tsc && npm prune --omit=dev
# Cloud Run: keep one instance warm so the shared MQTT subscription never drops (min-instances=1)
ENV PORT=8080
CMD ["node", "dist/index.js"]
