#!/usr/bin/env bash
# Initialisation de la stack ELK (exécuté une fois par le service "setup" de docker-compose-elk.yml)
#  1) modèle d'index : types des champs (keyword / integer / float) pour des agrégations fiables
#  2) import du tableau de bord Kibana (vue de données + visualisations + dashboard)
set -euo pipefail

ES="http://elasticsearch:9200"
KIBANA="http://kibana:5601"

echo "[setup] Modèle d'index microcrm-logs"
curl -fsS -X PUT "$ES/_index_template/microcrm-logs" \
  -H 'Content-Type: application/json' \
  --data-binary @/setup/index-template.json
echo

echo "[setup] Attente de Kibana (jusqu'à 5 min)..."
for i in $(seq 1 60); do
  if curl -fs "$KIBANA/api/status" | grep -q '"level":"available"'; then
    break
  fi
  sleep 5
done

echo "[setup] Import du tableau de bord"
curl -fsS -X POST "$KIBANA/api/saved_objects/_import?overwrite=true" \
  -H 'kbn-xsrf: true' \
  --form file=@/kibana/microcrm-dashboard.ndjson
echo

echo "[setup] Vue de données par défaut"
curl -fsS -X POST "$KIBANA/api/kibana/settings" \
  -H 'kbn-xsrf: true' -H 'Content-Type: application/json' \
  -d '{"changes":{"defaultIndex":"microcrm-logs"}}' > /dev/null

echo "[setup] Terminé -> http://localhost:5601/app/dashboards#/view/microcrm-dashboard"
