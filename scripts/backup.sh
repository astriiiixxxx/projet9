#!/usr/bin/env bash
# Sauvegarde de MicroCRM : données (export API), configuration et versions d'images.
# Usage : ./scripts/backup.sh            (API sur http://localhost:8080 par défaut)
#         API_URL=http://mon-serveur:8080 RETENTION=14 ./scripts/backup.sh
set -euo pipefail

API_URL="${API_URL:-http://localhost:8080}"
BACKUP_DIR="${BACKUP_DIR:-./backups}"
RETENTION="${RETENTION:-7}"           # nombre d'archives conservées
STAMP="$(date +%Y%m%d-%H%M%S)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

cd "$(dirname "$0")/.."
mkdir -p "$BACKUP_DIR" "$WORK/data" "$WORK/config"

echo "==> 1/3 Export des données via l'API REST ($API_URL)"
for res in persons organizations; do
  curl -fsS "$API_URL/$res?size=10000" -o "$WORK/data/$res.json"
  echo "    $res.json ($(wc -c < "$WORK/data/$res.json") octets)"
done

echo "==> 2/3 Copie de la configuration"
cp docker-compose.yml "$WORK/config/"
cp back/Dockerfile "$WORK/config/Dockerfile.back"
cp front/Dockerfile front/nginx.conf "$WORK/config/"
cp back/src/main/resources/application.properties "$WORK/config/"
cp -r .github "$WORK/config/github"

echo "==> 3/3 Versions des images en cours d'exécution"
docker compose images > "$WORK/images.txt" 2>/dev/null || echo "docker compose indisponible" > "$WORK/images.txt"
git rev-parse HEAD > "$WORK/git-commit.txt" 2>/dev/null || true

ARCHIVE="$BACKUP_DIR/microcrm-backup-$STAMP.tar.gz"
tar -czf "$ARCHIVE" -C "$WORK" .
sha256sum "$ARCHIVE" > "$ARCHIVE.sha256" 2>/dev/null || shasum -a 256 "$ARCHIVE" > "$ARCHIVE.sha256"
echo "Sauvegarde créée : $ARCHIVE"

# Rotation : on ne garde que les $RETENTION archives les plus récentes
ls -1t "$BACKUP_DIR"/microcrm-backup-*.tar.gz | tail -n +$((RETENTION + 1)) | while read -r old; do
  rm -f "$old" "$old.sha256"; echo "Supprimée (rotation) : $old"
done
