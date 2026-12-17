FROM node:22.21.1-alpine AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY frontend/ ./
RUN npm run build
FROM nginx:1.28.0-alpine
COPY --from=build /app/dist/ /usr/share/nginx/html/ManusAsync/
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 8080
