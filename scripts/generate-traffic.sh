#!/usr/bin/env bash
# Génère du trafic réaliste (succès, 404, requêtes invalides) pour alimenter les tableaux de bord Kibana.
# Usage : ./scripts/generate-traffic.sh [nombre_de_tours]   (défaut : 50)
set -uo pipefail

API="${API_URL:-http://localhost:8080}"
FRONT="${FRONT_URL:-http://localhost:4200}"
ROUNDS="${1:-50}"
UA="microcrm-traffic-generator"

call() { curl -s -o /dev/null -w "%{http_code} $1 $2\n" -A "$UA" -X "$1" "${@:3}" "$2"; }

for i in $(seq 1 "$ROUNDS"); do
  # Parcours nominal
  call GET "$FRONT/"
  call GET "$API/persons"
  call GET "$API/organizations"
  call GET "$API/persons/1"
  call GET "$API/persons/1/organizations"

  # Création d'une personne
  call POST "$API/persons" -H 'Content-Type: application/json' \
       -d "{\"firstName\":\"Test$i\",\"lastName\":\"Charge\",\"email\":\"test$i@example.net\"}"

  # Erreurs attendues (1 tour sur 3) : ressource absente, JSON invalide, page front inconnue
  if (( i % 3 == 0 )); then
    call GET "$API/persons/99999"
    call POST "$API/persons" -H 'Content-Type: application/json' -d '{json invalide'
    call GET "$FRONT/assets/inexistant.png"
  fi
  sleep 0.5
done | sort | uniq -c | sort -rn
