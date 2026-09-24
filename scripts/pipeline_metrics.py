#!/usr/bin/env python3
"""
Calcul des métriques DORA et des KPI du pipeline MicroCRM.

Sources :
  - API GitHub Actions  : exécutions du workflow CI/CD (durées, statuts, commits)
  - API SonarQube Cloud : Quality Gate et mesures (projets publics : pas de token requis)
  - Elasticsearch (opt.): taux d'erreurs applicatives collectées par ELK

Usage :
  python3 scripts/pipeline_metrics.py                       # écrit docs/metrics-report.md
  GITHUB_TOKEN=$(gh auth token) python3 scripts/pipeline_metrics.py --days 30
Aucune dépendance externe (bibliothèque standard Python 3.9+).
"""
import argparse
import json
import os
import statistics
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

REPO = os.environ.get("GITHUB_REPOSITORY", "astriiiixxxx/projet9")
SONAR_PROJECTS = {
    "back": os.environ.get("SONAR_PROJECT_KEY_BACK", "astriiiixxxx_projet9-back"),
    "front": os.environ.get("SONAR_PROJECT_KEY_FRONT", "astriiiixxxx_projet9-front"),
}
ES_URL = os.environ.get("ES_URL", "http://localhost:9200")

# Noms des jobs / étapes tels que définis dans .github/workflows/ci.yml
JOB_BACK = "Back-end · build & tests"
JOB_FRONT = "Front-end · build & tests"
JOB_SONAR = "SonarQube Cloud · qualité & sécurité"
JOB_DOCKER = "Docker · build, smoke test & publication"
STEP_BACK_TESTS = "Build + tests unitaires/intégration + couverture JaCoCo"
STEP_FRONT_TESTS = "Tests unitaires Karma/Jasmine (Chrome headless) + couverture"


# ----------------------------------------------------------------------------- utilitaires
def parse_ts(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def minutes(delta):
    return delta.total_seconds() / 60


def fmt_duration(mins):
    if mins is None:
        return "n/d"
    if mins < 1:
        return f"{mins * 60:.0f} s"
    if mins < 120:
        return f"{mins:.1f} min"
    return f"{mins / 60:.1f} h"


def median_or_none(values):
    return statistics.median(values) if values else None


def http_get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def github(path, token):
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return http_get(f"https://api.github.com/repos/{REPO}{path}", headers)


# ------------------------------------------------------------------------ collecte GitHub
def fetch_runs(token, days):
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    runs, page = [], 1
    while True:
        data = github(f"/actions/workflows/ci.yml/runs?per_page=100&page={page}&created=%3E%3D{since}", token)
        runs.extend(data.get("workflow_runs", []))
        if len(data.get("workflow_runs", [])) < 100:
            return runs
        page += 1


def fetch_jobs(token, run_id):
    return github(f"/actions/runs/{run_id}/jobs?per_page=50", token).get("jobs", [])


# ----------------------------------------------------------------------------- calculs
def dora_metrics(runs, days):
    """
    Déploiement = exécution du workflow CI/CD déclenchée par un push sur main (elle publie les images GHCR).
    - Deployment Frequency : déploiements réussis / nombre de semaines de la période
    - Lead Time for Changes : date du commit -> fin de l'exécution qui a publié l'image (médiane)
    - Change Failure Rate   : exécutions push-main en échec / exécutions push-main terminées
    - MTTR                  : après un échec sur main, délai jusqu'à la prochaine exécution réussie (moyenne)
    """
    main_runs = sorted(
        [r for r in runs if r["event"] == "push" and r["head_branch"] == "main" and r["status"] == "completed"
         and r["conclusion"] in ("success", "failure")],
        key=lambda r: parse_ts(r["created_at"]),
    )
    deployments = [r for r in main_runs if r["conclusion"] == "success"]
    failures = [r for r in main_runs if r["conclusion"] == "failure"]

    lead_times = []
    for r in deployments:
        commit_ts = parse_ts((r.get("head_commit") or {}).get("timestamp"))
        end_ts = parse_ts(r["updated_at"])
        if commit_ts and end_ts:
            lead_times.append(minutes(end_ts - commit_ts))

    restore_times, pending_failure = [], None
    for r in main_runs:
        if r["conclusion"] == "failure" and pending_failure is None:
            pending_failure = parse_ts(r["updated_at"])
        elif r["conclusion"] == "success" and pending_failure is not None:
            restore_times.append(minutes(parse_ts(r["updated_at"]) - pending_failure))
            pending_failure = None

    weeks = max(days / 7, 1)
    return {
        "main_runs": len(main_runs),
        "deployments": len(deployments),
        "deploy_per_week": len(deployments) / weeks,
        "lead_time_median": median_or_none(lead_times),
        "lead_time_samples": len(lead_times),
        "change_failure_rate": (len(failures) / len(main_runs) * 100) if main_runs else None,
        "mttr_mean": statistics.mean(restore_times) if restore_times else None,
        "mttr_samples": len(restore_times),
        "unresolved_failure": pending_failure is not None,
    }


def job_kpis(runs_with_jobs):
    """Durées médianes par job et par étape de test, sur les exécutions réussies."""
    durations = {JOB_BACK: [], JOB_FRONT: [], JOB_SONAR: [], JOB_DOCKER: [], "pipeline": [],
                 STEP_BACK_TESTS: [], STEP_FRONT_TESTS: []}
    for run, jobs in runs_with_jobs:
        if run["conclusion"] != "success":
            continue
        start, end = parse_ts(run.get("run_started_at")), parse_ts(run["updated_at"])
        if start and end:
            durations["pipeline"].append(minutes(end - start))
        for job in jobs:
            name = job["name"].split(" / ")[-1]  # appels via nightly : "full-ci / Back-end ..."
            if name in durations and job.get("started_at") and job.get("completed_at"):
                durations[name].append(minutes(parse_ts(job["completed_at"]) - parse_ts(job["started_at"])))
            for step in job.get("steps", []):
                if step["name"] in durations and step.get("started_at") and step.get("completed_at"):
                    durations[step["name"]].append(
                        minutes(parse_ts(step["completed_at"]) - parse_ts(step["started_at"])))
    return {k: (median_or_none(v), len(v)) for k, v in durations.items()}


def success_rate(runs):
    done = [r for r in runs if r["status"] == "completed" and r["conclusion"] in ("success", "failure")]
    ok = [r for r in done if r["conclusion"] == "success"]
    return (len(ok) / len(done) * 100 if done else None), len(done)


# ------------------------------------------------------------------ SonarQube Cloud & ELK
SONAR_METRICS = ("alert_status,bugs,vulnerabilities,security_hotspots,code_smells,coverage,"
                 "duplicated_lines_density,cognitive_complexity,ncloc,sqale_rating,security_rating,reliability_rating")


def sonar_measures(project_key):
    url = (f"https://sonarcloud.io/api/measures/component?component={project_key}"
           f"&metricKeys={SONAR_METRICS}")
    data = http_get(url)
    return {m["metric"]: m.get("value") for m in data["component"]["measures"]}


def elk_error_rate(days):
    body = json.dumps({
        "size": 0,
        "query": {"range": {"@timestamp": {"gte": f"now-{days}d"}}},
        "aggs": {"levels": {"terms": {"field": "level"}}, "services": {"terms": {"field": "service"}}},
    }).encode()
    req = urllib.request.Request(f"{ES_URL}/microcrm-logs-*/_search", data=body,
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode())
    total = data["hits"]["total"]["value"]
    levels = {b["key"]: b["doc_count"] for b in data["aggregations"]["levels"]["buckets"]}
    return total, levels


# ------------------------------------------------------------------------------- rapport
RATING = {"1.0": "A", "2.0": "B", "3.0": "C", "4.0": "D", "5.0": "E"}


def dora_level(metric, value):
    """Classement indicatif d'après les seuils publiés par DORA (State of DevOps)."""
    if value is None:
        return "n/d"
    if metric == "deploy_per_week":
        return "Elite" if value >= 7 else "High" if value >= 1 else "Medium" if value >= 0.25 else "Low"
    if metric == "lead_time":
        return "Elite" if value < 60 * 24 else "High" if value < 60 * 24 * 7 else "Medium" if value < 60 * 24 * 30 else "Low"
    if metric == "cfr":
        return "Elite" if value <= 5 else "High" if value <= 10 else "Medium" if value <= 15 else "Low"
    if metric == "mttr":
        return "Elite" if value < 60 else "High" if value < 60 * 24 else "Medium" if value < 60 * 24 * 7 else "Low"
    return "n/d"


def build_report(days, dora, kpis, rate, sonar, elk):
    now = datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")
    cfr = dora["change_failure_rate"]
    cfr_txt = "n/d" if cfr is None else f"{cfr:.0f} %"
    out = [f"# Rapport de métriques MicroCRM\n",
           f"Période analysée : {days} derniers jours — généré le {now} par `scripts/pipeline_metrics.py`.\n",
           "## Métriques DORA (source : historique GitHub Actions)\n",
           "| Métrique | Valeur | Échantillon | Niveau DORA indicatif |",
           "|---|---|---|---|",
           f"| Deployment Frequency | {dora['deploy_per_week']:.1f} déploiement(s)/semaine ({dora['deployments']} au total) "
           f"| {dora['main_runs']} exécutions sur main | {dora_level('deploy_per_week', dora['deploy_per_week'])} |",
           f"| Lead Time for Changes (médiane) | {fmt_duration(dora['lead_time_median'])} | {dora['lead_time_samples']} déploiements "
           f"| {dora_level('lead_time', dora['lead_time_median'])} |",
           f"| Change Failure Rate | {cfr_txt} "
           f"| {dora['main_runs']} exécutions sur main | {dora_level('cfr', dora['change_failure_rate'])} |",
           f"| MTTR (moyenne) | {fmt_duration(dora['mttr_mean'])} | {dora['mttr_samples']} incident(s) "
           f"| {dora_level('mttr', dora['mttr_mean'])} |",
           ""]
    if dora["unresolved_failure"]:
        out.append("> ⚠️ La dernière exécution sur main est en échec : un incident est encore ouvert.\n")

    out += ["## KPI du pipeline (médianes sur les exécutions réussies)\n",
            "| KPI | Valeur | Échantillon |", "|---|---|---|"]
    labels = [("pipeline", "Durée totale du pipeline CI/CD"), (JOB_BACK, "Job back-end (build + tests)"),
              (STEP_BACK_TESTS, "  dont étape Gradle build + tests"), (JOB_FRONT, "Job front-end (build + tests)"),
              (STEP_FRONT_TESTS, "  dont étape tests Karma"), (JOB_SONAR, "Job analyse SonarQube"),
              (JOB_DOCKER, "Job Docker (build, smoke test, scan, push)")]
    for key, label in labels:
        value, n = kpis.get(key, (None, 0))
        out.append(f"| {label} | {fmt_duration(value)} | {n} |")
    out.append(f"| Taux de succès du workflow (tous déclencheurs) | "
               f"{'n/d' if rate[0] is None else f'{rate[0]:.0f} %'} | {rate[1]} exécutions |\n")

    out += ["## Qualité et sécurité (SonarQube Cloud)\n"]
    if sonar:
        out += ["| Mesure | Back-end | Front-end |", "|---|---|---|"]
        rows = [("alert_status", "Quality Gate"), ("bugs", "Bugs"), ("vulnerabilities", "Vulnérabilités"),
                ("security_hotspots", "Security Hotspots"), ("code_smells", "Code smells"),
                ("coverage", "Couverture (%)"), ("duplicated_lines_density", "Duplication (%)"),
                ("cognitive_complexity", "Complexité cognitive"), ("ncloc", "Lignes de code"),
                ("security_rating", "Note sécurité"), ("reliability_rating", "Note fiabilité"),
                ("sqale_rating", "Note maintenabilité")]
        for key, label in rows:
            vals = []
            for side in ("back", "front"):
                v = (sonar.get(side) or {}).get(key, "n/d")
                vals.append(RATING.get(v, v) if key.endswith("_rating") else v)
            out.append(f"| {label} | {vals[0]} | {vals[1]} |")
        out.append("")
    else:
        out.append("_SonarQube Cloud injoignable ou projets non publics._\n")

    out += ["## Indicateurs applicatifs (ELK)\n"]
    if elk:
        total, levels = elk
        errors = levels.get("ERROR", 0)
        warns = levels.get("WARN", 0)
        out += ["| Indicateur | Valeur |", "|---|---|",
                f"| Événements de logs | {total} |",
                f"| Taux d'erreurs (ERROR / total) | {errors / total * 100 if total else 0:.2f} % |",
                f"| Taux d'avertissements (WARN / total) | {warns / total * 100 if total else 0:.2f} % |", ""]
    else:
        out.append("_Elasticsearch non joignable (stack ELK arrêtée) : section ignorée._\n")
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--days", type=int, default=30, help="période analysée (jours)")
    parser.add_argument("--output", default="docs/metrics-report.md")
    parser.add_argument("--max-job-details", type=int, default=30, help="nb max d'exécutions dont on lit les jobs")
    args = parser.parse_args()
    token = os.environ.get("GITHUB_TOKEN")

    try:
        runs = fetch_runs(token, args.days)
    except urllib.error.HTTPError as err:
        sys.exit(f"Erreur API GitHub ({err.code}). Pour un dépôt privé, définir GITHUB_TOKEN.")
    print(f"{len(runs)} exécutions du workflow CI/CD récupérées", file=sys.stderr)

    finished = [r for r in runs if r["status"] == "completed"][: args.max_job_details]
    runs_with_jobs = [(r, fetch_jobs(token, r["id"])) for r in finished]

    sonar = {}
    for side, key in SONAR_PROJECTS.items():
        try:
            sonar[side] = sonar_measures(key)
        except (urllib.error.URLError, KeyError) as err:
            print(f"SonarQube {side} : {err}", file=sys.stderr)
    try:
        elk = elk_error_rate(args.days)
    except (urllib.error.URLError, OSError, KeyError):
        elk = None

    report = build_report(args.days, dora_metrics(runs, args.days), job_kpis(runs_with_jobs),
                          success_rate(runs), sonar, elk)
    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(report)
    print(report)


if __name__ == "__main__":
    main()
