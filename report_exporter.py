# report_exporter.py
import datetime
import html as html_module


def _escape(s):
    """Escape string for safe use in HTML."""
    if s is None:
        return ""
    return html_module.escape(str(s))


def export_html_report(
    results,
    file_name="codeguard_report.html",
    project_name=None,
    summary=None,
):
    """
    สร้างรายงาน HTML จากรายการช่องโหว่
    - results: list of dict with file_path, line, issue, content, severity (optional), id (rule_id, optional)
    - project_name: ชื่อโปรเจกต์ (optional)
    - summary: dict อย่างน้อยมี high, medium, low, security_score (optional)
    คืนค่า True ถ้าบันทึกสำเร็จ ไม่เช่นนั้น raise หรือ return False
    """
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    proj = _escape(project_name) if project_name else "—"
    high = summary.get("high", 0) if summary else 0
    medium = summary.get("medium", 0) if summary else 0
    low = summary.get("low", 0) if summary else 0
    score = summary.get("security_score") if summary else None
    score_str = str(score) if score is not None else "—"

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <title>CodeGuard Report - {proj}</title>
        <style>
            body {{ font-family: 'Segoe UI', Arial, sans-serif; padding: 24px; max-width: 900px; margin: 0 auto; }}
            h1 {{ color: #1a1a2e; margin-bottom: 8px; }}
            .meta {{ color: #555; font-size: 14px; margin-bottom: 20px; }}
            .summary {{ background: #f0f0f0; padding: 12px 16px; border-radius: 8px; margin-bottom: 24px; }}
            .summary table {{ border-collapse: collapse; }}
            .summary th {{ text-align: left; padding-right: 16px; color: #333; }}
            .result {{ margin-bottom: 20px; padding: 12px; border-radius: 8px; border-left: 4px solid #c0392b; background: #fafafa; }}
            .result.high {{ border-left-color: #c0392b; }}
            .result.medium {{ border-left-color: #d68910; }}
            .result.low {{ border-left-color: #27ae60; }}
            .file {{ font-weight: bold; color: #2c3e50; margin-bottom: 4px; }}
            .line {{ color: #c0392b; font-weight: bold; }}
            .code {{ background: #fff; padding: 8px; border-radius: 4px; font-family: Consolas, monospace; font-size: 13px; margin-top: 8px; overflow-x: auto; }}
            .severity {{ display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 12px; font-weight: bold; margin-left: 8px; }}
            .severity.high {{ background: #fadbd8; color: #c0392b; }}
            .severity.medium {{ background: #fdebd0; color: #d68910; }}
            .severity.low {{ background: #d5f4e6; color: #27ae60; }}
            .no-issues {{ color: #27ae60; font-size: 16px; padding: 20px 0; }}
            hr {{ border: none; border-top: 1px solid #ddd; margin: 16px 0; }}
        </style>
    </head>
    <body>
        <h1>🛡️ CodeGuard รายงานช่องโหว่</h1>
        <p class="meta"><strong>วันที่:</strong> {now} &nbsp;|&nbsp; <strong>โปรเจกต์:</strong> {proj}</p>
        <div class="summary">
            <table>
                <tr><th>สูง</th><td>{high}</td></tr>
                <tr><th>กลาง</th><td>{medium}</td></tr>
                <tr><th>ต่ำ</th><td>{low}</td></tr>
                <tr><th>คะแนนความปลอดภัย</th><td>{score_str}/100</td></tr>
            </table>
        </div>
        <hr>
    """

    if not results:
        html += '<p class="no-issues">✅ ไม่พบช่องโหว่ในไฟล์ที่ตรวจสอบ</p>'
    else:
        for r in results:
            file_path = _escape(r.get("file_path") or r.get("file") or "—")
            line = r.get("line", "—")
            issue = _escape(r.get("issue", ""))
            content = _escape(r.get("content", ""))
            severity = (r.get("severity") or "Unknown").strip()
            rule_id = _escape(r.get("id") or r.get("rule_id") or "")
            sev_class = severity.lower() if severity in ("High", "Medium", "Low") else "high"
            rule_part = f' <span style="color:#666;font-size:12px;">({rule_id})</span>' if rule_id else ""
            html += f"""
            <div class="result {sev_class}">
                <div class="file">{file_path} <span class="line">บรรทัด {line}</span><span class="severity {sev_class}">{_escape(severity)}</span>{rule_part}</div>
                <p>{issue}</p>
                <div class="code">{content or "(ไม่มี snippet)"}</div>
            </div>
            """

    html += "</body></html>"

    try:
        with open(file_name, "w", encoding="utf-8") as f:
            f.write(html)
        return True
    except OSError as e:
        raise IOError(f"บันทึกไฟล์ไม่ได้: {e}") from e
