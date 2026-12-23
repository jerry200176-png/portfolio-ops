#!/usr/bin/env python3
"""Read-only, evidence-derived production identity probe for Tier-0 products."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from functools import partial
from pathlib import Path
from typing import Callable

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VERIFIED_COMMITS = ROOT / "state/verified-private-commits.yaml"
SHA40 = re.compile(r"^[0-9a-f]{40}$", re.IGNORECASE)
REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
PENDING_STATES = frozenset({"waiting", "pending", "queued", "in_progress"})


def fetch_json(url: str, timeout: float = 8.0, *, allow_plain_health: bool = False) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "portfolio-ops-identity-probe"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = response.read().decode("utf-8")
        # Firefly's health endpoint returns HTTP 200 and the literal body OK.
        if allow_plain_health and response.status == 200 and body.strip() == "OK":
            return {"status": "ok"}
    payload = json.loads(body)
    if not isinstance(payload, dict):
        raise ValueError("response is not a JSON object")
    return payload


def fetch_github(path: str) -> dict | list:
    """Use the existing gh identity; never include CLI stderr or token in reports."""
    completed = subprocess.run(
        ["gh", "api", path], capture_output=True, text=True, check=False, timeout=10
    )
    if completed.returncode:
        raise RuntimeError("GitHub evidence unavailable")
    return json.loads(completed.stdout)


def fetch_public_github(path: str) -> dict | list:
    """Read GitHub evidence with no credentials, even when a token is available."""
    request = urllib.request.Request(f"https://api.github.com/{path}", headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "portfolio-ops-identity-probe",
    })
    with urllib.request.urlopen(request, timeout=8) as response:
        payload = json.load(response)
    if not isinstance(payload, (dict, list)):
        raise ValueError("GitHub evidence response has an unexpected shape")
    return payload


def age_hours(value: str, now: datetime) -> int | None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return None
        return max(0, int((now - parsed).total_seconds() // 3600))
    except (AttributeError, TypeError, ValueError):
        return None


def pending_deployment(repo: str, serving_sha: str | None, now: datetime,
                       github_fetch: Callable[[str], dict | list]) -> dict:
    result = {
        "candidate_sha": None,
        "candidate_state": "UNKNOWN",
        "candidate_age_hours": None,
        "protected_blocker": "UNKNOWN",
        "candidate_evidence": None,
        "blocker_evidence": None,
        "github_evidence_error": None,
    }
    if not REPO.fullmatch(repo):
        return result
    try:
        deployments = github_fetch(f"repos/{repo}/deployments?per_page=20")
        if not isinstance(deployments, list):
            return result
        production = [d for d in deployments if isinstance(d, dict)
                      and "production" in str(d.get("environment", "")).lower()]
        if not production:
            return result
        latest = max(production, key=lambda d: str(d.get("created_at") or ""))
        sha = latest.get("sha")
        deployment_id = latest.get("id")
        if not isinstance(sha, str) or not SHA40.fullmatch(sha) or not isinstance(deployment_id, int):
            return result
        statuses = github_fetch(f"repos/{repo}/deployments/{deployment_id}/statuses?per_page=20")
        if not isinstance(statuses, list) or not statuses:
            return result
        latest_status = max((s for s in statuses if isinstance(s, dict)),
                            key=lambda s: str(s.get("created_at") or ""), default={})
        state = latest_status.get("state")
        if state not in PENDING_STATES or sha.lower() == serving_sha:
            return result
        result.update({
            "candidate_sha": sha.lower(),
            "candidate_state": state.upper(),
            "candidate_age_hours": age_hours(latest.get("created_at"), now),
            "candidate_evidence": f"https://api.github.com/repos/{repo}/deployments/{deployment_id}",
        })
        if state != "waiting":
            return result
        runs = github_fetch(f"repos/{repo}/actions/runs?head_sha={sha}&status=waiting&per_page=20")
        workflow_runs = runs.get("workflow_runs", []) if isinstance(runs, dict) else []
        waiting = [run for run in workflow_runs if isinstance(run, dict)
                   and run.get("head_sha") == sha and run.get("status") == "waiting"]
        for run in waiting:
            run_id = run.get("id")
            if not isinstance(run_id, int):
                continue
            pending = github_fetch(f"repos/{repo}/actions/runs/{run_id}/pending_deployments")
            if not isinstance(pending, list):
                continue
            for item in pending:
                environment = item.get("environment") or {}
                if environment.get("name") != latest.get("environment"):
                    continue
                if item.get("reviewers"):
                    result["protected_blocker"] = "ENVIRONMENT_REVIEW_REQUIRED"
                    result["blocker_evidence"] = f"https://github.com/{repo}/actions/runs/{run_id}"
                    return result
    except (OSError, subprocess.TimeoutExpired, RuntimeError, ValueError, TypeError, KeyError):
        scope = "Approval" if result["candidate_sha"] else "Candidate"
        result["github_evidence_error"] = f"{scope} evidence unavailable"
        return result
    return result


def probe(portfolio: dict, fetch: Callable[[str], dict], now: datetime,
          github_fetch: Callable[[str], dict | list] | None = None, *,
          health_fetch: Callable[[str], dict] | None = None) -> dict:
    """Classify only what the configured read-only endpoints actually prove.

    RUNTIME_VERIFIED means a full source SHA was observed and the health endpoint was
    healthy in this probe. It is independent of the recorded inventory SHA.
    MERGED cannot be inferred from runtime endpoints and is never invented.
    """
    projects = []
    for project in portfolio.get("projects", []):
        if project.get("production_status", "live") != "live":
            continue  # staged/none: not production yet, so no mandatory production probe
        prod = project.get("production") or {}
        expected = str(project.get("source_commit") or "")
        row = {
            "id": project["id"],
            "observed_at": now.isoformat(),
            "inventory_source_commit": expected or None,
            "serving_sha": None,
            "health": "UNKNOWN",
            "delivery_state": "UNKNOWN",
            "verification_scope": "runtime_identity_and_health_only",
            "product_acceptance": "UNKNOWN",
            "artifact_digest": "UNKNOWN",
            "inventory_match": None,
            "inventory_age_hours": age_hours(str(project.get("last_verified_at") or ""), now),
            "health_details": {},
            "errors": [],
        }
        health_url = prod.get("health_url")
        version_url = prod.get("version_url")
        if health_url:
            try:
                read_health = health_fetch if prod.get("health_format") == "ok-text" else None
                health = (read_health or fetch)(health_url)
                row["health_details"] = {
                    key: health[key]
                    for key in ("rate_limit_mode", "rate_limit_grade")
                    if isinstance(health.get(key), (str, bool, int, float))
                }
                has_health = health.get("status") == "ok" or health.get("ok") is True
                if has_health:
                    rate_limit_grade = str(health.get("rate_limit_grade") or "").lower()
                    if rate_limit_grade.startswith("degraded"):
                        row["health"] = "DEGRADED"
                    else:
                        row["health"] = "HEALTHY"
                elif "status" in health or health.get("ok") is False:
                    row["health"] = "UNHEALTHY"
            except (OSError, TimeoutError, ValueError, TypeError, KeyError) as exc:
                row["errors"].append(f"health probe failed: {type(exc).__name__}")
        else:
            row["errors"].append("health URL missing")
        if version_url:
            try:
                version = fetch(version_url)
                sha = version.get("build_sha") or version.get("commit") or version.get("hash")
                if isinstance(sha, str) and SHA40.fullmatch(sha):
                    row["serving_sha"] = sha.lower()
                else:
                    row["errors"].append("full source SHA missing from version response")
            except (OSError, TimeoutError, ValueError, TypeError, KeyError) as exc:
                row["errors"].append(f"version probe failed: {type(exc).__name__}")
        else:
            row["errors"].append("version URL missing")

        if row["serving_sha"]:
            row["delivery_state"] = {
                "HEALTHY": "RUNTIME_VERIFIED",
                "DEGRADED": "RUNTIME_DEGRADED",
                "UNHEALTHY": "RUNTIME_UNHEALTHY",
                "UNKNOWN": "DEPLOYED",
            }[row["health"]]
            if SHA40.fullmatch(expected):
                row["inventory_match"] = expected.lower() == row["serving_sha"]
        if github_fetch is not None:
            row.update(pending_deployment(str(project.get("github_repo") or ""),
                                          row["serving_sha"], now, github_fetch))
        else:
            row.update(pending_deployment("", row["serving_sha"], now, lambda _: []))
        projects.append(row)
    return {"generated_at": now.isoformat(), "projects": projects}


def render_markdown(report: dict) -> str:
    rows = [
        "## Production identity (read-only observation)",
        f"Generated: `{report['generated_at']}`",
        "RUNTIME_VERIFIED = full runtime SHA plus healthy endpoint; RUNTIME_DEGRADED / RUNTIME_UNHEALTHY = full SHA with corresponding health state; DEPLOYED = SHA observed but health unknown; UNKNOWN = no full runtime SHA. Product acceptance remains UNKNOWN; MERGED is not inferred from runtime endpoints.",
    ]
    if report.get("github_evidence_scope") == "public":
        rows.append("Candidate and approval evidence uses GitHub's anonymous public API. Unavailable evidence remains UNKNOWN.")
    rows.extend([
        "",
        "| Product | Runtime state / SHA | Health details | Artifact digest | Inventory age / match | Pending candidate / age | Protected blocker | Product acceptance |",
        "|---|---|---|---|---|---|---|---|",
    ])
    evidence = []
    for row in report["projects"]:
        match = "UNKNOWN" if row["inventory_match"] is None else ("YES" if row["inventory_match"] else "NO")
        rows.append(
            f"| {row['id']} | {row['delivery_state']} / `{row['serving_sha'] or 'UNKNOWN'}` "
            f"(observed {row['observed_at']}) | "
            f"{row['health']} {json.dumps(row.get('health_details', {}), sort_keys=True)} | "
            f"{row.get('artifact_digest', 'UNKNOWN')} | "
            f"{row['inventory_age_hours'] if row['inventory_age_hours'] is not None else 'UNKNOWN'}h / {match} "
            f"(`{row['inventory_source_commit'] or 'UNKNOWN'}`) | "
            f"`{row['candidate_sha'] or 'UNKNOWN'}` / "
            f"{row['candidate_age_hours'] if row['candidate_age_hours'] is not None else 'UNKNOWN'}h "
            f"({row['candidate_state']}) | {row['protected_blocker']} | {row['product_acceptance']} |"
        )
        if row["candidate_evidence"]:
            evidence.append(f"- {row['id']} candidate: {row['candidate_evidence']}")
        if row["blocker_evidence"]:
            evidence.append(f"- {row['id']} blocker: {row['blocker_evidence']}")
        if row.get("github_evidence_error"):
            evidence.append(f"- {row['id']}: {row['github_evidence_error']}")
    if evidence:
        rows.extend(["", "Evidence:", *evidence])
    return "\n".join(rows) + "\n"


def load_verified_commits(path: Path | None) -> frozenset[tuple[str, str]]:
    """Load PR-reviewed (github_repo, full_sha) attestations for private repos.

    Fails closed: missing, unreadable, or malformed files/entries produce no match.
    """
    if path is None or not path.is_file():
        return frozenset()
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return frozenset()
    if not isinstance(raw, dict):
        return frozenset()
    entries = raw.get("verified_commits")
    if not isinstance(entries, list):
        return frozenset()
    verified: set[tuple[str, str]] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        repo = entry.get("github_repo")
        commit = entry.get("commit")
        if (isinstance(repo, str) and REPO.fullmatch(repo)
                and isinstance(commit, str) and SHA40.fullmatch(commit)):
            verified.add((repo.lower(), commit.lower()))
    return frozenset(verified)


def compare_on_main(repo: str, sha: str, github_fetch: Callable[[str], dict | list]) -> str:
    """Return 'merged', 'unmerged', or 'unavailable' from live GitHub compare."""
    if not REPO.fullmatch(repo) or not SHA40.fullmatch(sha):
        return "unavailable"
    try:
        compared = github_fetch(f"repos/{repo}/compare/{sha}...main")
    except Exception:  # noqa: BLE001 - any unavailable evidence must fail closed
        return "unavailable"
    if not isinstance(compared, dict):
        return "unavailable"
    status = compared.get("status")
    if status in ("ahead", "identical"):
        return "merged"
    if status in ("behind", "diverged"):
        return "unmerged"
    return "unavailable"


def merged_on_main(
    repo: str,
    sha: str,
    github_fetch: Callable[[str], dict | list],
    *,
    verified_commits: frozenset[tuple[str, str]] | set[tuple[str, str]] | None = None,
) -> bool:
    """True only when GitHub confirms the commit is on main, or—strictly when live
    GitHub is unavailable (e.g. a private repo under --public-github)—when an exact
    (github_repo, full 40-hex commit) attestation exists in verified_commits.

    An explicit live GitHub 'behind'/'diverged' result is never overridden.
    """
    verdict = compare_on_main(repo, sha, github_fetch)
    if verdict == "merged":
        return True
    if verdict == "unmerged":
        return False
    if not verified_commits or not REPO.fullmatch(repo) or not SHA40.fullmatch(sha):
        return False
    return (repo.lower(), sha.lower()) in verified_commits


def write_snapshot(text: str, report: dict, now: datetime, ttl_hours: int = 24) -> str:
    """Rewrite only the live-observation fields of portfolio.yaml, for projects whose runtime SHA was observed now.

    A project that could not be observed keeps its old (stale) fields, so it still fails the freshness gate.
    """
    observed = {row["id"]: row["serving_sha"] for row in report["projects"]
                if row["serving_sha"] and str(row["delivery_state"]).startswith("RUNTIME_")}
    if not observed:
        return text
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    values = {"last_verified_at": stamp, "evidence_expires_at": (now + timedelta(hours=ttl_hours)).strftime("%Y-%m-%dT%H:%M:%SZ")}
    in_projects, current, out = False, None, []
    for line in text.splitlines(keepends=True):
        if line[:1] not in (" ", "\n", "\r", "#"):
            in_projects, current = line.startswith("projects:"), None  # same ids also appear under meta:
        entry = re.match(r"  - id: (\S+)", line)
        if entry:
            current = entry.group(1) if in_projects else None
        field = re.match(r"(    )(last_verified_at|source_commit|evidence_expires_at): ", line)
        if field and current in observed:
            value = observed[current] if field.group(2) == "source_commit" else values[field.group(2)]
            line = f'{field.group(1)}{field.group(2)}: "{value}"\n'
        elif line.startswith("updated_at: "):
            line = f'updated_at: "{stamp}"\n'
        out.append(line)
    return "".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fail-on-unhealthy", action="store_true")
    parser.add_argument("--json-out", type=Path)
    parser.add_argument("--github-summary", action="store_true")
    parser.add_argument("--public-github", action="store_true", help="read GitHub candidate evidence without credentials")
    parser.add_argument("--portfolio", type=Path, default=ROOT / "portfolio.yaml")
    parser.add_argument(
        "--verified-commits",
        type=Path,
        default=DEFAULT_VERIFIED_COMMITS,
        help="read-only PR-reviewed (github_repo, commit) attestations for private repos",
    )
    parser.add_argument("--write-snapshot", action="store_true",
                        help="first record the runtime SHA observed now in --portfolio (scheduled refresh only)")
    args = parser.parse_args(argv)
    portfolio = yaml.safe_load(args.portfolio.read_text(encoding="utf-8"))
    if args.write_snapshot:
        now = datetime.now(timezone.utc)
        observed = probe(portfolio, fetch_json, now, lambda _: [], health_fetch=partial(fetch_json, allow_plain_health=True))
        repos = {str(p.get("id")): str(p.get("github_repo") or "") for p in portfolio.get("projects", [])}
        github = fetch_public_github if args.public_github else fetch_github
        verified_commits = load_verified_commits(args.verified_commits)
        # Only a runtime SHA verified on main (live GitHub, or exact PR-reviewed private-repo
        # attestation when live GitHub is unavailable) may refresh the snapshot.
        observed["projects"] = [
            row for row in observed["projects"]
            if row["serving_sha"] and merged_on_main(
                repos.get(row["id"], ""),
                row["serving_sha"],
                github,
                verified_commits=verified_commits,
            )
        ]
        ttl = int((portfolio.get("freshness") or {}).get("status_ttl_hours", 24))
        args.portfolio.write_text(write_snapshot(args.portfolio.read_text(encoding="utf-8"), observed, now, ttl), encoding="utf-8")
        portfolio = yaml.safe_load(args.portfolio.read_text(encoding="utf-8"))
    report = probe(
        portfolio, fetch_json, datetime.now(timezone.utc),
        fetch_public_github if args.public_github else fetch_github,
        health_fetch=partial(fetch_json, allow_plain_health=True),
    )
    if args.public_github:
        report["github_evidence_scope"] = "public"
    markdown = render_markdown(report)
    print(markdown, end="")
    if args.json_out:
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if args.github_summary and summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write(markdown)
    failures = []
    for row in report["projects"]:
        if row["delivery_state"] == "UNKNOWN" or row["health"] != "HEALTHY" or row["inventory_match"] is not True:
            failures.append(f"{row['id']}: {row['delivery_state']}, health={row['health']}, inventory_match={row['inventory_match']}")
    if failures:
        print("\nProduction identity findings:", file=sys.stderr)
        for failure in failures:
            print(f"- {failure}", file=sys.stderr)
    return 1 if args.fail_on_unhealthy and failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
