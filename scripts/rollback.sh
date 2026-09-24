#!/usr/bin/env bash
# Restauration / retour arrière vers une version stable publiée sur GHCR.
# Usage : ./scripts/rollback.sh 1.0.0      (tag de release, sans le "v")
#         ./scripts/rollback.sh <sha-git>  (image publiée par la CI sur main)
set -euo pipefail

TAG="${1:?Usage: $0 <version|sha>}"
export IMAGE_TAG="$TAG"
export GHCR_OWNER="${GHCR_OWNER:-astriiiixxxx}"

cd "$(dirname "$0")/.."

echo "==> Récupération des images ghcr.io/$GHCR_OWNER/microcrm-{back,front}:$TAG"
docker compose pull

echo "==> Redémarrage sur la version $TAG (sans rebuild)"
docker compose up -d --no-build --wait --wait-timeout 180

echo "==> Vérification"
curl -fsS http://localhost:8080/persons > /dev/null && echo "API OK"
curl -fsS http://localhost:4200/ | grep -q "<app-root" && echo "Front OK"
docker compose ps
