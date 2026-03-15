import os
import sys
from dataclasses import dataclass
from datetime import datetime


def _repo_root() -> str:
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


REPO_ROOT = _repo_root()
TEST_SAMPLES = os.path.join(REPO_ROOT, "test_samples")


def _ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def _severity_counts(results: list[dict]) -> dict[str, int]:
    counts = {"High": 0, "Medium": 0, "Low": 0, "Other": 0}
    for r in results or []:
        sev = (r.get("severity") or "Other").strip()
        if sev in counts:
            counts[sev] += 1
        else:
            counts["Other"] += 1
    return counts


def _fmt_counts(c: dict[str, int]) -> str:
    return f"H={c['High']} M={c['Medium']} L={c['Low']} Other={c['Other']}"


@dataclass
class TestCase:
    id: str
    item: str
    path: str
    expected: str


def main() -> int:
    os.chdir(REPO_ROOT)
    if REPO_ROOT not in sys.path:
        sys.path.insert(0, REPO_ROOT)

    from scanner import load_rules, scan_directory, load_config, build_scan_summary
    from report_exporter import export_html_report

    rules_config = load_config(REPO_ROOT)
    regex_rules, ast_rules = load_rules(config=rules_config)

    out_dir = os.path.join(TEST_SAMPLES, "_automated_test_outputs")
    _ensure_dir(out_dir)

    cases: list[TestCase] = [
        TestCase(
            id="AT-01",
            item="Scan small_safe (should be mostly clean)",
            path=os.path.join(TEST_SAMPLES, "small_safe"),
            expected="No High/Medium findings expected",
        ),
        TestCase(
            id="AT-02",
            item="Scan small_vuln (should detect vulnerabilities)",
            path=os.path.join(TEST_SAMPLES, "small_vuln"),
            expected="At least 1 High or Medium expected",
        ),
        TestCase(
            id="AT-03",
            item="Scan mixed_project (should detect at least one issue)",
            path=os.path.join(TEST_SAMPLES, "mixed_project"),
            expected="At least 1 finding expected",
        ),
        TestCase(
            id="AT-04",
            item="Scan large_mixed (should detect multiple issues)",
            path=os.path.join(TEST_SAMPLES, "large_mixed"),
            expected="At least 1 High and at least 1 Medium expected",
        ),
        TestCase(
            id="AT-05",
            item="Export HTML report from large_mixed results",
            path=os.path.join(TEST_SAMPLES, "large_mixed"),
            expected="HTML report file should be created",
        ),
    ]

    rows = []

    # Run scans needed for AT-01..AT-04 and reuse for export
    scan_cache: dict[str, dict] = {}

    def run_scan(folder: str) -> dict:
        if folder in scan_cache:
            return scan_cache[folder]
        data = scan_directory(folder, regex_rules, ast_rules, use_parallel=True)
        scan_cache[folder] = data
        return data

    # AT-01
    d = run_scan(cases[0].path)
    counts = _severity_counts(d.get("results", []))
    passed = (counts["High"] == 0 and counts["Medium"] == 0)
    rows.append((cases[0], counts, passed, ""))

    # AT-02
    d = run_scan(cases[1].path)
    counts = _severity_counts(d.get("results", []))
    passed = (counts["High"] + counts["Medium"]) >= 1
    rows.append((cases[1], counts, passed, ""))

    # AT-03
    d = run_scan(cases[2].path)
    counts = _severity_counts(d.get("results", []))
    passed = len(d.get("results", [])) >= 1
    rows.append((cases[2], counts, passed, ""))

    # AT-04
    d = run_scan(cases[3].path)
    counts = _severity_counts(d.get("results", []))
    passed = (counts["High"] >= 1 and counts["Medium"] >= 1)
    rows.append((cases[3], counts, passed, ""))

    # AT-05 Export
    d = run_scan(cases[4].path)
    results = d.get("results", [])
    summary = build_scan_summary(results)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = os.path.join(out_dir, f"CodeGuard_Automated_Report_{ts}.html")
    ok = export_html_report(results, file_name=report_path, project_name="large_mixed", summary=summary)
    passed = bool(ok) and os.path.exists(report_path)
    counts = _severity_counts(results)
    rows.append((cases[4], counts, passed, report_path if passed else ""))

    # Print results as a simple table
    print("Automated Test Results (CodeGuard)")
    print("-" * 90)
    print(f"{'No':<6} {'Item':<44} {'Result':<6} {'Counts':<22} Remark")
    print("-" * 90)
    failures = 0
    for tc, c, ok, remark in rows:
        res = "Pass" if ok else "Fail"
        if not ok:
            failures += 1
        item = (tc.item[:41] + "...") if len(tc.item) > 44 else tc.item
        print(f"{tc.id:<6} {item:<44} {res:<6} {_fmt_counts(c):<22} {remark}")
    print("-" * 90)
    print(f"Total: {len(rows)}  Passed: {len(rows) - failures}  Failed: {failures}")

    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

