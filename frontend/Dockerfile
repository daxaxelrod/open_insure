# syntax=docker/dockerfile:1

# ---- Stage 1: build the static bundle ---------------------------------------
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .

# REACT_APP_* values are baked into the bundle at build time. Build args win;
# any arg left unset/empty is unset so the value from frontend/.env is used
# instead (an empty env var would otherwise shadow the .env file).
ARG REACT_APP_BACKEND_URL
ARG REACT_APP_G_TAG_ID
ARG REACT_APP_CDN_URL
ENV NODE_ENV=production
RUN for v in REACT_APP_BACKEND_URL REACT_APP_G_TAG_ID REACT_APP_CDN_URL; do \
        eval "[ -n \"\${$v}\" ]" || unset "$v"; \
    done; \
    npm run build


# ---- Stage 2: serve build/ with nginx (non-root) ----------------------------
FROM nginxinc/nginx-unprivileged:1.30-alpine

# SPA config: serve files from build/, fall back to index.html for client-side
# routes, cache hashed assets aggressively, never cache index.html.
RUN cat > /etc/nginx/conf.d/default.conf <<'NGINX'
server {
    listen 3000;
    listen [::]:3000;
    server_name _;
    root /usr/share/nginx/html;
    index index.html;

    gzip on;
    gzip_types text/css application/javascript application/json image/svg+xml model/gltf-binary;

    location /static/ {
        add_header Cache-Control "public, max-age=31536000, immutable";
        try_files $uri =404;
    }

    location /assets/ {
        add_header Cache-Control "public, max-age=31536000, immutable";
        try_files $uri =404;
    }

    location = /index.html {
        add_header Cache-Control "no-cache";
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
NGINX

COPY --from=build /app/build /usr/share/nginx/html

EXPOSE 3000
