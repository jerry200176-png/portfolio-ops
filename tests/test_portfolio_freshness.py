"""Portfolio freshness gate: PR correctness vs operational monitor."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "portfolio_freshness", ROOT / "scripts/portfolio-freshness.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


STALE_PORTFOLIO = """\
schema_version: 1
updated_at: "2020-01-01T00:00:00+00:00"
freshness:
  p0_evidence_ttl_hours: 24
  inventory_ttl_days: 7
  status_ttl_hours: 24
projects:
  - id: alltrue
    last_verified_at: "2020-01-01T00:00:00+00:00"
    evidence_expires_at: "2020-01-02T00:00:00+00:00"
    open_p0: 0
    source_commit: "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  - id: sunrise
    last_verified_at: "2020-01-01T00:00:00+00:00"
    evidence_expires_at: "2020-01-02T00:00:00+00:00"
    open_p0: 0
    source_commit: "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
"""

FRESH_PORTFOLIO = """\
schema_version: 1
updated_at: "2026-09-15T00:00:00+00:00"
freshness:
  p0_evidence_ttl_hours: 24
  inventory_ttl_days: 7
  status_ttl_hours: 24
projects:
  - id: alltrue
    last_verified_at: "2026-09-15T00:00:00+00:00"
    evidence_expires_at: "2026-09-16T00:00:00+00:00"
    open_p0: 0
    source_commit: "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  - id: sunrise
    last_verified_at: "2026-09-15T00:00:00+00:00"
    evidence_expires_at: "2026-09-16T00:00:00+00:00"
    open_p0: 0
    source_commit: "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
"""

NOW = "2026-09-15T12:00:00+00:00"


class PortfolioFreshnessGateTests(unittest.TestCase):
    def _write(self, body: str) -> Path:
        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".yaml", delete=False, encoding="utf-8"
        )
        handle.write(body)
        handle.close()
        return Path(handle.name)

    def test_case_a_code_only_stale_inventory_is_informational(self) -> None:
        path = self._write(STALE_PORTFOLIO)
        rc = MODULE.main(
            [
                "--now",
                NOW,
                "--portfolio",
                str(path),
                "--fail-on-stale-when-inventory-changed",
                "--changed-paths",
                "agent_graph/sqlite_store.py,tests/test_graph_concurrency.py",
            ]
        )
        self.assertEqual(rc, 0)

    def test_case_b_inventory_touch_stale_fails_closed(self) -> None:
        path = self._write(STALE_PORTFOLIO)
        rc = MODULE.main(
            [
                "--now",
                NOW,
                "--portfolio",
                str(path),
                "--fail-on-stale-when-inventory-changed",
                "--changed-paths",
                "portfolio.yaml,README.md",
            ]
        )
        self.assertEqual(rc, 1)

    def test_case_c_inventory_touch_fresh_passes(self) -> None:
        path = self._write(FRESH_PORTFOLIO)
        rc = MODULE.main(
            [
                "--now",
                NOW,
                "--portfolio",
                str(path),
                "--fail-on-stale-when-inventory-changed",
                "--changed-paths",
                "portfolio.yaml",
            ]
        )
        self.assertEqual(rc, 0)

    def test_case_d_scheduled_fail_on_stale_preserved(self) -> None:
        path = self._write(STALE_PORTFOLIO)
        rc = MODULE.main(
            [
                "--now",
                NOW,
                "--portfolio",
                str(path),
                "--fail-on-stale",
            ]
        )
        self.assertEqual(rc, 1)

    def test_ownership_helper(self) -> None:
        self.assertTrue(MODULE.inventory_ownership_touched({"portfolio.yaml"}))
        self.assertFalse(
            MODULE.inventory_ownership_touched({"agent_graph/cli.py", "scripts/graph"})
        )

    def test_mutually_exclusive_flags(self) -> None:
        path = self._write(STALE_PORTFOLIO)
        rc = MODULE.main(
            [
                "--now",
                NOW,
                "--portfolio",
                str(path),
                "--fail-on-stale",
                "--fail-on-stale-when-inventory-changed",
                "--changed-paths",
                "portfolio.yaml",
            ]
        )
        self.assertEqual(rc, 2)

    def test_data_governance_fresh_and_overdue_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cat_dir = Path(tmp)
            (cat_dir / "fresh.yaml").write_text(
                """\
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: fresh-app
spec:
  dataGovernance:
    classification: L4
    reviewCycleDays: 90
    lastAccessReviewAt: "2026-11-29"
    lastPiiReviewAt: "2026-11-29"
    restoreDrillCycleDays: 90
    lastRestoreDrillAt: "2026-10-21"
""",
                encoding="utf-8",
            )
            (cat_dir / "overdue.yaml").write_text(
                """\
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: stale-app
spec:
  dataGovernance:
    classification: L3
    reviewCycleDays: 90
    lastAccessReviewAt: "2026-08-08"
    lastPiiReviewAt: "2026-08-08"
    restoreDrillCycleDays: 30
    lastRestoreDrillAt: "2026-10-01"
""",
                encoding="utf-8",
            )
            now = MODULE.parse_time("2026-11-29T00:00:00+00:00")
            dg = MODULE.load_data_governance_report(now, catalog_dir=cat_dir)
            self.assertTrue(dg["any_overdue"])
            by_name = {c["name"]: c for c in dg["components"]}
            self.assertFalse(by_name["fresh-app"]["overdue"])
            self.assertTrue(by_name["stale-app"]["access_review_overdue"])
            self.assertTrue(by_name["stale-app"]["pii_review_overdue"])
            self.assertTrue(by_name["stale-app"]["restore_drill_overdue"])

            md = MODULE.render_markdown(
                {
                    "generated_at": now.isoformat(),
                    "inventory_stale": False,
                    "any_stale": False,
                    "projects": [],
                    "data_governance": dg,
                }
            )
            self.assertIn("Data governance freshness", md)
            self.assertIn("fresh-app", md)
            self.assertIn("OVERDUE", md)

    def test_data_governance_unquoted_dates_json_and_edge_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cat_dir = tmp_path / "catalog"
            cat_dir.mkdir()
            # Unquoted YAML date (yaml.safe_load -> datetime.date) + L2 without lastPiiReviewAt
            (cat_dir / "l2_unquoted.yaml").write_text(
                """\
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: l2-app
spec:
  dataGovernance:
    classification: L2
    reviewCycleDays: 90
    lastAccessReviewAt: 2026-11-29
""",
                encoding="utf-8",
            )
            # L4 missing lastPiiReviewAt + restoreDrillCycleDays without lastRestoreDrillAt
            (cat_dir / "l4_missing.yaml").write_text(
                """\
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: l4-missing
spec:
  dataGovernance:
    classification: L4
    reviewCycleDays: 90
    lastAccessReviewAt: "2026-11-29"
    restoreDrillCycleDays: 30
""",
                encoding="utf-8",
            )
            # Component without dataGovernance is ignored cleanly
            (cat_dir / "plain.yaml").write_text(
                """\
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: plain-app
spec:
  owner: founder
""",
                encoding="utf-8",
            )
            portfolio_file = tmp_path / "portfolio.yaml"
            portfolio_file.write_text(FRESH_PORTFOLIO, encoding="utf-8")
            json_out = tmp_path / "report.json"
            out_buf = io.StringIO()
            err_buf = io.StringIO()
            with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                rc = MODULE.main(
                    [
                        "--now",
                        "2026-11-29T12:00:00+00:00",
                        "--portfolio",
                        str(portfolio_file),
                        "--catalog-dir",
                        str(cat_dir),
                        "--json-out",
                        str(json_out),
                    ]
                )
            stdout = out_buf.getvalue()
            stderr = err_buf.getvalue()
            self.assertEqual(rc, 0)
            self.assertIn("WARN: data governance review overdue for: l4-missing", stderr)
            self.assertIn("| l2-app | L2 | 2026-11-29 (OK) | n/a | n/a |", stdout)
            self.assertIn("| l4-missing | L4 | 2026-11-29 (OK) | missing (OVERDUE) | missing (OVERDUE) |", stdout)
            parsed = json.loads(json_out.read_text(encoding="utf-8"))
            by_name = {c["name"]: c for c in parsed["data_governance"]["components"]}
            self.assertEqual(set(by_name.keys()), {"l2-app", "l4-missing"})
            self.assertEqual(by_name["l2-app"]["last_access_review_at"], "2026-11-29")
            self.assertFalse(by_name["l2-app"]["overdue"])
            self.assertTrue(by_name["l4-missing"]["pii_review_overdue"])
            self.assertTrue(by_name["l4-missing"]["restore_drill_overdue"])

            # Non-existent catalog dir returns clean empty report
            missing_report = MODULE.load_data_governance_report(
                MODULE.parse_time("2026-11-29T00:00:00+00:00"),
                catalog_dir=tmp_path / "does-not-exist",
            )
            self.assertEqual(missing_report, {"any_overdue": False, "components": []})


if __name__ == "__main__":
    unittest.main()
