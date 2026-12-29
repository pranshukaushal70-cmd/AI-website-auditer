FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM caddy:2-alpine
COPY --from=build /app/dist /srv
COPY Caddyfile /etc/caddy/Caddyfile
RUN addgroup -S -g 10001 brand && adduser -S -D -u 10001 -G brand brand && \
    mkdir -p /data /config && chown -R brand:brand /srv /data /config
USER brand
EXPOSE 8080
