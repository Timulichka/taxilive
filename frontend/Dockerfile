# syntax=docker/dockerfile:1
# Етап 1: збірка React-застосунку (Vite)
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

# Етап 2: віддача статики через Nginx без прав root і проксіювання /api/* до сервісів
FROM nginxinc/nginx-unprivileged:mainline-alpine AS runtime
# Оновлення пакетів ОС з уже виправленими вразливостями, далі знову непривілейований користувач
USER root
RUN apk upgrade --no-cache
USER 101
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/healthz || exit 1
