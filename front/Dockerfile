# syntax=docker/dockerfile:1

# ---------- Étape 1 : build Angular ----------
# Image officielle Node.js LTS en variante Alpine (minimale)
FROM node:26-alpine AS build
WORKDIR /src

# Dépendances d'abord (cache Docker) ; npm ci = installation reproductible depuis package-lock.json
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

# Copie explicite (pas de COPY . .) : seuls les fichiers nécessaires au build entrent dans l'image
COPY angular.json tsconfig.json tsconfig.app.json ./
COPY src ./src
RUN npx ng build --configuration production

# ---------- Étape 2 : serveur web statique non-root ----------
# Image NGINX officielle "unprivileged" : tourne sans root et écoute sur 8080
FROM nginxinc/nginx-unprivileged:stable-alpine AS runtime

LABEL org.opencontainers.image.title="orion-microcrm-front" \
      org.opencontainers.image.description="Front-end Angular de MicroCRM" \
      org.opencontainers.image.source="https://github.com/astriiiixxxx/projet9"

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist/microcrm/browser /usr/share/nginx/html

EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=3s --start-period=5s --retries=3 \
  CMD wget -qO- http://127.0.0.1:8080/ > /dev/null || exit 1
