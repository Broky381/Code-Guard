from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Dict, Any


@dataclass
class Project:
    id: str
    name: str
    language: str
    last_scan_at: datetime
    vuln_high: int
    vuln_medium: int
    vuln_low: int
    scan_duration_seconds: int
    status: str

    @property
    def last_scan_display(self) -> str:
        return self.last_scan_at.strftime("%Y-%m-%d %H:%M")

    @property
    def scan_duration_display(self) -> str:
        secs = self.scan_duration_seconds
        if secs < 60:
            return f"{secs}s"
        return f"{secs // 60}m {secs % 60}s"


@dataclass
class RecentScanRow:
    project_name: str
    last_scan_display: str
    high: int
    medium: int
    low: int
    status: str


@dataclass
class DashboardSummary:
    total_projects: int
    total_vulnerabilities: int
    high_count: int
    medium_count: int
    low_count: int
    attack_surface_coverage: float
    recent_scans: List[RecentScanRow]


@dataclass
class MockScanResult:
    """ข้อมูลผลสแกนแบบ mock สำหรับใช้กับ ScanResultsView ใหม่."""

    scanned_content: Dict[str, str]
    results: List[Dict[str, Any]]
    safe_files: List[str]


def get_mock_projects() -> List[Project]:
    """สร้าง mock projects สำหรับใช้ใน UI."""
    now = datetime.now()
    return [
        Project(
            id="p1",
            name="payments-service",
            language="Python",
            last_scan_at=now - timedelta(hours=2),
            vuln_high=3,
            vuln_medium=12,
            vuln_low=5,
            scan_duration_seconds=95,
            status="OK",
        ),
        Project(
            id="p2",
            name="frontend-dashboard",
            language="JavaScript",
            last_scan_at=now - timedelta(days=1, hours=3),
            vuln_high=1,
            vuln_medium=7,
            vuln_low=14,
            scan_duration_seconds=130,
            status="OK",
        ),
        Project(
            id="p3",
            name="legacy-api",
            language="Java",
            last_scan_at=now - timedelta(days=3),
            vuln_high=8,
            vuln_medium=20,
            vuln_low=11,
            scan_duration_seconds=210,
            status="OK",
        ),
    ]


def get_mock_dashboard_summary() -> DashboardSummary:
    """สร้าง DashboardSummary จาก mock projects."""
    projects = get_mock_projects()
    high = sum(p.vuln_high for p in projects)
    medium = sum(p.vuln_medium for p in projects)
    low = sum(p.vuln_low for p in projects)
    total_vulns = high + medium + low

    recent_scans = [
        RecentScanRow(
            project_name=p.name,
            last_scan_display=p.last_scan_display,
            high=p.vuln_high,
            medium=p.vuln_medium,
            low=p.vuln_low,
            status=p.status,
        )
        for p in projects
    ]

    return DashboardSummary(
        total_projects=len(projects),
        total_vulnerabilities=total_vulns,
        high_count=high,
        medium_count=medium,
        low_count=low,
        attack_surface_coverage=0.82,
        recent_scans=recent_scans,
    )


def get_mock_scan_result() -> MockScanResult:
    """สร้าง mock scan result 1 ชุด สำหรับใช้ใน ScanResultsView."""
    scanned_content = {
        "src/app.py": "\n".join(
            [
                "import os",
                "",
                "def handle_request(user_input):",
                "    query = f\"SELECT * FROM users WHERE name = '{user_input}'\"",
                "    cursor.execute(query)",
                "    return cursor.fetchall()",
            ]
        ),
        "src/utils/security.py": "\n".join(
            [
                "def escape_sql(value: str) -> str:",
                "    # TODO: implement proper escaping",
                "    return value.replace(\"'\", \"''\")",
            ]
        ),
    }

    results: List[Dict[str, Any]] = [
        {
            "severity": "High",
            "file_path": "src/app.py",
            "line": 4,
            "id": "SQL_INJECTION_DYNAMIC_QUERY",
            "issue": "User-controlled input is concatenated directly into SQL query.",
        },
        {
            "severity": "Medium",
            "file_path": "src/app.py",
            "line": 5,
            "id": "SQL_INJECTION_SINK",
            "issue": "SQL query executed without parameterization.",
        },
        {
            "severity": "Low",
            "file_path": "src/utils/security.py",
            "line": 2,
            "id": "TODO_WEAK_ESCAPING",
            "issue": "SQL escaping is marked TODO and may be unsafe.",
        },
    ]

    safe_files = ["src/main.py"]

    return MockScanResult(
        scanned_content=scanned_content,
        results=results,
        safe_files=safe_files,
    )

