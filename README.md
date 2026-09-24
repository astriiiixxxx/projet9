<p align="center">
   <img src="./front/src/favicon.png" width="160px" />
</p>

# MicroCRM — Industrialisation CI/CD (Orion)

[![CI/CD](https://github.com/astriiiixxxx/projet9/actions/workflows/ci.yml/badge.svg)](https://github.com/astriiiixxxx/projet9/actions/workflows/ci.yml)
[![Nightly](https://github.com/astriiiixxxx/projet9/actions/workflows/nightly.yml/badge.svg)](https://github.com/astriiiixxxx/projet9/actions/workflows/nightly.yml)
[![Quality Gate back](https://sonarcloud.io/api/project_badges/measure?project=astriiiixxxx_projet9-back&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=astriiiixxxx_projet9-back)
[![Quality Gate front](https://sonarcloud.io/api/project_badges/measure?project=astriiiixxxx_projet9-front&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=astriiiixxxx_projet9-front)

MicroCRM est un CRM simplifié (personnes ↔ organisations) composé d'une **API Spring Boot 3** et d'un **front-end Angular 17**.
Ce dépôt contient l'application **et** sa chaîne d'intégration / déploiement continus : GitHub Actions, Docker Compose, SonarQube Cloud et GitHub Container Registry.

![Page d'accueil](./misc/screenshots/screenshot_1.png)

---

## Sommaire

1. [Architecture du dépôt](#1-architecture-du-dépôt)
2. [Démarrage rapide avec Docker Compose](#2-démarrage-rapide-avec-docker-compose)
3. [Développement local sans Docker](#3-développement-local-sans-docker)
4. [Pipeline CI/CD](#4-pipeline-cicd)
5. [Configuration initiale (secrets, SonarQube Cloud, GHCR)](#5-configuration-initiale)
6. [Déploiement et releases](#6-déploiement-et-releases)
7. [Sauvegarde et retour arrière](#7-sauvegarde-et-retour-arrière)
8. [Référence des commandes](#8-référence-des-commandes)
9. [Supervision des logs (ELK)](#9-supervision-des-logs-elk)
10. [Métriques DORA et KPI](#10-métriques-dora-et-kpi)

Documentation technique complète : [`docs/documentation-technique.pdf`](docs/documentation-technique.pdf)

---

## 1. Architecture du dépôt

```
.
├── .github/
│   ├── workflows/
│   │   ├── ci.yml          # CI/CD : build, tests, Sonar, Docker, publication GHCR
│   │   ├── nightly.yml     # exécution périodique + scan CVE des images publiées
│   │   └── release.yml     # release GitHub sur tag vX.Y.Z (JAR + build Angular)
│   └── dependabot.yml      # mises à jour hebdomadaires des dépendances
├── back/                   # API Spring Boot (Gradle) + Dockerfile
├── front/                  # Angular (npm) + Dockerfile + nginx.conf + sonar-project.properties
├── docs/                   # documentation technique (PDF / DOCX)
├── elk/                    # pipeline Logstash, modèle d'index, dashboard Kibana
├── scripts/
│   ├── backup.sh           # sauvegarde données + configuration
│   ├── rollback.sh         # retour à une version publiée
│   ├── generate-traffic.sh # trafic de test pour alimenter Kibana
│   └── pipeline_metrics.py # calcul DORA + KPI (GitHub Actions, SonarQube, ELK)
├── docker-compose.yml          # orchestration locale des deux services
├── docker-compose-elk.yml      # stack ELK locale (hors CI)
└── docker-compose.logging.yml  # surcharge : envoi des logs vers Logstash (GELF)
```

| Composant | Technologie | Build | Tests |
|---|---|---|---|
| Back-end | Java 17 (bytecode), Spring Boot 3.2, Spring Data REST, HSQLDB en mémoire | Gradle 8.7 (wrapper) | JUnit 5 (`@SpringBootTest`, `@DataJpaTest`) + JaCoCo |
| Front-end | Angular 17, TypeScript 5.4 | Angular CLI | Karma + Jasmine (Chrome headless) |

## 2. Démarrage rapide avec Docker Compose

**Prérequis :** Docker Desktop (Compose v2).

```bash
docker compose up --build        # construit les images puis démarre les services
```

| Service | URL | Image |
|---|---|---|
| Front-end | http://localhost:4200 | `ghcr.io/astriiiixxxx/microcrm-front` |
| API | http://localhost:8080 | `ghcr.io/astriiiixxxx/microcrm-back` |

Le front attend que l'API soit *healthy* avant de démarrer (`depends_on: condition: service_healthy`).

```bash
docker compose ps                # état + santé des conteneurs
docker compose logs -f back      # logs de l'API
docker compose down              # arrêt
```

Utiliser les images publiées par la CI au lieu de reconstruire :

```bash
echo <PAT_read_packages> | docker login ghcr.io -u astriiiixxxx --password-stdin   # si les packages sont privés
IMAGE_TAG=latest docker compose pull
IMAGE_TAG=latest docker compose up -d --no-build
```

## 3. Développement local sans Docker

**Prérequis :** JDK 17+ (21 recommandé), Node.js 22 / npm 10, Google Chrome (tests front).

```bash
# Back-end
cd back
./gradlew build            # compile + tests + rapport JaCoCo  -> build/libs/microcrm-0.0.1-SNAPSHOT.jar
./gradlew bootRun          # API sur http://localhost:8080

# Front-end
cd front
npm ci
npm start                  # http://localhost:4200
npm run test:ci            # tests une fois, en headless, avec couverture (comme la CI)
npm run build:prod         # build de production -> dist/microcrm/browser
```

## 4. Pipeline CI/CD

```
push / PR sur main ─┬─► backend  (Gradle build + tests + JaCoCo) ─┬─► sonar  (Quality Gate back + front)
                    └─► frontend (npm ci + Karma + build prod)  ──┴─► docker (build images → compose up → smoke test
                                                                            → scan Grype → push GHCR si main)
tag vX.Y.Z ────────► release (tests → artefacts + SHA256 → Release GitHub → images :X.Y.Z)
cron 02:00 UTC ────► nightly (chaîne CI complète + scan CVE des images :latest)
```

| Workflow | Déclencheurs | Rôle |
|---|---|---|
| `ci.yml` | push `main`, pull request vers `main`, manuel, appel depuis `nightly` | Build et tests back/front, analyse SonarQube Cloud, build des images, test de démarrage `docker compose`, scan de vulnérabilités, publication sur GHCR (push sur `main` uniquement) |
| `nightly.yml` | tous les jours 02:00 UTC, manuel | Rejoue `ci.yml` sans publier, scanne les images `:latest` (échec si CVE critique) |
| `release.yml` | tag `vX.Y.Z` ou `vX.Y.Z-rc.N` | Release GitHub avec JAR, zip Angular, `SHA256SUMS.txt`, notes générées ; images Docker taguées `X.Y.Z` |

Principes appliqués : permissions `GITHUB_TOKEN` minimales (`contents: read` par défaut), annulation des exécutions obsolètes (`concurrency`), caches Gradle / npm, `timeout-minutes` sur chaque job, rapports archivés 14 jours, résumé des tests dans l'onglet *Summary*.

**Relancer le pipeline :** onglet *Actions* → workflow → *Run workflow* (ou *Re-run jobs* sur une exécution existante).

## 5. Configuration initiale

À faire **une seule fois** sur le dépôt GitHub.

### 5.1 SonarQube Cloud (monorepo : 2 projets)

1. Se connecter sur https://sonarcloud.io avec GitHub et importer l'organisation `astriiiixxxx`.
2. *Analyze new project* → choisir le dépôt `projet9` → **Setup a monorepo** → créer deux projets :
   `astriiiixxxx_projet9-back` et `astriiiixxxx_projet9-front`.
3. Dans chaque projet : *Administration → Analysis Method* → **désactiver Automatic Analysis** (l'analyse est faite par la CI).
4. *My Account → Security* → générer un token.

Si les clés diffèrent, les adapter dans `back/build.gradle` (bloc `sonar`) et `front/sonar-project.properties`.

### 5.2 Secrets GitHub

*Settings → Secrets and variables → Actions → New repository secret*

| Secret | Utilisation | Obligatoire |
|---|---|---|
| `SONAR_TOKEN` | Authentification SonarQube Cloud (job `sonar`) | Oui |
| `GITHUB_TOKEN` | Fourni automatiquement par GitHub (GHCR, releases) | Rien à créer |

Aucun secret n'est écrit dans le code, les Dockerfiles ou les images. Les valeurs sont masquées dans les logs.

### 5.3 Droits du workflow

*Settings → Actions → General → Workflow permissions* : laisser **Read repository contents** (les jobs demandent eux-mêmes `packages: write` / `contents: write` quand nécessaire).

## 6. Déploiement et releases

**Déploiement continu :** chaque merge sur `main` qui passe tous les contrôles publie
`ghcr.io/astriiiixxxx/microcrm-back:<sha>` / `:latest` et `microcrm-front:<sha>` / `:latest`.

**Politique de versions (SemVer `MAJOR.MINOR.PATCH`) :**

| Changement | Exemple |
|---|---|
| Incompatible (API, schéma) | `v2.0.0` |
| Nouvelle fonctionnalité compatible | `v1.1.0` |
| Correctif | `v1.0.1` |
| Release candidate de test | `v1.1.0-rc.1` → publiée en *pre-release* |

Créer une release (action humaine volontaire, depuis `main` à jour) :

```bash
git checkout main && git pull
git tag -a v1.0.0-rc.1 -m "Release candidate 1.0.0"   # d'abord une RC de test
git push origin v1.0.0-rc.1
# après validation :
git tag -a v1.0.0 -m "MicroCRM 1.0.0" && git push origin v1.0.0
```

Lancer l'application depuis les artefacts d'une release :

```bash
sha256sum -c SHA256SUMS.txt
java -jar microcrm-1.0.0.jar                           # API
unzip microcrm-front-1.0.0.zip -d front && npx http-server front -p 4200   # front statique
```

## 7. Sauvegarde et retour arrière

```bash
./scripts/backup.sh               # -> backups/microcrm-backup-AAAAMMJJ-HHMMSS.tar.gz (+ .sha256), 7 archives conservées
./scripts/rollback.sh 1.0.0       # redéploie les images :1.0.0 depuis GHCR et vérifie la santé
```

> La base HSQLDB est en mémoire (application de démonstration) : les données sont réinitialisées à chaque redémarrage.
> `backup.sh` exporte donc les données via l'API REST. Voir la documentation technique pour la cible PostgreSQL + `pg_dump`.

## 8. Référence des commandes

| Commande | Objectif | Définie dans | Exécutée |
|---|---|---|---|
| `./gradlew build` | Compiler, tester, produire le JAR + rapport JaCoCo | `back/build.gradle` | CI (`backend`), release, local |
| `./gradlew sonar` | Analyse SonarQube Cloud du back | `back/build.gradle` (plugin `org.sonarqube`) | CI (`sonar`) |
| `./gradlew bootJar` | Produire le JAR exécutable seul | Spring Boot plugin | `back/Dockerfile` |
| `npm ci` | Installer les dépendances exactes du lockfile | `front/package-lock.json` | CI, release, `front/Dockerfile` |
| `npm run test:ci` | Tous les tests front, headless, avec couverture lcov | `front/package.json` | CI (`frontend`), release |
| `npm run build:prod` | Build Angular de production | `front/package.json` | CI, release, `front/Dockerfile` |
| `sonarqube-scan-action` | Analyse SonarQube Cloud du front | `ci.yml` + `front/sonar-project.properties` | CI (`sonar`) |
| `docker compose build` | Construire les 2 images | `docker-compose.yml` | CI (`docker`), release, local |
| `docker compose up -d --wait` | Démarrer et attendre l'état *healthy* | `docker-compose.yml` | CI (smoke test), local |
| `anchore/scan-action` | Scanner les CVE des images (Grype) | `ci.yml`, `nightly.yml` | CI, nightly |
| `git tag vX.Y.Z && git push --tags` | Déclencher une release | — | Manuel |
| `./scripts/backup.sh` / `rollback.sh` | Sauvegarde / retour arrière | `scripts/` | Manuel ou planifié (cron) |

## 9. Supervision des logs (ELK)

La stack ELK 8.19 (Elasticsearch, Logstash, Kibana) centralise les logs JSON du back (Logback + `logstash-logback-encoder`, profil `json-logs`) et du front (journal d'accès NGINX au format JSON). Elle tourne **en local uniquement** (≈ 3,5 Go de RAM, prévoir 4 Go dans Docker Desktop) et n'est pas intégrée au pipeline CI/CD.

```bash
docker compose -f docker-compose-elk.yml up -d                                   # 1. ELK (2-3 min au 1er lancement)
docker compose -f docker-compose.yml -f docker-compose.logging.yml up -d --build # 2. application + envoi des logs
./scripts/generate-traffic.sh 50                                                 # 3. trafic de démonstration
```

Kibana : http://localhost:5601 → **Dashboards → « MicroCRM - Supervision »** (importé automatiquement par le service `setup`) : erreurs, niveaux de log, top des URL en erreur, volume par service, temps de réponse moyen, journal des erreurs.

| Fichier | Rôle |
|---|---|
| `elk/logstash/pipeline/microcrm.conf` | Entrée GELF → parsing JSON → normalisation (niveau, durée) → index `microcrm-logs-AAAA.MM.JJ` |
| `elk/setup/index-template.json` | Types des champs (keyword, integer, float) |
| `elk/kibana/microcrm-dashboard.ndjson` | Vue de données, visualisations et dashboard |

Arrêt : `docker compose -f docker-compose-elk.yml down` (ajouter `-v` pour supprimer les données Elasticsearch).

## 10. Métriques DORA et KPI

```bash
GITHUB_TOKEN=$(gh auth token) python3 scripts/pipeline_metrics.py --days 30   # -> docs/metrics-report.md
```

Le script (Python standard, sans dépendance) calcule à partir de l'historique GitHub Actions : fréquence de déploiement, lead time, taux d'échec des changements, MTTR, durées des jobs et des tests, taux de succès. Il ajoute les mesures SonarQube Cloud (Quality Gate, couverture, vulnérabilités…) et, si ELK tourne, le taux d'erreurs applicatives. La méthode de calcul est détaillée dans la documentation technique (§6).
