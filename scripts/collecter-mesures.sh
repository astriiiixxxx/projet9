#!/usr/bin/env bash
# Collecte en une fois les mesures réelles à reporter dans la documentation technique (§3, §5, §6).
# À lancer sur le poste (Docker Desktop démarré, 4 Go de RAM, gh connecté) :
#   ./scripts/collecter-mesures.sh            -> docs/mesures-AAAAMMJJ.txt + docs/metrics-report.md
set -uo pipefail
cd "$(dirname "$0")/.."
OUT="docs/mesures-$(date +%Y%m%d).txt"
exec > >(tee "$OUT") 2>&1

echo "=== 1. Build et démarrage de l'application ($(date)) ==="
docker compose build
echo "--- Taille des images"
docker images --format '{{.Repository}}:{{.Tag}}  {{.Size}}' | grep microcrm

echo "=== 2. Stack ELK + application avec envoi des logs ==="
docker compose -f docker-compose-elk.yml up -d --wait
docker compose -f docker-compose.yml -f docker-compose.logging.yml up -d --wait
docker compose ps
echo "--- Vérifications"
curl -s -o /dev/null -w "API /persons : %{http_code}\n" http://localhost:8080/persons
curl -s -o /dev/null -w "Front / : %{http_code}\n" http://localhost:4200/

echo "=== 3. Génération de trafic (succès, 404, requêtes invalides) ==="
./scripts/generate-traffic.sh 50 | sort | uniq -c | sort -rn
sleep 15   # laisse Logstash indexer

echo "=== 4. Logs dans Elasticsearch ==="
for f in service level http_status; do
  echo "--- répartition par $f"
  curl -s -H 'Content-Type: application/json' "http://localhost:9200/microcrm-logs-*/_search" \
    -d "{\"size\":0,\"aggs\":{\"a\":{\"terms\":{\"field\":\"$f\",\"size\":20}}}}" \
  | python3 -c 'import sys,json; d=json.load(sys.stdin); print("total:",d["hits"]["total"]["value"]); [print(f"  {b[\"key\"]}: {b[\"doc_count\"]}") for b in d["aggregations"]["a"]["buckets"]]'
done
echo "--- temps de réponse (duration_ms) par service"
curl -s -H 'Content-Type: application/json' "http://localhost:9200/microcrm-logs-*/_search" \
  -d '{"size":0,"aggs":{"s":{"terms":{"field":"service"},"aggs":{"avg":{"avg":{"field":"duration_ms"}},"p95":{"percentiles":{"field":"duration_ms","percents":[95]}}}}}}' \
  | python3 -c 'import sys,json; d=json.load(sys.stdin); [print(f"  {b[\"key\"]}: moyenne={b[\"avg\"][\"value\"]} ms, p95={list(b[\"p95\"][\"values\"].values())[0]} ms") for b in d["aggregations"]["s"]["buckets"]]'

echo "=== 5. Métriques DORA / KPI / SonarQube (GitHub Actions + SonarQube Cloud) ==="
GITHUB_TOKEN=$(gh auth token) python3 scripts/pipeline_metrics.py --days 120

echo
echo "Terminé. Résultats : $OUT et docs/metrics-report.md"
echo "Kibana : http://localhost:5601 -> Dashboards -> 'MicroCRM - Supervision' (capture d'écran à faire)."
echo "Arrêt : docker compose down && docker compose -f docker-compose-elk.yml down"
