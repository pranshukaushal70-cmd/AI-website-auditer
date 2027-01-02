FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM caddy:2-alpine
RUN apk upgrade --no-cache
COPY --from=build /app/dist /srv
COPY Caddyfile /etc/caddy/Caddyfile
RUN addgroup -S -g 10001 brand && adduser -S -D -u 10001 -G brand brand && \
    mkdir -p /data /config /run/brand && chown -R brand:brand /srv /data /config /run/brand
USER brand
EXPOSE 8080 8443
