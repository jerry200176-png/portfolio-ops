"""Production status comes from live endpoint evidence, never stale inventory."""

from __future__ import annotations

import importlib.util
import io
import json
import unittest
import urllib.error
from contextlib import redirect_stdout
from datetime import datetime, timezone
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "production_identity", ROOT / "scripts/check-production-identity.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)

SHA_A = "a" * 40
SHA_B = "b" * 40
NOW = datetime(2026, 10, 4, tzinfo=timezone.utc)


def portfolio(expected: str = SHA_A) -> dict:
    return {
        "projects": [{
            "id": "sample",
            "github_repo": "example/sample",
            "source_commit": expected,
            "last_verified_at": "2026-10-02T00:00:00Z",
            "production": {
                "health_url": "https://example.test/health",
                "version_url": "https://example.test/version",
            },
        }]
    }


class ProductionIdentityTests(unittest.TestCase):
    def test_write_snapshot_updates_only_observed_projects(self) -> None:
        text = (
            'updated_at: "2026-10-01T00:00:00Z"\n'
            "projects:\n"
            "  - id: seen\n"
            '    last_verified_at: "2026-10-01T00:00:00Z" \n'
            f'    source_commit: "{SHA_A}"\n'
            '    evidence_expires_at: "2026-10-02T00:00:00Z"\n'
            "  - id: unseen\n"
            f'    source_commit: "{SHA_A}"\n'
            "meta:\n"
            "  - id: seen\n"
            f'    source_commit: "{SHA_A}"\n'
        )
        report = {"projects": [
            {"id": "seen", "serving_sha": SHA_B, "delivery_state": "RUNTIME_DEGRADED"},
            {"id": "unseen", "serving_sha": None, "delivery_state": "UNKNOWN"},
        ]}
        out = MODULE.write_snapshot(text, report, NOW)
        self.assertEqual(out.count(SHA_B), 1)
        self.assertEqual(out.count(SHA_A), 2)  # the unobserved project and the meta entry keep theirs
        self.assertIn('updated_at: "2026-10-04T00:00:00Z"', out)
        self.assertIn('    last_verified_at: "2026-10-04T00:00:00Z"', out)
        self.assertIn('    evidence_expires_at: "2026-10-05T00:00:00Z"', out)
        nothing = {"projects": [{"id": "seen", "serving_sha": None, "delivery_state": "UNKNOWN"}]}
        self.assertEqual(MODULE.write_snapshot(text, nothing, NOW), text)


    def test_merged_on_main_fails_closed(self) -> None:
        self.assertTrue(MODULE.merged_on_main("o/r", SHA_A, lambda _: {"status": "ahead"}))
        self.assertTrue(MODULE.merged_on_main("o/r", SHA_A, lambda _: {"status": "identical"}))
        self.assertFalse(MODULE.merged_on_main("o/r", SHA_A, lambda _: {"status": "diverged"}))

        def unavailable(_: str) -> dict:
            raise RuntimeError("404")
        self.assertFalse(MODULE.merged_on_main("o/r", SHA_A, unavailable))
        self.assertFalse(
            MODULE.merged_on_main("o/r", SHA_A, unavailable, verified_commits={("o/r", SHA_B)})
        )
        self.assertFalse(
            MODULE.merged_on_main("o/r", SHA_A, unavailable, verified_commits={("o/other", SHA_A)})
        )
        self.assertTrue(
            MODULE.merged_on_main("O/R", SHA_A.upper(), unavailable, verified_commits={("o/r", SHA_A)})
        )

    def test_live_github_unmerged_cannot_be_overridden_by_verified_commits(self) -> None:
        attested = frozenset({("o/r", SHA_A)})
        for status in ("diverged", "behind"):
            self.assertFalse(
                MODULE.merged_on_main(
                    "o/r", SHA_A, lambda _p, s=status: {"status": s}, verified_commits=attested
                )
            )

    def test_load_verified_commits_fails_closed_on_malformed_entries(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(MODULE.load_verified_commits(root / "missing.yaml"), frozenset())
            bad_yaml = root / "bad.yaml"
            bad_yaml.write_text(":::[not yaml", encoding="utf-8")
            self.assertEqual(MODULE.load_verified_commits(bad_yaml), frozenset())
            mixed = root / "mixed.yaml"
            mixed.write_text(
                "schema_version: 1\n"
                "verified_commits:\n"
                "  - github_repo: example/private\n"
                "    commit: shortsha\n"
                "  - github_repo: bad repo\n"
                f"    commit: {SHA_A}\n"
                "  - github_repo: Example/Private\n"
                f"    commit: {SHA_A.upper()}\n",
                encoding="utf-8",
            )
            self.assertEqual(
                MODULE.load_verified_commits(mixed),
                frozenset({("example/private", SHA_A)}),
            )

    def test_private_repo_snapshot_requires_matching_verified_commit_record(self) -> None:
        """Even when portfolio.yaml source_commit == serving_sha == SHA_A, a private repo
        must NOT refresh timestamps without an exact (github_repo, commit) attestation;
        once attested, timestamps refresh and the attestation file stays untouched.
        """
        freshness_spec = importlib.util.spec_from_file_location(
            "portfolio_freshness", ROOT / "scripts/portfolio-freshness.py"
        )
        freshness = importlib.util.module_from_spec(freshness_spec)
        assert freshness_spec.loader is not None
        freshness_spec.loader.exec_module(freshness)

        base_portfolio = (
            "schema_version: 1\n"
            'updated_at: "2020-01-01T00:00:00Z"\n'
            "freshness:\n"
            "  p0_evidence_ttl_hours: 24\n"
            "  inventory_ttl_days: 7\n"
            "  status_ttl_hours: 24\n"
            "projects:\n"
            "  - id: bookkeeping\n"
            "    github_repo: example/bookkeeping\n"
            '    last_verified_at: "2020-01-01T00:00:00Z"\n'
            f'    source_commit: "{SHA_A}"\n'
            '    evidence_expires_at: "2020-01-02T00:00:00Z"\n'
            "    open_p0: 0\n"
            "    production:\n"
            "      health_url: https://example.test/health\n"
            "      version_url: https://example.test/version\n"
        )
        runtime = {
            "https://example.test/health": {"status": "ok"},
            "https://example.test/version": {"build_sha": SHA_A},
        }

        def private_404(path: str) -> dict:
            raise urllib.error.HTTPError(
                f"https://api.github.com/{path}", 404, "Not Found", None, None
            )

        cases = [
            ("missing_record", None, False),
            (
                "mismatched_sha",
                f"schema_version: 1\nverified_commits:\n  - github_repo: example/bookkeeping\n    commit: {SHA_B}\n",
                False,
            ),
            (
                "mismatched_repo",
                f"schema_version: 1\nverified_commits:\n  - github_repo: example/other\n    commit: {SHA_A}\n",
                False,
            ),
            (
                "matching_repo_and_sha",
                f"schema_version: 1\nverified_commits:\n  - github_repo: example/bookkeeping\n    commit: {SHA_A}\n",
                True,
            ),
        ]

        for label, record_body, expect_refreshed in cases:
            with self.subTest(case=label), TemporaryDirectory() as tmp:
                root = Path(tmp)
                portfolio_path = root / "portfolio.yaml"
                portfolio_path.write_text(base_portfolio, encoding="utf-8")
                record_path = root / "verified.yaml"
                if record_body is not None:
                    record_path.write_text(record_body, encoding="utf-8")

                with (
                    patch.object(MODULE, "fetch_json", side_effect=lambda url, **_: runtime[url]),
                    patch.object(MODULE, "fetch_public_github", side_effect=private_404),
                    redirect_stdout(io.StringIO()),
                ):
                    rc = MODULE.main([
                        "--write-snapshot",
                        "--public-github",
                        "--portfolio",
                        str(portfolio_path),
                        "--verified-commits",
                        str(record_path),
                    ])
                self.assertEqual(rc, 0)
                updated_text = portfolio_path.read_text(encoding="utf-8")
                if record_body is not None:
                    # Refresh must never mutate the attestation record.
                    self.assertEqual(record_path.read_text(encoding="utf-8"), record_body)

                if expect_refreshed:
                    self.assertNotIn('last_verified_at: "2020-01-01T00:00:00Z"', updated_text)
                    self.assertNotIn('evidence_expires_at: "2020-01-02T00:00:00Z"', updated_text)
                else:
                    self.assertEqual(updated_text, base_portfolio)

                with redirect_stdout(io.StringIO()):
                    freshness_rc = freshness.main([
                        "--portfolio",
                        str(portfolio_path),
                        "--catalog-dir",
                        str(root / "empty-catalog"),
                        "--fail-on-stale",
                    ])
                self.assertEqual(freshness_rc, 0 if expect_refreshed else 1)

    def test_repo_verified_private_commits_file_is_valid(self) -> None:
        path = MODULE.DEFAULT_VERIFIED_COMMITS
        self.assertTrue(path.is_file(), f"missing {path}")
        raw = MODULE.yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertIsInstance(raw, dict)
        entries = raw.get("verified_commits")
        self.assertIsInstance(entries, list)
        self.assertGreater(len(entries), 0)
        loaded = MODULE.load_verified_commits(path)
        self.assertEqual(len(loaded), len(entries))

    def test_write_snapshot_flag_leaves_unmerged_runtime_sha_stale(self) -> None:
        def unreachable(_: str, **__: object) -> dict:
            raise urllib.error.URLError("offline")
        report = MODULE.probe(portfolio(), unreachable, NOW, lambda _: [])
        report["projects"][0].update({"id": "sample", "serving_sha": SHA_B, "delivery_state": "RUNTIME_VERIFIED"})
        text = (
            'updated_at: "2026-10-01T00:00:00Z"\r\n'
            "projects:\r\n"
            "  - id: sample\r\n"
            "    github_repo: example/sample\r\n"
            "\r\n"
            '    last_verified_at: "2026-10-01T00:00:00Z"\r\n'
            f'    source_commit: "{SHA_A}"\r\n'
        )
        for status, changed in (("diverged", False), ("ahead", True)):
            with TemporaryDirectory() as tmp:
                path = Path(tmp) / "portfolio.yaml"
                path.write_bytes(text.encode())
                with patch.object(MODULE, "probe", side_effect=lambda *a, **k: json.loads(json.dumps(report))), \
                        patch.object(MODULE, "fetch_github", return_value={"status": status}), \
                        redirect_stdout(io.StringIO()):
                    MODULE.main(["--write-snapshot", "--portfolio", str(path)])
                self.assertEqual(SHA_B in path.read_text(), changed, status)

    def test_staged_project_is_not_probed(self) -> None:
        staged = portfolio()
        staged["projects"][0]["production_status"] = "staged"

        def fetch(url: str) -> dict:
            raise AssertionError(f"staged project probed: {url}")

        self.assertEqual(MODULE.probe(staged, fetch, NOW)["projects"], [])

    def test_plain_health_requires_http_200_and_does_not_replace_the_exact_sha(self) -> None:
        health_fetch = partial(MODULE.fetch_json, allow_plain_health=True)
        for health_format, health_status, health_body, version_body, expected_health, expected_state in [
            ("ok-text", 200, b"OK\n", {"commit": SHA_A[:7], "build_sha": SHA_A}, "HEALTHY", "RUNTIME_VERIFIED"),
            ("ok-text", 200, b"OK", {"commit": SHA_A[:7]}, "HEALTHY", "UNKNOWN"),
            ("ok-text", 202, b"OK", {"build_sha": SHA_A}, "UNKNOWN", "DEPLOYED"),
            ("ok-text", 200, b"<html>OK</html>", {"build_sha": SHA_A}, "UNKNOWN", "DEPLOYED"),
            ("json", 200, b"OK", {"build_sha": SHA_A}, "UNKNOWN", "DEPLOYED"),
            ("ok-text", 200, b'{"ok":true,"rate_limit_grade":"degraded_per_isolate"}',
             {"build_sha": SHA_A}, "DEGRADED", "RUNTIME_DEGRADED"),
        ]:
            with self.subTest(health_format=health_format, health_status=health_status, health_body=health_body, version=version_body):
                configured = portfolio()
                configured["projects"][0]["production"]["health_format"] = health_format
                health_response = MagicMock(status=health_status)
                health_response.__enter__.return_value = health_response
                health_response.read.return_value = health_body
                version_response = MagicMock(status=200)
                version_response.__enter__.return_value = version_response
                version_response.read.return_value = json.dumps(version_body).encode()
                with patch.object(MODULE.urllib.request, "urlopen", side_effect=[health_response, version_response]):
                    row = MODULE.probe(configured, MODULE.fetch_json, NOW, health_fetch=health_fetch)["projects"][0]
                self.assertEqual(row["health"], expected_health)
                self.assertEqual(row["delivery_state"], expected_state)

    def test_matching_full_sha_and_health_are_runtime_verified(self) -> None:
        responses = {"https://example.test/health": {"ok": True},
                     "https://example.test/version": {"commit": SHA_A}}
        row = MODULE.probe(portfolio(), responses.__getitem__, NOW)["projects"][0]
        self.assertEqual(row["delivery_state"], "RUNTIME_VERIFIED")
        self.assertEqual(row["health"], "HEALTHY")
        self.assertTrue(row["inventory_match"])

    def test_new_runtime_sha_does_not_relabel_stale_inventory(self) -> None:
        responses = {"https://example.test/health": {"status": "ok"},
                     "https://example.test/version": {"build_sha": SHA_B}}
        row = MODULE.probe(portfolio(), responses.__getitem__, NOW)["projects"][0]
        self.assertEqual(row["delivery_state"], "RUNTIME_VERIFIED")
        self.assertEqual(row["serving_sha"], SHA_B)
        self.assertFalse(row["inventory_match"])
        self.assertIn("NO", MODULE.render_markdown({"generated_at": NOW.isoformat(), "projects": [row]}))

    def test_unhealthy_runtime_is_not_runtime_verified(self) -> None:
        responses = {"https://example.test/health": {"ok": False},
                     "https://example.test/version": {"commit": SHA_A}}
        row = MODULE.probe(portfolio(), responses.__getitem__, NOW)["projects"][0]
        self.assertEqual(row["delivery_state"], "RUNTIME_UNHEALTHY")
        self.assertEqual(row["health"], "UNHEALTHY")

    def test_healthy_endpoint_with_degraded_rate_limit_is_not_healthy(self) -> None:
        responses = {"https://example.test/health": {
                         "ok": True,
                         "rate_limit_mode": "memory",
                         "rate_limit_grade": "degraded_per_isolate",
                     },
                     "https://example.test/version": {"commit": SHA_A}}
        row = MODULE.probe(portfolio(), responses.__getitem__, NOW)["projects"][0]
        self.assertEqual(row["delivery_state"], "RUNTIME_DEGRADED")
        self.assertEqual(row["health"], "DEGRADED")
        self.assertEqual(row["health_details"], {
            "rate_limit_mode": "memory",
            "rate_limit_grade": "degraded_per_isolate",
        })
        markdown = MODULE.render_markdown({"generated_at": NOW.isoformat(), "projects": [row]})
        self.assertIn("RUNTIME_DEGRADED", markdown)
        self.assertIn("degraded_per_isolate", markdown)

    def test_ambiguous_health_is_unknown_and_cannot_verify(self) -> None:
        responses = {"https://example.test/health": {"message": "alive"},
                     "https://example.test/version": {"commit": SHA_A}}
        row = MODULE.probe(portfolio(), responses.__getitem__, NOW)["projects"][0]
        self.assertEqual(row["delivery_state"], "DEPLOYED")
        self.assertEqual(row["health"], "UNKNOWN")

    def test_missing_inventory_identity_does_not_claim_match(self) -> None:
        responses = {"https://example.test/health": {"ok": True},
                     "https://example.test/version": {"commit": SHA_A}}
        row = MODULE.probe(portfolio(""), responses.__getitem__, NOW)["projects"][0]
        self.assertIsNone(row["inventory_match"])
        self.assertEqual(row["product_acceptance"], "UNKNOWN")

    def test_waiting_deployment_with_pending_reviewer_is_protected_blocker(self) -> None:
        responses = {"https://example.test/health": {"ok": True},
                     "https://example.test/version": {"commit": SHA_A}}
        api = {
            "repos/example/sample/deployments?per_page=20": [
                {"id": 42, "sha": SHA_B, "environment": "production-activation",
                 "created_at": "2026-10-03T12:00:00Z"}],
            "repos/example/sample/deployments/42/statuses?per_page=20": [
                {"state": "waiting", "created_at": "2026-10-03T12:01:00Z"}],
            f"repos/example/sample/actions/runs?head_sha={SHA_B}&status=waiting&per_page=20": {
                "workflow_runs": [{"id": 72, "head_sha": SHA_B, "status": "waiting"}]},
            "repos/example/sample/actions/runs/72/pending_deployments": [
                {"environment": {"name": "production-activation"},
                 "reviewers": [{"type": "User", "reviewer": {"login": "owner"}}]}],
        }
        row = MODULE.probe(portfolio(), responses.__getitem__, NOW, api.__getitem__)["projects"][0]
        self.assertEqual(row["candidate_sha"], SHA_B)
        self.assertEqual(row["candidate_state"], "WAITING")
        self.assertEqual(row["candidate_age_hours"], 12)
        self.assertEqual(row["inventory_age_hours"], 48)
        self.assertEqual(row["protected_blocker"], "ENVIRONMENT_REVIEW_REQUIRED")
        self.assertEqual(row["product_acceptance"], "UNKNOWN")

    def test_waiting_without_reviewer_evidence_keeps_blocker_unknown(self) -> None:
        responses = {"https://example.test/health": {"ok": True},
                     "https://example.test/version": {"commit": SHA_A}}
        def api(path: str) -> dict | list:
            if path.endswith("deployments?per_page=20"):
                return [{"id": 42, "sha": SHA_B, "environment": "Production",
                         "created_at": "2026-10-03T12:00:00Z"}]
            if "/statuses?" in path:
                return [{"state": "waiting", "created_at": "2026-10-03T12:01:00Z"}]
            raise RuntimeError("API unavailable")
        row = MODULE.probe(portfolio(), responses.__getitem__, NOW, api)["projects"][0]
        self.assertEqual(row["candidate_sha"], SHA_B)
        self.assertEqual(row["protected_blocker"], "UNKNOWN")
        self.assertEqual(row["github_evidence_error"], "Approval evidence unavailable")

    def test_old_successful_deployment_is_not_candidate(self) -> None:
        responses = {"https://example.test/health": {"ok": True},
                     "https://example.test/version": {"commit": SHA_A}}
        def api(path: str) -> dict | list:
            if path.endswith("deployments?per_page=20"):
                return [{"id": 42, "sha": SHA_B, "environment": "Production",
                         "created_at": "2026-09-01T00:00:00Z"}]
            return [{"state": "success", "created_at": "2026-09-01T00:02:00Z"}]
        row = MODULE.probe(portfolio(), responses.__getitem__, NOW, api)["projects"][0]
        self.assertIsNone(row["candidate_sha"])
        self.assertEqual(row["candidate_state"], "UNKNOWN")

    def test_no_github_access_keeps_candidate_and_blocker_unknown(self) -> None:
        responses = {"https://example.test/health": {"ok": True},
                     "https://example.test/version": {"commit": SHA_A}}
        def api(_path: str) -> dict | list:
            raise RuntimeError("private repo not readable")
        row = MODULE.probe(portfolio(), responses.__getitem__, NOW, api)["projects"][0]
        self.assertIsNone(row["candidate_sha"])
        self.assertEqual(row["protected_blocker"], "UNKNOWN")
        self.assertEqual(row["github_evidence_error"], "Candidate evidence unavailable")

    def test_public_report_cannot_use_available_credentials(self) -> None:
        configured = portfolio()
        configured["projects"].append({**configured["projects"][0], "id": "restricted", "github_repo": "example/restricted"})
        runtime = {"https://example.test/health": {"ok": True}, "https://example.test/version": {"commit": SHA_A}}
        api = {
            "https://api.github.com/repos/example/sample/deployments?per_page=20": [{
                "id": 42, "sha": SHA_B, "environment": "production", "created_at": "2026-10-03T12:00:00Z",
            }],
            "https://api.github.com/repos/example/sample/deployments/42/statuses?per_page=20": [
                {"state": "queued", "created_at": "2026-10-03T12:01:00Z"},
            ],
        }

        def open_public(request, *, timeout):
            self.assertIsNone(request.get_header("Authorization"))
            self.assertTrue(request.full_url.startswith("https://api.github.com/repos/"))
            if "/restricted/" in request.full_url:
                raise urllib.error.HTTPError(request.full_url, 404, "restricted-fixture-detail", None, None)
            response = MagicMock()
            response.__enter__.return_value = response
            response.read.return_value = json.dumps(api[request.full_url]).encode()
            return response

        with TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "portfolio.json"
            output = root / "evidence.json"
            summary = root / "summary.md"
            config.write_text(json.dumps(configured), encoding="utf-8")
            with (
                patch.dict(MODULE.os.environ, {"GH_TOKEN": "synthetic", "GITHUB_STEP_SUMMARY": str(summary)}),
                patch.object(MODULE, "fetch_json", side_effect=runtime.__getitem__),
                patch.object(MODULE.urllib.request, "urlopen", side_effect=open_public),
                patch.object(MODULE, "fetch_github") as authenticated,
                redirect_stdout(io.StringIO()) as stdout,
            ):
                status = MODULE.main([
                    "--portfolio", str(config), "--public-github", "--github-summary", "--json-out", str(output),
                ])
            self.assertEqual(status, 0)
            authenticated.assert_not_called()
            raw_json, markdown = output.read_text(encoding="utf-8"), summary.read_text(encoding="utf-8")
        report = json.loads(raw_json)
        public, restricted = report["projects"]
        self.assertEqual(report["github_evidence_scope"], "public")
        self.assertEqual(public["candidate_sha"], SHA_B)
        self.assertIsNone(restricted["candidate_sha"])
        self.assertEqual(restricted["protected_blocker"], "UNKNOWN")
        self.assertEqual(restricted["github_evidence_error"], "Candidate evidence unavailable")
        self.assertIn("restricted: Candidate evidence unavailable", markdown)
        self.assertIn("anonymous public API", markdown)
        self.assertEqual(markdown, stdout.getvalue())
        self.assertNotIn("restricted-fixture-detail", raw_json + markdown)
        self.assertNotIn("api.github.com/repos/example/restricted", raw_json + markdown)

    def test_public_weekly_workflow_selects_credential_free_evidence(self) -> None:
        path = ROOT / ".github/workflows/weekly-governance-report.yml"
        workflow = MODULE.yaml.safe_load(path.read_text(encoding="utf-8"))
        step = next(
            step for step in workflow["jobs"]["freshness"]["steps"]
            if "check-production-identity.py" in step.get("run", "")
        )
        self.assertIn("--public-github", step["run"].split())
        self.assertFalse({"GH_TOKEN", "GITHUB_TOKEN"}.intersection(step.get("env", {})))

    def test_missing_or_short_version_is_unknown_even_with_healthy_endpoint(self) -> None:
        responses = {"https://example.test/health": {"ok": True},
                     "https://example.test/version": {"commit": SHA_A[:8]}}
        row = MODULE.probe(portfolio(), responses.__getitem__, NOW)["projects"][0]
        self.assertEqual(row["delivery_state"], "UNKNOWN")
        self.assertIsNone(row["inventory_match"])

    def test_probe_error_is_unknown_and_does_not_leak_exception_text(self) -> None:
        def fetch(url: str) -> dict:
            if url.endswith("health"):
                return {"ok": True}
            raise OSError("private URL or credential")

        row = MODULE.probe(portfolio(), fetch, NOW)["projects"][0]
        self.assertEqual(row["delivery_state"], "UNKNOWN")
        self.assertEqual(row["errors"], ["version probe failed: OSError"])
        self.assertNotIn("credential", str(row))


if __name__ == "__main__":
    unittest.main()
